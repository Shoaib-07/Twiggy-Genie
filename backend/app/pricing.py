
from decimal import Decimal, ROUND_HALF_UP

from app.models import CartItem, Dish, Restaurant


# Demo pricing configuration
BASE_DELIVERY_FEE = Decimal("20.00")
PER_KM_DELIVERY_FEE = Decimal("8.00")
PLATFORM_FEE = Decimal("0.00")
TAX_RATE = Decimal("0.00")


def money(value):
    """Round a monetary value to two decimal places."""
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def calculate_distance_km(lat1, lng1, lat2, lng2):
    """Calculate straight-line distance using the Haversine formula."""
    import math

    earth_radius_km = 6371.0

    coordinates = [
        lat1, lng1, lat2, lng2
    ]

    if any(value is None for value in coordinates):
        raise ValueError("Restaurant and delivery coordinates are required.")

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        coordinates
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return round(
        earth_radius_km
        * 2
        * math.atan2(math.sqrt(a), math.sqrt(1 - a)),
        2
    )


def calculate_delivery_distance(
    db,
    cart,
    delivery_lat,
    delivery_lng
):
    """
    For multi-restaurant carts, use the farthest restaurant distance.
    This is a demo pricing rule, not an actual road distance.
    """

    if delivery_lat is None or delivery_lng is None:
        raise ValueError("Delivery coordinates are required.")

    items = (
        db.query(CartItem, Dish, Restaurant)
        .join(Dish, CartItem.dish_id == Dish.id)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .filter(CartItem.cart_id == cart.id)
        .all()
    )

    if not items:
        raise ValueError("Cannot calculate delivery for an empty cart.")

    distances = []

    for cart_item, dish, restaurant in items:
        distance = calculate_distance_km(
            restaurant.lat,
            restaurant.lng,
            delivery_lat,
            delivery_lng
        )
        distances.append(distance)

    return max(distances)


def calculate_pricing(subtotal, delivery_distance_km):
    """
    Calculate the complete order price.

    Delivery fee = base fee + distance * per-km fee.
    Platform fee = zero for this demo.
    Tax = zero for this demo.
    """

    subtotal = money(subtotal)
    distance = Decimal(str(delivery_distance_km))

    delivery_fee = money(
        BASE_DELIVERY_FEE
        + distance * PER_KM_DELIVERY_FEE
    )

    platform_fee = money(PLATFORM_FEE)

    tax_amount = money(
        (subtotal + delivery_fee + platform_fee)
        * TAX_RATE
    )

    grand_total = money(
        subtotal
        + delivery_fee
        + platform_fee
        + tax_amount
    )

    return {
        "item_subtotal": float(subtotal),
        "delivery_distance_km": float(distance),
        "delivery_fee": float(delivery_fee),
        "platform_fee": float(platform_fee),
        "tax_amount": float(tax_amount),
        "tax_rate": float(TAX_RATE * 100),
        "grand_total": float(grand_total)
    }
