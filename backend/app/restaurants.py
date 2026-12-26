
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import exists

from app.database import get_db
from app.models import Restaurant, Dish

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("/")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_price: float | None = Query(default=None, gt=0),
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    # Filter restaurants by city
    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city}%"))

    # Filter restaurants by cuisine
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    # Filter by minimum restaurant rating
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)

    # Keep only restaurants having vegetarian dishes
    if veg_only:
        query = query.filter(
            exists().where(
                Dish.restaurant_id == Restaurant.id,
                Dish.veg_type == "veg"
            )
        )

    # Keep only restaurants having at least one dish
    # within the specified price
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

    return {
        "total": len(restaurants),
        "restaurants": [
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "rating": restaurant.rating,
                "is_open": restaurant.is_open,
                "price_band": restaurant.price_band
            }
            for restaurant in restaurants
        ]
    }
