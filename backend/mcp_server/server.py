from contextlib import contextmanager
from collections.abc import Iterator
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from typing import Any

import jwt

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import exists

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database import SessionLocal
from app.models import (
    User,
    UserProfile,
    Restaurant,
    Dish,
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation
)
from app.security import decode_access_token

from app.orders import (
    validate_cart,
    calculate_order_eta
)

from app.pricing import (
    calculate_delivery_distance,
    calculate_pricing
)


# -------------------------------------------------
# 1. MCP SERVER
# -------------------------------------------------

mcp = MCPServer(
    name="Twiggy Genie",
    instructions=(
        "AI-powered food ordering MCP server. "
        "Always authenticate users, respect dietary "
        "restrictions and allergens, and require valid "
        "order confirmation before placing an order. "
        "Always show the complete pricing breakdown "
        "before requesting order confirmation."
    )
)


# -------------------------------------------------
# 2. COMMON OUTPUT SCHEMA
# -------------------------------------------------

class ToolResult(BaseModel):
    success: bool
    message: str
    data: dict[str, Any] = Field(default_factory=dict)


# -------------------------------------------------
# 3. AUTHENTICATION HELPER
# -------------------------------------------------

@contextmanager
def authenticated_session(
    ctx: Context
) -> Iterator[tuple[Session, User]]:

    headers = ctx.headers or {}

    authorization = headers.get("authorization", "")

    if not authorization.startswith("Bearer "):
        raise ValueError(
            "Missing or invalid Bearer authentication token."
        )

    token = authorization[7:].strip()

    if not token:
        raise ValueError("Authentication token is empty.")

    db = SessionLocal()

    try:
        try:
            payload = decode_access_token(token)
            user_id = int(payload["sub"])

        except (
            jwt.InvalidTokenError,
            KeyError,
            ValueError,
            TypeError
        ):
            raise ValueError(
                "Invalid or expired authentication token."
            )

        user = db.get(User, user_id)

        if user is None:
            raise ValueError("User account not found.")

        yield db, user

    finally:
        db.close()


# -------------------------------------------------
# 4. COMMON HELPERS
# -------------------------------------------------

def get_user_profile(db: Session, user_id: int):

    return db.query(UserProfile).filter(
        UserProfile.user_id == user_id
    ).first()


def get_or_create_cart(db: Session, user_id: int):

    cart = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active"
    ).first()

    if cart is None:
        cart = Cart(
            user_id=user_id,
            status="active"
        )
        db.add(cart)
        db.flush()

    return cart


def build_cart_response(db: Session, cart: Cart):

    items = db.query(CartItem, Dish).join(
        Dish,
        CartItem.dish_id == Dish.id
    ).filter(
        CartItem.cart_id == cart.id
    ).all()

    cart_items = []
    total = 0

    for cart_item, dish in items:

        subtotal = dish.price * cart_item.quantity
        total += subtotal

        cart_items.append({
            "item_id": cart_item.id,
            "dish_id": dish.id,
            "dish_name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "subtotal": subtotal
        })

    return {
        "cart_id": cart.id,
        "items": cart_items,
        "total_items": sum(
            item["quantity"] for item in cart_items
        ),
        "total_amount": round(total, 2)
    }


def failed(message: str) -> ToolResult:

    return ToolResult(
        success=False,
        message=message
    )


# -------------------------------------------------
# TOOL 1: SEARCH RESTAURANTS
# -------------------------------------------------

