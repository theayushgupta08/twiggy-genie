"""Import the Twiggy synthetic interchange format into a dedicated database."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Annotated, Literal

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator

from . import db
from .synthetic import CITIES, generate

Key = Annotated[str, Field(pattern=r"^syn-[0-9-]+$", max_length=64)]
Text = Annotated[str, Field(min_length=1)]
Rating = Annotated[float, Field(ge=0, le=5)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: Key
    name: Text
    rating: Rating


class Restaurant(Record):
    city: Text
    cuisine: Text
    description: str
    is_open: bool
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Dish(Record):
    restaurant_id: Key
    diet: Literal["Veg", "Egg", "Non-veg"]
    jain: bool
    spice: int = Field(ge=0, le=5)
    price_inr: PositiveInt
    prep_minutes: PositiveInt
    photo: Literal["burger", "pizza", "curry", "ramen", "samosa", "donuts"]
    allergens: list[Text]


class Dataset(BaseModel):
    restaurants: list[Restaurant]
    dishes: list[Dish]

    @model_validator(mode="after")
    def valid(self):
        if Counter(r.city for r in self.restaurants) != {city: 20 for city in CITIES}:
            raise ValueError("Expected 20 restaurants in each city")
        ids = {r.id for r in self.restaurants}
        if len(ids) != 120 or Counter(d.restaurant_id for d in self.dishes) != {
            rid: 25 for rid in ids
        }:
            raise ValueError("Expected 120 distinct restaurants with 25 dishes each")
        if len({d.id for d in self.dishes}) != 3000:
            raise ValueError("Duplicate dish ID")
        for d in self.dishes:
            if d.jain and d.diet != "Veg":
                raise ValueError("Jain dishes must be vegetarian")
            if len(set(d.allergens)) != len(d.allergens):
                raise ValueError("Repeated allergen")
        return self


def load(path: Path):
    if path.is_file():
        return Dataset.model_validate_json(path.read_text(encoding="utf-8"))
    data = {}
    for key in ("restaurants", "dishes"):
        with (path / f"{key}.csv").open(encoding="utf-8", newline="") as f:
            data[key] = list(csv.DictReader(f))
    for row in data["dishes"]:
        row["allergens"] = json.loads(row["allergens"])
    return Dataset.model_validate(data)


def export_csv(dataset: Dataset, path: Path):
    path.mkdir(parents=True, exist_ok=True)
    for key, rows in dataset.model_dump().items():
        with (path / f"{key}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            for row in rows:
                if key == "dishes":
                    row["allergens"] = json.dumps(row["allergens"])
                writer.writerow(row)


def upsert(conn, table, rows):
    stmt = insert(table)
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={c.name: stmt.excluded[c.name] for c in table.c if c.name != "id"},
        ),
        rows,
    )


def seed(conn, data: Dataset):
    # Refuse a mixed or changed ID set instead of silently growing the catalogue.
    for table, records in [(db.restaurants, data.restaurants), (db.items, data.dishes)]:
        existing = set(conn.scalars(sa.select(table.c.id)))
        if existing - {r.id for r in records}:
            raise ValueError(
                "Unexpected IDs in database. Use a dedicated fixture database."
            )
    upsert(conn, db.restaurants, [r.model_dump() for r in data.restaurants])
    upsert(conn, db.items, [d.model_dump(exclude={"allergens"}) for d in data.dishes])
    names = sorted({name for d in data.dishes for name in d.allergens})
    if names:
        conn.execute(
            insert(db.allergens).on_conflict_do_nothing(),
            [{"name": name} for name in names],
        )
    conn.execute(
        db.links.delete().where(db.links.c.item_id.in_([d.id for d in data.dishes]))
    )
    links = [dict(item_id=d.id, allergen=a) for d in data.dishes for a in d.allergens]
    if links:
        conn.execute(db.links.insert(), links)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input", type=Path, help="Catalogue JSON file or directory of CSVs"
    )
    parser.add_argument("--export", type=Path, help="Write CSVs instead of seeding")
    args = parser.parse_args()
    data = load(args.input) if args.input else Dataset.model_validate(generate())
    if args.export:
        export_csv(data, args.export)
    else:
        with db.engine().begin() as conn:
            seed(conn, data)
    print(f"{len(data.restaurants)} synthetic restaurants, {len(data.dishes)} dishes")
