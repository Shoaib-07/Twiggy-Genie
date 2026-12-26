
import json
import sys
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

# Locate project folders
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.database import engine
from app.models import Restaurant, Dish


DATASET_DIR = ROOT_DIR / "dataset"


def load_json(filename):
    file_path = DATASET_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_restaurants():
    restaurants = load_json("restaurants.json")

    # Dataset price_band is numeric;
    # our database model stores it as a string.
    for restaurant in restaurants:
        restaurant["price_band"] = str(restaurant["price_band"])

    statement = insert(Restaurant).values(restaurants)

    statement = statement.on_conflict_do_update(
        index_elements=["id"],
        set_={
            key: getattr(statement.excluded, key)
            for key in restaurants[0]
            if key != "id"
        }
    )

    with engine.begin() as connection:
        connection.execute(statement)

    print(f"Restaurants imported: {len(restaurants)}")


def seed_dishes():
    dishes = load_json("dishes.json")

    statement = insert(Dish).values(dishes)

    statement = statement.on_conflict_do_update(
        index_elements=["id"],
        set_={
            key: getattr(statement.excluded, key)
            for key in dishes[0]
            if key != "id"
        }
    )

    with engine.begin() as connection:
        connection.execute(statement)

    print(f"Dishes imported: {len(dishes)}")


if __name__ == "__main__":
    print("Starting Twiggy Genie dataset import...")

    seed_restaurants()
    seed_dishes()

    print("Dataset import completed successfully!")