@mcp.tool(structured_output=True)
def search_restaurants(
    ctx: Context,
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    min_rating: float | None = None,
    max_price: float | None = None
) -> ToolResult:
    """Search restaurants using city, cuisine, vegetarian,
    minimum rating and maximum dish price filters."""

    with authenticated_session(ctx) as (db, user):

        query = db.query(Restaurant)

        if city:
            query = query.filter(
                Restaurant.city.ilike(f"%{city}%")
            )

        if cuisine:
            query = query.filter(
                Restaurant.cuisine.ilike(f"%{cuisine}%")
            )

        if min_rating is not None:
            query = query.filter(
                Restaurant.rating >= min_rating
            )

        if veg_only:
            query = query.filter(
                exists().where(
                    Dish.restaurant_id == Restaurant.id,
                    Dish.veg_type == "veg"
                )
            )

        if max_price is not None:
            query = query.filter(
                exists().where(
                    Dish.restaurant_id == Restaurant.id,
                    Dish.price <= max_price
                )
            )

        restaurants = query.order_by(
            Restaurant.rating.desc()
        ).all()

        results = [
            {
                "id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "rating": r.rating,
                "is_open": r.is_open,
                "price_band": r.price_band
            }
            for r in restaurants
        ]

        return ToolResult(
            success=True,
            message="Restaurant search completed.",
            data={
                "total": len(results),
                "restaurants": results
            }
        )


# -------------------------------------------------
# TOOL 2: GET MENU
# -------------------------------------------------

@mcp.tool(structured_output=True)
def get_menu(
    ctx: Context,
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: float | None = None
) -> ToolResult:
    """Get a restaurant menu while respecting the user's
    dietary and allergen preferences."""

    with authenticated_session(ctx) as (db, user):

        profile = get_user_profile(db, user.id)

        if profile is None:
            return failed("User profile not found.")

        restaurant = db.get(Restaurant, restaurant_id)

        if restaurant is None:
            return failed("Restaurant not found.")

        query = db.query(Dish).filter(
            Dish.restaurant_id == restaurant_id
        )

        if veg_only or profile.diet == "veg":
            query = query.filter(
                Dish.veg_type == "veg"
            )

        if jain_only or profile.diet == "jain":
            query = query.filter(
                Dish.jain_friendly.is_(True)
            )

        if profile.diet == "eggetarian":
            query = query.filter(
                Dish.veg_type != "nonveg"
            )

        if max_price is not None:
            query = query.filter(
                Dish.price <= max_price
            )

        user_allergens = {
            a.lower() for a in (profile.allergens or [])
        }

        dishes = query.order_by(
            Dish.rating.desc()
        ).all()

        menu = []

        for dish in dishes:

            dish_allergens = {
                a.lower() for a in (dish.allergens or [])
            }

            if user_allergens.intersection(dish_allergens):
                continue

            menu.append({
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            })

        return ToolResult(
            success=True,
            message="Restaurant menu retrieved.",
            data={
                "restaurant_id": restaurant.id,
                "restaurant_name": restaurant.name,
                "is_open": restaurant.is_open,
                "total_dishes": len(menu),
                "menu": menu
            }
        )


# -------------------------------------------------
# TOOL 3: ADD TO CART
# -------------------------------------------------

@mcp.tool(structured_output=True)
def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1
) -> ToolResult:
    """Add a dish to the authenticated user's cart after
    validating diet, allergens and restaurant availability."""

    if quantity < 1 or quantity > 20:
        return failed("Quantity must be between 1 and 20.")

    with authenticated_session(ctx) as (db, user):

        profile = get_user_profile(db, user.id)

        if profile is None:
            return failed("User profile not found.")

        dish = db.get(Dish, dish_id)

        if dish is None:
            return failed("Dish not found.")

        restaurant = db.get(
            Restaurant,
            dish.restaurant_id
        )

        if restaurant is None or not restaurant.is_open:
            return failed("Restaurant is currently closed.")

        # Dietary restrictions
        if profile.diet == "veg" and dish.veg_type != "veg":
            return failed(
                "Dish violates vegetarian dietary restriction."
            )

        if profile.diet == "jain" and not dish.jain_friendly:
            return failed(
                "Dish is not Jain-friendly."
            )

        if (
            profile.diet == "eggetarian"
            and dish.veg_type == "nonveg"
        ):
            return failed(
                "Dish violates eggetarian dietary restriction."
            )

        # Allergen protection
        user_allergens = {
            a.lower() for a in (profile.allergens or [])
        }

        dish_allergens = {
            a.lower() for a in (dish.allergens or [])
        }

        unsafe = user_allergens.intersection(
            dish_allergens
        )

        if unsafe:
            return ToolResult(
                success=False,
                message="Dish contains restricted allergens.",
                data={
                    "restricted_allergens": sorted(unsafe)
                }
            )

        cart = get_or_create_cart(db, user.id)

        existing_item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id
        ).first()

        if existing_item:

            new_quantity = existing_item.quantity + quantity

            if new_quantity > 20:
                return failed(
                    "Maximum quantity per dish is 20."
                )

            existing_item.quantity = new_quantity

        else:

            db.add(
                CartItem(
                    cart_id=cart.id,
                    dish_id=dish.id,
                    quantity=quantity
                )
            )

        cart.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(cart)

        return ToolResult(
            success=True,
            message="Dish added to cart.",
            data=build_cart_response(db, cart)
        )


