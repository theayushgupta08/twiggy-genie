from fastapi.testclient import TestClient
from app.main import app
from app.catalogue import distance

client = TestClient(app)


def test_filters_apply_to_same_dish():
    results = (
        client.get(
            "/api/restaurants",
            params=dict(
                city="pune",
                cuisine="north indian",
                veg=True,
                max_price=300,
                min_rating=3.5,
                max_eta=35,
                min_spice=2,
                open_only=True,
            ),
        )
        .raise_for_status()
        .json()
    )
    assert results
    for r in results:
        assert r["city"] == "Pune" and r["rating"] >= 3.5 and r["is_open"]
        assert r["cuisine"] == "North Indian" and r["dishes"]
        assert all(
            d["price_inr"] <= 300
            and d["diet"] == "Veg"
            and d["eta_minutes"] <= 35
            and d["spice"] >= 2
            for d in r["dishes"]
        )


def test_menu():
    path = "/api/restaurants/syn-01-01/menu"
    r = client.get(path).raise_for_status().json()
    assert len(r["dishes"]) == 25
    assert client.get(path + "?max_price=1").json()["dishes"] == []
    assert client.get("/api/restaurants/missing/menu").status_code == 404
    assert client.get(path + "?latitude=15").status_code == 422
    assert client.get("/api/restaurants?min_rating=6").status_code == 422


def test_travel():
    assert distance((0, 0), (0, 1)) == 111.195
    assert distance((0, 0), (0, 0)) == 0
    from app.synthetic import generate

    restaurant = generate()["restaurants"][0]
    params = {k: restaurant[k] for k in ("latitude", "longitude")}
    dishes = client.get("/api/restaurants/syn-01-01/menu", params=params).json()[
        "dishes"
    ]
    assert all(d["eta_minutes"] == d["prep_minutes"] for d in dishes)


def test_dish_terms_do_not_match_restaurant_brand():
    result = (
        client.get("/api/catalogue", params={"dish_terms": ["chicken", "burger"]})
        .raise_for_status()
        .json()
    )
    assert result["dishes"]
    for dish in result["dishes"]:
        assert "chicken" in dish["name"].lower()
        assert "burger" in dish["name"].lower()


def test_public_cache_only():
    assert "s-maxage" in client.get("/api/catalogue?city=Pune").headers["cache-control"]
    assert "s-maxage" not in client.get("/api/cart").headers.get("cache-control", "")
