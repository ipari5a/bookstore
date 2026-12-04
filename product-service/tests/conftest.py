# Shared test setup: a fake in-memory MongoDB and a helper to make JWTs.
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import mongomock
import pytest
from fastapi.testclient import TestClient

# Make the service files (main.py, ...) importable from the tests folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from auth import ALGORITHM, SECRET_KEY  # noqa: E402
from database import get_books_collection  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture
def client():
    # Each test gets a fresh, empty fake database.
    fake_books = mongomock.MongoClient()["test_db"]["books"]
    app.dependency_overrides[get_books_collection] = lambda: fake_books
    yield TestClient(app)
    app.dependency_overrides.clear()


def make_token(user_id: str = "1", minutes: int = 30) -> str:
    # Same claims as user-service: sub, email, exp
    payload = {
        "sub": user_id,
        "email": "test@example.com",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


@pytest.fixture
def auth_headers():
    return {"Authorization": f"Bearer {make_token()}"}