# -------------------------------------------------
# TOOL 4: VIEW CART
# -------------------------------------------------

@mcp.tool(structured_output=True)
def view_cart(ctx: Context) -> ToolResult:
    """View the authenticated user's active shopping cart."""

    with authenticated_session(ctx) as (db, user):

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active"
        ).first()

        if cart is None:
            return ToolResult(
                success=True,
                message="Your cart is empty.",
                data={
                    "items": [],
                    "total_items": 0,
                    "total_amount": 0
                }
            )

        return ToolResult(
            success=True,
            message="Cart retrieved successfully.",
            data=build_cart_response(db, cart)
        )

# -------------------------------------------------
# TOOL 5: REMOVE ITEM FROM CART
# -------------------------------------------------

@mcp.tool(structured_output=True)
def remove_from_cart(
    ctx: Context,
    dish_id: str
) -> ToolResult:
    """Remove a specific dish from the authenticated user's active cart."""

    with authenticated_session(ctx) as (db, user):

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active"
        ).first()

        if cart is None:
            return failed("Your cart is empty.")

        item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish_id
        ).first()

        if item is None:
            return failed("This dish was not found in your cart.")

        dish = db.get(Dish, item.dish_id)
        dish_name = dish.name if dish else dish_id

        db.delete(item)

        cart.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(cart)

        return ToolResult(
            success=True,
            message=f"{dish_name} removed from your cart.",
            data=build_cart_response(db, cart)
        )


    
# -------------------------------------------------
# TOOL 5: PREVIEW ORDER
# -------------------------------------------------

@mcp.tool(structured_output=True)
def preview_order(
    ctx: Context,
    delivery_address: str,
    delivery_lat: float,
    delivery_lng: float
) -> ToolResult:
    """Generate an order preview with distance-based pricing
    and a temporary confirmation ID. Does not place the order."""

    if not delivery_address.strip():
        return failed("Delivery address is required.")

    if not -90 <= delivery_lat <= 90:
        return failed("Invalid delivery latitude.")

    if not -180 <= delivery_lng <= 180:
        return failed("Invalid delivery longitude.")

    with authenticated_session(ctx) as (db, user):

        profile = get_user_profile(db, user.id)

        if profile is None:
            return failed("User profile not found.")

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active"
        ).first()

        if cart is None:
            return failed("Your cart is empty.")

        try:
            snapshot, subtotal = validate_cart(
                db, cart, profile
            )
        except HTTPException as exc:
            return failed(str(exc.detail))

        # Calculate delivery distance
        try:
            delivery_distance = calculate_delivery_distance(
                db,
                cart,
                delivery_lat,
                delivery_lng
            )

            # Calculate complete pricing
            pricing = calculate_pricing(
                subtotal,
                delivery_distance
            )

        except Exception as exc:
            return failed(
                f"Unable to calculate order pricing: {str(exc)}"
            )

        grand_total = pricing["grand_total"]

        estimated_eta = calculate_order_eta(
            db,
            cart,
            delivery_lat,
            delivery_lng
        )

        confirmation_id = str(uuid4())

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=10)
        )

        # Save pricing snapshot for confirmation
        confirmation = OrderConfirmation(
            confirmation_id=confirmation_id,
            user_id=user.id,
            cart_snapshot={
                "items": snapshot,
                "delivery_address": delivery_address,
                "city": profile.city,
                "delivery_lat": delivery_lat,
                "delivery_lng": delivery_lng,
                "estimated_delivery_minutes": estimated_eta,
                "pricing": pricing
            },
            expires_at=expires_at
        )

        db.add(confirmation)
        db.commit()

        high_value_confirmation_required = grand_total > 2000

        preview_message = (
            "Order preview generated. Customer confirmation is required."
        )

        if high_value_confirmation_required:
            preview_message += (
                " The grand total exceeds INR 2,000. "
                "An additional explicit high-value confirmation "
                "is required before placement."
            )

        return ToolResult(
            success=True,
            message=preview_message,
            data={
                "confirmation_id": confirmation_id,
                "expires_at": expires_at.isoformat(),
                "delivery_address": delivery_address,
                "city": profile.city,
                "items": snapshot,

                # Complete pricing breakdown
                "pricing": pricing,

                "item_subtotal": pricing["item_subtotal"],
                "delivery_distance_km": pricing["delivery_distance_km"],
                "delivery_fee": pricing["delivery_fee"],
                "platform_fee": pricing["platform_fee"],
                "tax_amount": pricing["tax_amount"],
                "grand_total": grand_total,

                "total_amount": grand_total,
                "estimated_delivery_minutes": estimated_eta,
                "requires_confirmation": True,
                "high_value_confirmation_required": (
                    high_value_confirmation_required
                )
            }
        )


