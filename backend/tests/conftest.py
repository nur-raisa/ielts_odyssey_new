"""Integration tests run against a LIVE server (default http://127.0.0.1:8000) and the real MySQL database.
They RESET the database (schema + demo seed) at the start, so use a development database only.
"""
import itertools
import os
import uuid

import httpx
import pytest

BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")


@pytest.fixture(scope="session", autouse=True)
def reset_database():
    from app.scripts import init_db, seed
    init_db.main()
    seed.main()


@pytest.fixture(scope="session")
def client():
    with httpx.Client(base_url=BASE + "/api", timeout=30) as c:
        yield c


def login(client, identifier, password):
    r = client.post("/auth/login", json={"identifier": identifier, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def sara(client): return login(client, "student@demo.com", "student123")
@pytest.fixture(scope="session")
def teacher(client): return login(client, "teacher@demo.com", "teacher123")
@pytest.fixture(scope="session")
def admin(client): return login(client, "admin@demo.com", "admin123")


_counter = itertools.count(1)


@pytest.fixture
def new_student(client):
    """Factory: registers a brand-new student and returns (auth_headers, email, user_json)."""
    def make(password="Passw0rd!x"):
        email = f"test{next(_counter)}_{uuid.uuid4().hex[:6]}@demo.com"
        r = client.post("/auth/register", json={"name": "Test Student", "email": email, "password": password})
        assert r.status_code == 201, r.text
        return {"Authorization": "Bearer " + r.json()["access_token"]}, email, r.json()["user"]
    return make
