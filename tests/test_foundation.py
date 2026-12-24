"""Integration checks use a dedicated, seeded local database and fresh identities."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from api.index import app
from backend.auth import digest
from backend.database import carts, database, dishes, restaurants, sessions

BASE = {"city": "Bengaluru", "diet": "veg", "allergens": ["peanut"], "budget": 500}


@pytest.fixture(scope="module")
def server():
    if database().url.host not in {"127.0.0.1", "localhost"}:
        pytest.fail("Integration tests require local PostgreSQL")
    with TestClient(app) as c:
        yield c


def issue(c, **extra):
    reply = c.post("/api/eval/token", json={**BASE, **extra})
    assert reply.status_code == 200 and set(reply.json()) == {"token"}
    return {"Authorization": "Bearer " + reply.json()["token"]}


@pytest.fixture
def client(server):
    server.cookies.clear()
    return server


def test_seed_integrity(client):
    with database().connect() as db:

        def count(table, *filters):
            return db.scalar(select(func.count()).select_from(table).where(*filters))

        assert count(restaurants) == 120
        assert count(dishes) == 3000
        assert count(restaurants, restaurants.c.is_open.is_(False)) == 9
        assert count(dishes, dishes.c.spice_level == 0) == 430
        assert db.scalar(select(func.count(func.distinct(restaurants.c.city)))) == 6


def test_fresh_users(client):
    a, b = issue(client), issue(client)
    assert a != b
    with database().connect() as db:
        keys = [digest(h["Authorization"].split()[1]) for h in (a, b)]
        ids = db.scalars(
            select(sessions.c.user_id).where(sessions.c.digest.in_(keys))
        ).all()
        assert len(set(ids)) == 2
        assert (
            len(
                db.scalars(
                    select(carts.c.user_id).where(carts.c.user_id.in_(ids))
                ).all()
            )
            == 2
        )
    assert client.get("/api/cart", headers=a).json() == {"items": [], "revision": 0}
    assert client.put(
        "/api/profile", headers=a, json={**BASE, "city": "Pune"}
    ).is_success
    assert client.get("/api/profile", headers=b).json()["city"] == "Bengaluru"
    assert client.get("/api/restaurants/R001/menu", headers=a).status_code == 404


def test_login_and_edit(client):
    creds = {"email": f"{uuid4()}@example.test", "password": str(uuid4())}
    assert (
        client.post("/api/signup", json={**creds, "profile": BASE}).status_code == 201
    )
    assert client.post("/mcp", json={}).status_code == 401
    edited = {
        **BASE,
        "address": "Example Street",
        "allergens": ["moongfali", "tree nuts"],
        "diet": "jain",
    }
    assert client.put("/api/profile", json=edited).status_code == 200
    client.post("/api/logout")
    assert client.get("/api/profile").status_code == 401
    assert (
        client.post(
            "/api/login", json={**creds, "password": "wrong-password"}
        ).status_code
        == 401
    )
    assert client.post("/api/login", json=creds).is_success
    row = client.get("/api/profile").json()
    assert row["address"] == "Example Street" and row["diet"] == "jain"
    assert row["allergens"] == ["peanut", "tree_nut"]


def test_missing_budget(client):
    payload = {k: v for k, v in BASE.items() if k != "budget"}
    token = client.post("/api/eval/token", json=payload).json()["token"]
    assert (
        client.get("/api/profile", headers={"Authorization": "Bearer " + token}).json()[
            "budget"
        ]
        is None
    )


@pytest.mark.parametrize(
    "invalid",
    [
        {"budget": -1},
        {"allergens": ["mystery"]},
        {"city": "X"},
        {"diet": "x"},
        {"lat": 1},
        {"user_id": "x"},
    ],
)
def test_reject_invalid(client, invalid):
    assert client.post("/api/eval/token", json={**BASE, **invalid}).status_code == 422


def test_catalogue(client):
    headers = issue(client)
    result = client.get(
        "/api/restaurants",
        headers=headers,
        params={
            "query": "Dosa",
            "max_price": 272,
            "cuisine": "South Indian",
            "veg": True,
            "max_eta": 19,
        },
    ).json()
    assert [s["id"] for s in result["restaurants"]] == ["R085"]
    data = client.get("/api/restaurants/R085/menu", headers=headers).json()
    assert data["location_basis"] == "city_mean"
    items = {d["id"]: d for d in data["dishes"]}
    assert [items[k]["price"] for k in ["D2114", "D2111", "D2120"]] == [272, 409, 341]
    assert items["D2114"]["eta_minutes"] == 19
    assert (
        "description"
        not in client.get("/api/restaurants/R007/menu", headers=headers).text
    )
    assert "R013" not in client.get("/api/restaurants", headers=headers).text
    assert (
        "R013" in client.get("/api/restaurants?open_only=false", headers=headers).text
    )
    assert client.get("/api/restaurants?min_rating=5", headers=headers).is_success


def test_address_coordinates(client):
    with database().connect() as db:
        lat, lng = db.execute(
            select(restaurants.c.lat, restaurants.c.lng).where(
                restaurants.c.id == "R085"
            )
        ).one()
    headers = issue(client, lat=lat, lng=lng)
    result = client.get("/api/restaurants/R085/menu", headers=headers).json()
    assert (
        result["location_basis"] == "coordinates"
        and result["restaurant"]["travel_minutes"] == 0
    )


def test_protected_paths(client):
    assert client.get("/api/restaurants").status_code == 401
    for path in ["/mcp", "/mcp/", "/mcp/mcp"]:
        reply = client.post(path, json={}, follow_redirects=False)
        assert reply.status_code == (401 if path == "/mcp" else 404)
    assert (
        client.post(
            "/mcp", headers={"Authorization": "Bearer invalid"}, json={}
        ).status_code
        == 401
    )
    headers = issue(client)
    assert (
        client.post(
            "/mcp", headers={**headers, "Origin": "https://invalid.example"}, json={}
        ).status_code
        == 403
    )


def test_expired_token(client):
    headers = issue(client)
    key = digest(headers["Authorization"].split()[1])
    with database().begin() as conn:
        conn.execute(
            sessions.update()
            .where(sessions.c.digest == key)
            .values(expires_at=func.now())
        )
    assert client.get("/api/profile", headers=headers).status_code == 401
    assert client.post("/mcp", headers=headers, json={}).status_code == 401
