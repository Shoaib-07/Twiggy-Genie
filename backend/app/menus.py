
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Restaurant, Dish

router = APIRouter(
    prefix="/api/restaurants",
    tags=["Menus"]
)


@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_only: bool = False,
    jain_only: bool = False,
    max_price: float | None = None,
    db: Session = Depends(get_db)
):
    # Check whether the restaurant exists
    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    # Fetch dishes belonging to this restaurant
    query = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    )

    if veg_only:
        query = query.filter(Dish.veg_type == "veg")

    if jain_only:
        query = query.filter(Dish.jain_friendly == True)

    if max_price is not None:
        query = query.filter(Dish.price <= max_price)

    dishes = query.order_by(Dish.rating.desc()).all()

    return {
        "restaurant": {
            "id": restaurant.id,
            "name": restaurant.name,
            "city": restaurant.city,
            "cuisine": restaurant.cuisine,
            "is_open": restaurant.is_open
        },
        "total_dishes": len(dishes),
        "menu": [
            {
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens,
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating
            }
            for dish in dishes
        ]
    }
