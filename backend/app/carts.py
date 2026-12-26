
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.database import get_db
from app.dependencies import get_current_user
from app.models import (
    User,
    UserProfile,
    Cart,
    CartItem,
    Dish
)

router = APIRouter(
    prefix="/api/cart",
    tags=["Cart"]
)


# -----------------------------
# Request Schemas
# -----------------------------

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


# -----------------------------
# Helper: Get or Create Cart
# -----------------------------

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
        db.commit()
        db.refresh(cart)

    return cart


# -----------------------------
# Helper: Build Cart Response
# -----------------------------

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


# -----------------------------
# 1. Add Dish to Cart
# -----------------------------

@router.post("/items")
def add_to_cart(
    data: AddToCartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # Check whether the dish exists
    dish = db.get(Dish, data.dish_id)

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    # Fetch user's dietary profile
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    if profile is None:
        raise HTTPException(
            status_code=400,
            detail="User profile not found"
        )

    # Dietary restrictions
    if profile.diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(
            status_code=403,
            detail="This dish does not match your vegetarian diet"
        )

    if profile.diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=403,
            detail="This dish is not Jain-friendly"
        )

    if profile.diet == "eggetarian" and dish.veg_type == "nonveg":
        raise HTTPException(
            status_code=403,
            detail="This dish does not match your eggetarian diet"
        )

    # Allergen restrictions
    user_allergens = {
        allergen.lower()
        for allergen in (profile.allergens or [])
    }

    dish_allergens = {
        allergen.lower()
        for allergen in (dish.allergens or [])
    }

    unsafe_allergens = user_allergens.intersection(
        dish_allergens
    )

    if unsafe_allergens:
        raise HTTPException(
            status_code=403,
            detail={
                "message": "Dish contains allergens from your profile",
                "allergens": sorted(unsafe_allergens)
            }
        )

    # Get or create active cart
    cart = get_or_create_cart(db, current_user.id)

    # Check existing cart item
    existing_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id
    ).first()

    if existing_item:

        new_quantity = existing_item.quantity + data.quantity

        if new_quantity > 20:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity per dish is 20"
            )

        existing_item.quantity = new_quantity

    else:

        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=data.quantity
            )
        )

    cart.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(cart)

    return {
        "message": "Dish added to cart successfully",
        "cart": build_cart_response(db, cart)
    }


# -----------------------------
# 2. View Cart
# -----------------------------

@router.get("/")
def view_cart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(db, current_user.id)

    return build_cart_response(db, cart)


# -----------------------------
# 3. Update Cart Item Quantity
# -----------------------------

@router.patch("/items/{item_id}")
def update_cart_item(
    item_id: int,
    data: UpdateCartItemRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(db, current_user.id)

    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    # Revalidate restrictions using current profile
    profile = db.query(UserProfile).filter(
        UserProfile.user_id == current_user.id
    ).first()

    dish = db.get(Dish, item.dish_id)

    if profile is None or dish is None:
        raise HTTPException(
            status_code=400,
            detail="User profile or dish not found"
        )

    if profile.diet == "veg" and dish.veg_type != "veg":
        raise HTTPException(
            status_code=403,
            detail="Dish violates vegetarian restriction"
        )

    if profile.diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=403,
            detail="Dish violates Jain dietary restriction"
        )

    if profile.diet == "eggetarian" and dish.veg_type == "nonveg":
        raise HTTPException(
            status_code=403,
            detail="Dish violates eggetarian restriction"
        )

    user_allergens = {
        a.lower() for a in (profile.allergens or [])
    }

    dish_allergens = {
        a.lower() for a in (dish.allergens or [])
    }

    if user_allergens.intersection(dish_allergens):
        raise HTTPException(
            status_code=403,
            detail="Dish contains a restricted allergen"
        )

    item.quantity = data.quantity
    cart.updated_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Cart quantity updated",
        "cart": build_cart_response(db, cart)
    }


# -----------------------------
# 4. Remove Dish from Cart
# -----------------------------

@router.delete("/items/{item_id}")
def remove_cart_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    cart = get_or_create_cart(db, current_user.id)

    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.cart_id == cart.id
    ).first()

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    db.delete(item)

    cart.updated_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Dish removed from cart",
        "cart": build_cart_response(db, cart)
    }