# -------------------------------------------------
# TOOL 6: PLACE ORDER
# -------------------------------------------------

@mcp.tool(structured_output=True)
def place_order(
    ctx: Context,
    confirmation_id: str,
    high_value_confirmed: bool = False
) -> ToolResult:
    """Place an order only with a valid, unexpired, unused
    confirmation ID. Orders above INR 2,000 require additional
    explicit high-value confirmation."""

    with authenticated_session(ctx) as (db, user):

        confirmation = db.query(
            OrderConfirmation
        ).filter(
            OrderConfirmation.confirmation_id == confirmation_id,
            OrderConfirmation.user_id == user.id
        ).with_for_update().first()

        if confirmation is None:
            return failed("Invalid confirmation ID.")

        now = datetime.now(timezone.utc)

        if confirmation.used_at is not None:
            return failed(
                "This confirmation ID has already been used."
            )

        if confirmation.expires_at <= now:
            return failed(
                "Confirmation ID has expired. Preview again."
            )

        profile = get_user_profile(db, user.id)

        if profile is None:
            return failed("User profile not found.")

        cart = db.query(Cart).filter(
            Cart.user_id == user.id,
            Cart.status == "active"
        ).first()

        if cart is None:
            return failed("Your cart is empty.")

        try:
            current_snapshot, current_subtotal = validate_cart(
                db, cart, profile
            )
        except HTTPException as exc:
            return failed(str(exc.detail))

        saved_snapshot = confirmation.cart_snapshot
        saved_pricing = saved_snapshot.get("pricing")

        if not saved_pricing:
            return failed(
                "Pricing information is missing. Generate a new preview."
            )

        # Ensure cart has not changed
        if current_snapshot != saved_snapshot["items"]:
            return failed(
                "Cart has changed. Generate a new preview."
            )

        # Ensure saved subtotal matches current cart
        if round(float(current_subtotal), 2) != round(
            float(saved_pricing["item_subtotal"]), 2
        ):
            return failed(
                "Cart subtotal has changed. Generate a new preview."
            )

        # Use saved grand total, not a newly calculated amount
        grand_total = float(saved_pricing["grand_total"])

        # Server-side high-value guardrail
        if grand_total > 2000 and not high_value_confirmed:
            return failed(
                "Order total exceeds INR 2,000. Additional explicit "
                "confirmation is required. The order has NOT been placed. "
                "Ask the customer to reply: "
                "'I understand the order total exceeds INR 2,000 and I confirm.'"
            )

        # Create order using confirmed pricing snapshot
        new_order = Order(
            user_id=user.id,
            status="PLACED",
            delivery_address=saved_snapshot["delivery_address"],
            city=saved_snapshot["city"],

            item_subtotal=saved_pricing["item_subtotal"],
            delivery_distance_km=saved_pricing["delivery_distance_km"],
            delivery_fee=saved_pricing["delivery_fee"],
            platform_fee=saved_pricing["platform_fee"],
            tax_amount=saved_pricing["tax_amount"],

            total_amount=grand_total,

            delivery_lat=saved_snapshot["delivery_lat"],
            delivery_lng=saved_snapshot["delivery_lng"],
            estimated_delivery_minutes=saved_snapshot[
                "estimated_delivery_minutes"
            ]
        )

        db.add(new_order)
        db.flush()

        for item in saved_snapshot["items"]:

            dish = db.get(Dish, item["dish_id"])

            if dish is None:
                db.rollback()
                return failed("A dish in the order no longer exists.")

            db.add(
                OrderItem(
                    order_id=new_order.id,
                    dish_id=dish.id,
                    dish_name=dish.name,
                    quantity=item["quantity"],
                    unit_price=item["unit_price"]
                )
            )

        confirmation.used_at = now
        cart.status = "ordered"

        db.commit()
        db.refresh(new_order)

        return ToolResult(
            success=True,
            message="Order placed successfully.",
            data={
                "order_id": new_order.id,
                "status": new_order.status,

                "item_subtotal": new_order.item_subtotal,
                "delivery_distance_km": new_order.delivery_distance_km,
                "delivery_fee": new_order.delivery_fee,
                "platform_fee": new_order.platform_fee,
                "tax_amount": new_order.tax_amount,

                "total_amount": new_order.total_amount,
                "delivery_address": new_order.delivery_address,
                "estimated_delivery_minutes": (
                    new_order.estimated_delivery_minutes
                )
            }
        )


