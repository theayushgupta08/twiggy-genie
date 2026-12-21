from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import sqlalchemy as sa
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from . import db, identity
from .seed import Dish

app = FastAPI(title="Twiggy Genie", version="0.3.0")
app.include_router(identity.router)


class MenuItem(Dish):
    restaurant: str
    cuisine: str
    is_open: bool


class Catalogue(BaseModel):
    source: str = "synthetic"
    cities: list[str]
    city: str
    dishes: list[MenuItem]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/catalogue")
def catalogue(city: str = "Bengaluru") -> Catalogue:
    r, m, a = db.restaurants, db.items, db.links
    with db.engine().connect() as conn:
        cities = list(conn.scalars(sa.select(r.c.city).distinct().order_by(r.c.city)))
        if city not in cities:
            raise HTTPException(404, "Unknown city")
        # Interleave restaurants so the first page shows several cuisines.
        position = sa.func.row_number().over(
            partition_by=r.c.id, order_by=(m.c.rating.desc(), m.c.id)
        )
        query = (
            sa.select(
                m,
                r.c.name.label("restaurant"),
                r.c.cuisine,
                r.c.is_open,
                sa.func.array_agg(a.c.allergen)
                .filter(a.c.allergen.is_not(None))
                .label("allergens"),
            )
            .select_from(m.join(r).outerjoin(a))
            .where(r.c.city == city)
            .group_by(m.c.id, r.c.id)
            .order_by(r.c.is_open.desc(), position, r.c.id)
        )
        dishes = []
        for row in conn.execute(query).mappings():
            values = dict(row)
            values["allergens"] = sorted(values["allergens"] or [])
            dishes.append(MenuItem(**values))
    return Catalogue(cities=cities, city=city, dishes=dishes)


# FastAPI's default validation errors can include the submitted password.


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Check the submitted fields",
            "fields": [error["loc"] for error in exc.errors()],
        },
    )
