
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import math

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
    User,
    UserProfile,
    Cart,
    CartItem,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation
)
from app.pricing import (
    calculate_delivery_distance,
    calculate_pricing
)


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)


# -------------------------------------------------
# 1. DELIVERY ETA
# -------------------------------------------------

def calculate_distance_km(lat1, lng1, lat2, lng2):
    earth_radius = 6371

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        [lat1, lng1, lat2, lng2]
    )

    dlat = lat2 - lat1
    dlng = lng2 - lng1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return round(earth_radius * c, 2)


def calculate_travel_time_minutes(distance_km):
    average_speed_kmh = 25
    return math.ceil(
        (distance_km / average_speed_kmh) * 60
    )


def calculate_order_eta(db, cart, delivery_lat, delivery_lng):
    items = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    restaurant_etas = []

    for cart_item, dish, restaurant in items:
        distance = calculate_distance_km(
            restaurant.lat,
            restaurant.lng,
            delivery_lat,
            delivery_lng
        )

        travel_time = calculate_travel_time_minutes(distance)

        restaurant_etas.append(
            dish.prep_minutes + travel_time
        )

    return max(restaurant_etas) if restaurant_etas else 0


# -------------------------------------------------
# 2. REQUEST SCHEMAS
# -------------------------------------------------

class PreviewOrderRequest(BaseModel):
    delivery_address: str | None = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    high_value_confirmed: bool = False


# -------------------------------------------------
# 3. CART HELPERS
# -------------------------------------------------

def get_active_cart(db: Session, user_id: int):
    cart = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "active"
    ).first()

    if cart is None:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    return cart


def validate_cart(db: Session, cart: Cart, profile: UserProfile):
    items = db.query(CartItem, Dish).join(
        Dish,
        CartItem.dish_id == Dish.id
    ).filter(
        CartItem.cart_id == cart.id
    ).all()

    if not items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    total = 0
    snapshot = []
    restaurants_checked = set()

    user_allergens = {
        a.lower() for a in (profile.allergens or [])
    }

    for cart_item, dish in items:

        if profile.diet == "veg" and dish.veg_type != "veg":
            raise HTTPException(
                status_code=403,
                detail=f"{dish.name} violates your vegetarian diet"
            )

        if profile.diet == "jain" and not dish.jain_friendly:
            raise HTTPException(
                status_code=403,
                detail=f"{dish.name} is not Jain-friendly"
            )

        if (
            profile.diet == "eggetarian"
            and dish.veg_type == "nonveg"
        ):
            raise HTTPException(
                status_code=403,
                detail=f"{dish.name} violates your eggetarian diet"
            )

        dish_allergens = {
            a.lower() for a in (dish.allergens or [])
        }

        unsafe = user_allergens.intersection(dish_allergens)

        if unsafe:
            raise HTTPException(
                status_code=403,
                detail={
                    "message": f"{dish.name} contains restricted allergens",
                    "allergens": sorted(unsafe)
                }
            )

        if dish.restaurant_id not in restaurants_checked:
            restaurant = db.get(Restaurant, dish.restaurant_id)

            if restaurant is None or not restaurant.is_open:
                raise HTTPException(
                    status_code=400,
                    detail="One of the restaurants in your cart is closed"
                )

            restaurants_checked.add(dish.restaurant_id)

        subtotal = float(dish.price) * cart_item.quantity
        total += subtotal

        snapshot.append({
            "item_id": cart_item.id,
            "dish_id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "quantity": cart_item.quantity,
            "unit_price": float(dish.price)
        })

    snapshot.sort(key=lambda item: item["item_id"])

    return snapshot, round(total, 2)


def get_current_snapshot(db: Session, cart: Cart):
    items = db.query(CartItem, Dish).join(
        Dish,
        CartItem.dish_id == Dish.id
    ).filter(
        CartItem.cart_id == cart.id
    ).all()

    snapshot = []

    for cart_item, dish in items:
        snapshot.append({
            "item_id": cart_item.id,
            "dish_id": dish.id,
            "restaurant_id": dish.restaurant_id,
            "quantity": cart_item.quantity,
            "unit_price": float(dish.price)
        })

    snapshot.sort(key=lambda item: item["item_id"])

    return snapshot


# -------------------------------------------------
# 4. PREVIEW ORDER
# -------------------------------------------------