# -------------------------------------------------
# TOOL 7: TRACK ORDER
# -------------------------------------------------

@mcp.tool(structured_output=True)
def track_order(
    ctx: Context,
    order_id: int
) -> ToolResult:
    """Track an order belonging to the authenticated user."""

    with authenticated_session(ctx) as (db, user):

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).first()

        if order is None:
            return failed("Order not found.")

        items = db.query(OrderItem).filter(
            OrderItem.order_id == order.id
        ).all()

        return ToolResult(
            success=True,
            message="Order details retrieved.",
            data={
                "order_id": order.id,
                "status": order.status,

                "item_subtotal": order.item_subtotal,
                "delivery_distance_km": order.delivery_distance_km,
                "delivery_fee": order.delivery_fee,
                "platform_fee": order.platform_fee,
                "tax_amount": order.tax_amount,

                "total_amount": order.total_amount,
                "delivery_address": order.delivery_address,
                "city": order.city,
                "estimated_delivery_minutes": (
                    order.estimated_delivery_minutes
                ),
                "created_at": order.created_at.isoformat(),

                "items": [
                    {
                        "dish_id": item.dish_id,
                        "dish_name": item.dish_name,
                        "quantity": item.quantity,
                        "unit_price": item.unit_price,
                        "subtotal": (
                            item.quantity * item.unit_price
                        )
                    }
                    for item in items
                ]
            }
        )


# -------------------------------------------------
# TOOL 8: CANCEL ORDER
# -------------------------------------------------

@mcp.tool(structured_output=True)
def cancel_order(
    ctx: Context,
    order_id: int
) -> ToolResult:
    """Cancel an order belonging to the authenticated user.
    Only orders with PLACED status can be cancelled."""

    with authenticated_session(ctx) as (db, user):

        order = db.query(Order).filter(
            Order.id == order_id,
            Order.user_id == user.id
        ).with_for_update().first()

        if order is None:
            return failed("Order not found.")

        if order.status != "PLACED":
            return failed(
                "Only orders with PLACED status can be cancelled."
            )

        order.status = "CANCELLED"

        db.commit()

        return ToolResult(
            success=True,
            message="Order cancelled successfully.",
            data={
                "order_id": order.id,
                "status": order.status
            }
        )