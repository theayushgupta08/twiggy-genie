"""Read-only fixture API for the foundation milestone."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, PositiveInt

app = FastAPI(title="Twiggy Genie", version="0.1.0")

CITIES = ("Bengaluru", "Delhi", "Mumbai", "Hyderabad", "Pune", "Chennai")


class Dish(BaseModel):
    id: str
    name: str
    restaurant: str
    price_inr: PositiveInt
    diet: Literal["Veg", "Egg", "Non-veg"]
    allergens: list[str]
    prep_minutes: PositiveInt


class Catalogue(BaseModel):
    source: Literal["synthetic"]
    cities: dict[str, list[Dish]]


# Each tuple describes an illustrative recipe, with prices in whole rupees.
RECIPES = (
    ("curry", "Paneer masala & naan", "Tandoor House", 249, "Veg", ["Milk", "Wheat", "Cashew"], 20),
    ("ramen", "Chilli egg ramen", "Noodle Club", 285, "Egg", ["Egg", "Wheat", "Soy"], 18),
    ("pizza", "Pepperoni pizza", "Slice Society", 349, "Non-veg", ["Milk", "Wheat"], 25),
    ("samosa", "Punjabi samosas", "Chai Street", 99, "Veg", ["Wheat", "Peanut"], 10),
    ("burger", "Double chicken burger", "Stack Kitchen", 269, "Non-veg", ["Milk", "Egg", "Wheat"], 15),
    ("donuts", "Chocolate doughnuts", "Sugar Loop", 159, "Egg", ["Milk", "Egg", "Wheat"], 8),
)


def city_menu(index: int) -> list[Dish]:
    return [
        Dish(
            id=key, name=name, restaurant=restaurant, price_inr=price + index * 5,
            diet=diet, allergens=allergens, prep_minutes=prep,
        )
        for key, name, restaurant, price, diet, allergens, prep in RECIPES
    ]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/catalogue")
def catalogue() -> Catalogue:
    return Catalogue(
        source="synthetic",
        cities={city: city_menu(i) for i, city in enumerate(CITIES)},
    )