@router.post("/preview")
def preview_order(
    data: PreviewOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    if profile is None:
        raise HTTPException(
            status_code=400,
            detail="User profile not found"
        )

    delivery_address = (
        data.delivery_address or profile.address
    )

    if not delivery_address or not delivery_address.strip():
        raise HTTPException(
            status_code=400,
            detail="Please provide a delivery address"
        )

    cart = get_active_cart(db, current_user.id)

    snapshot, subtotal = validate_cart(
        db,
        cart,
        profile
    )

    try:
        distance = calculate_delivery_distance(
            db,
            cart,
            data.delivery_lat,
            data.delivery_lng
        )

        pricing = calculate_pricing(
            subtotal,
            distance
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    estimated_eta = calculate_order_eta(
        db,
        cart,
        data.delivery_lat,
        data.delivery_lng
    )

    confirmation_id = str(uuid4())

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(minutes=10)
    )

    saved_snapshot = {
        "items": snapshot,
        "delivery_address": delivery_address,
        "city": profile.city,
        "delivery_lat": data.delivery_lat,
        "delivery_lng": data.delivery_lng,
        "estimated_delivery_minutes": estimated_eta,
        "pricing": pricing
    }

    confirmation = OrderConfirmation(
        confirmation_id=confirmation_id,
        user_id=current_user.id,
        cart_snapshot=saved_snapshot,
        expires_at=expires_at
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Order preview generated. Please confirm before placing the order.",
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "delivery_address": delivery_address,
        "city": profile.city,
        "items": snapshot,
        **pricing,
        "estimated_delivery_minutes": estimated_eta,
        "requires_confirmation": True,
        "high_value_confirmation_required": (
            pricing["grand_total"] > 2000
        )
    }


# -------------------------------------------------
# 5. PLACE ORDER
# -------------------------------------------------

@router.post("/place")
def place_order(
    data: PlaceOrderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.confirmation_id == data.confirmation_id,
        OrderConfirmation.user_id == current_user.id
    ).with_for_update().first()

    if confirmation is None:
        raise HTTPException(
            status_code=404,
            detail="Invalid confirmation ID"
        )

    now = datetime.now(timezone.utc)

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=409,
            detail="This confirmation ID has already been used"
        )

    if confirmation.expires_at <= now:
        raise HTTPException(
            status_code=410,
            detail="Confirmation ID has expired. Please preview again."
        )

    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    if profile is None:
        raise HTTPException(
            status_code=400,
            detail="User profile not found"
        )

    cart = get_active_cart(db, current_user.id)

    current_snapshot, subtotal = validate_cart(
        db,
        cart,
        profile
    )

    saved_snapshot = confirmation.cart_snapshot

    if current_snapshot != saved_snapshot["items"]:
        raise HTTPException(
            status_code=409,
            detail="Cart has changed. Please generate a new order preview."
        )

    saved_pricing = saved_snapshot.get("pricing")

    if not saved_pricing:
        raise HTTPException(
            status_code=409,
            detail="Pricing information is missing. Please preview again."
        )

    if round(float(subtotal), 2) != round(
        float(saved_pricing["item_subtotal"]), 2
    ):
        raise HTTPException(
            status_code=409,
            detail="Item price has changed. Please preview again."
        )

    if (
        saved_pricing["grand_total"] > 2000
        and not data.high_value_confirmed
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Order total exceeds INR 2,000. "
                "Additional explicit confirmation is required. "
                "The order has NOT been placed."
            )
        )

    new_order = Order(
        user_id=current_user.id,
        status="PLACED",
        delivery_address=saved_snapshot["delivery_address"],
        city=saved_snapshot["city"],
        total_amount=saved_pricing["grand_total"],
        delivery_lat=saved_snapshot["delivery_lat"],
        delivery_lng=saved_snapshot["delivery_lng"],
        estimated_delivery_minutes=saved_snapshot[
            "estimated_delivery_minutes"
        ],
        item_subtotal=saved_pricing["item_subtotal"],
        delivery_distance_km=saved_pricing["delivery_distance_km"],
        delivery_fee=saved_pricing["delivery_fee"],
        platform_fee=saved_pricing["platform_fee"],
        tax_amount=saved_pricing["tax_amount"]
    )

    db.add(new_order)
    db.flush()

    for item in saved_snapshot["items"]:
        dish = db.get(Dish, item["dish_id"])

        if dish is None:
            raise HTTPException(
                status_code=409,
                detail="A dish in the order no longer exists."
            )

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

    return {
        "message": "Order placed successfully",
        "order_id": new_order.id,
        "status": new_order.status,
        "total_amount": new_order.total_amount,
        "item_subtotal": new_order.item_subtotal,
        "delivery_distance_km": new_order.delivery_distance_km,
        "delivery_fee": new_order.delivery_fee,
        "platform_fee": new_order.platform_fee,
        "tax_amount": new_order.tax_amount,
        "delivery_address": new_order.delivery_address,
        "city": new_order.city,
        "estimated_delivery_minutes": new_order.estimated_delivery_minutes
    }


# -------------------------------------------------
# 6. TRACK ORDER
# -------------------------------------------------

@router.get("/{order_id}")
def track_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    items = db.query(OrderItem).filter(
        OrderItem.order_id == order.id
    ).all()

    return {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "item_subtotal": order.item_subtotal,
        "delivery_distance_km": order.delivery_distance_km,
        "delivery_fee": order.delivery_fee,
        "platform_fee": order.platform_fee,
        "tax_amount": order.tax_amount,
        "delivery_address": order.delivery_address,
        "city": order.city,
        "delivery_lat": order.delivery_lat,
        "delivery_lng": order.delivery_lng,
        "estimated_delivery_minutes": order.estimated_delivery_minutes,
        "created_at": order.created_at,
        "items": [
            {
                "dish_id": item.dish_id,
                "dish_name": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.quantity * item.unit_price
            }
            for item in items
        ]
    }


# -------------------------------------------------
# 7. CANCEL ORDER
# -------------------------------------------------

@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).with_for_update().first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if order.status != "PLACED":
        raise HTTPException(
            status_code=400,
            detail="Only orders with PLACED status can be cancelled"
        )

    order.status = "CANCELLED"

    db.commit()

    return {
        "message": "Order cancelled successfully",
        "order_id": order.id,
        "status": order.status
    }


# -------------------------------------------------
# 8. ORDER LIFECYCLE SIMULATOR
# -------------------------------------------------

@router.post("/{order_id}/simulate-next-status")
def simulate_order_status(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == current_user.id
    ).with_for_update().first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    lifecycle = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Cancelled orders cannot advance"
        )

    if order.status == "DELIVERED":
        raise HTTPException(
            status_code=400,
            detail="Order is already delivered"
        )

    if order.status not in lifecycle:
        raise HTTPException(
            status_code=400,
            detail="Invalid order status"
        )

    current_index = lifecycle.index(order.status)
    order.status = lifecycle[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "previous_status": lifecycle[current_index],
        "current_status": order.status
    }
