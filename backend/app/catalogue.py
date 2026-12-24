"""Public discovery. Only structured catalogue fields leave this module."""

from math import asin, ceil, cos, radians, sin, sqrt
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import db
from .seed import Dish
from .synthetic import CITIES

router = APIRouter(prefix="/api")


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    q: str = Field(default="", max_length=100)
    cuisine: str = ""
    dish_terms: list[Annotated[str, Field(max_length=90)]] = Field(
        default_factory=list, max_length=20
    )
    veg: bool = False
    jain: bool = False
    open_only: bool = False
    min_rating: float = Field(default=0, ge=0, le=5)
    max_price: int | None = Field(default=None, gt=0)
    max_eta: int | None = Field(default=None, gt=0)
    min_spice: int = Field(default=0, ge=0, le=5)
    max_spice: int | None = Field(default=None, ge=0, le=5)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def paired_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Supply both coordinates")
        return self


class Search(Filters):
    city: str = "Bengaluru"


class MenuItem(Dish):
    restaurant: str
    restaurant_rating: float
    city: str
    cuisine: str
    is_open: bool
    distance_km: float
    eta_minutes: int


class Catalogue(BaseModel):
    source: str = "synthetic"
    cities: list[str]
    city: str
    dishes: list[MenuItem]


class RestaurantMenu(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    distance_km: float
    dishes: list[MenuItem]


def distance(origin, destination):
    lat, lon = map(radians, origin)
    lat2, lon2 = map(radians, destination)
    a = sin((lat2 - lat) / 2) ** 2 + cos(lat) * cos(lat2) * sin((lon2 - lon) / 2) ** 2
    return round(12742 * asin(sqrt(min(1, a))), 3)


def official(conn):
    return bool(
        conn.scalar(sa.select(sa.exists().where(db.restaurants.c.id == "R001")))
    )


def menu_rows(conn, filters: Filters, *, city=None, restaurant_id=None, item_ids=None):
    r, m, a = db.restaurants, db.items, db.links
    position = sa.func.row_number().over(
        partition_by=r.c.id, order_by=(m.c.rating.desc(), m.c.id)
    )
    query = (
        sa.select(
            m,
            r.c.name.label("restaurant"),
            r.c.rating.label("restaurant_rating"),
            r.c.city,
            r.c.cuisine,
            r.c.is_open,
            r.c.latitude,
            r.c.longitude,
            sa.func.array_agg(a.c.allergen)
            .filter(a.c.allergen.is_not(None))
            .label("allergens"),
        )
        .select_from(m.join(r).outerjoin(a))
        .group_by(m.c.id, r.c.id)
        .order_by(r.c.is_open.desc(), position, r.c.id)
    )
    use_v1 = official(conn)
    if use_v1 and item_ids is None:
        query = query.where(r.c.id.startswith("R"))
    if city is not None:
        query = query.where(r.c.city == city)
    if restaurant_id is not None:
        query = query.where(m.c.restaurant_id == restaurant_id)
    if item_ids is not None:
        query = query.where(m.c.id.in_(item_ids))
    if filters.open_only:
        query = query.where(r.c.is_open)
    if filters.cuisine:
        query = query.where(sa.func.lower(r.c.cuisine) == filters.cuisine.lower())
    if filters.veg:
        query = query.where(m.c.diet == "Veg")
    if filters.jain:
        query = query.where(m.c.jain)
    if filters.max_spice is not None:
        query = query.where(m.c.spice <= filters.max_spice)
    if filters.max_price is not None:
        query = query.where(m.c.price_inr <= filters.max_price)
    for term in filters.dish_terms:
        query = query.where(m.c.name.icontains(term, autoescape=True))
    if filters.q:
        query = query.where(
            sa.or_(
                m.c.name.icontains(filters.q, autoescape=True),
                r.c.name.icontains(filters.q, autoescape=True),
            )
        )
    query = query.where(
        r.c.rating >= filters.min_rating, m.c.spice >= filters.min_spice
    )
    dishes = []
    for row in conn.execute(query).mappings():
        values = dict(row)
        if use_v1 and row.id.startswith("syn-"):
            values["is_open"] = False
        destination = (values.pop("latitude"), values.pop("longitude"))
        origin = (
            CITIES[row.city]
            if filters.latitude is None
            else (filters.latitude, filters.longitude)
        )
        km = distance(origin, destination)
        eta = row.prep_minutes + ceil(km * 60 / 20)
        if filters.max_eta is not None and eta > filters.max_eta:
            continue
        values["allergens"] = sorted(row.allergens or [])
        if row.diet == "Veg" and row.photo == "ramen":
            # That photo shows egg and prawns.
            values["photo"] = "noodles"
        dishes.append(MenuItem(**values, distance_km=km, eta_minutes=eta))
    return dishes


@router.get("/catalogue")
def public_catalogue(
    filters: Annotated[Search, Query()], response: Response
) -> Catalogue:
    result = catalogue(filters)
    response.headers["Cache-Control"] = (
        "public, max-age=30, s-maxage=90, stale-while-revalidate=60"
    )
    return result


def catalogue(filters: Annotated[Search, Query()]) -> Catalogue:
    with db.engine().connect() as conn:
        cities = list(
            conn.scalars(
                sa.select(db.restaurants.c.city)
                .distinct()
                .order_by(db.restaurants.c.city)
            )
        )
        city = next(
            (c for c in cities if c.casefold() == filters.city.casefold()), None
        )
        if not city:
            raise HTTPException(404, "Unknown city")
        return Catalogue(
            source="twiggy_v1" if official(conn) else "synthetic",
            cities=cities,
            city=city,
            dishes=menu_rows(conn, filters, city=city),
        )


def group(dishes):
    results = {}
    for d in dishes:
        if d.restaurant_id not in results:
            results[d.restaurant_id] = RestaurantMenu(
                id=d.restaurant_id,
                name=d.restaurant,
                city=d.city,
                cuisine=d.cuisine,
                rating=d.restaurant_rating,
                is_open=d.is_open,
                distance_km=d.distance_km,
                dishes=[],
            )
        results[d.restaurant_id].dishes.append(d)
    return list(results.values())


@router.get("/restaurants")
def search(filters: Annotated[Search, Query()]) -> list[RestaurantMenu]:
    return group(catalogue(filters).dishes)


@router.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, filters: Annotated[Filters, Query()]) -> RestaurantMenu:
    with db.engine().connect() as conn:
        dishes = menu_rows(conn, filters, restaurant_id=restaurant_id)
        if dishes:
            return group(dishes)[0]
        original = menu_rows(
            conn,
            Filters(latitude=filters.latitude, longitude=filters.longitude),
            restaurant_id=restaurant_id,
        )
        if not original:
            raise HTTPException(404, "Unknown restaurant")
        return group(original)[0].model_copy(update={"dishes": []})
