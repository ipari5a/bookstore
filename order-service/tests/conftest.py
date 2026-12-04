# Shared test setup: in-memory DB, fast retries, JWT helper, fake services.
import os
import sys
from datetime import datetime, timedelta, timezone

# Must be set BEFORE importing the service code.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["RETRY_WAIT_SECONDS"] = "0"  # no waiting between retries in tests
os.environ["PRODUCT_SERVICE_URL"] = "http://product"
os.environ["PAYMENT_SERVICE_URL"] = "http://payment"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import jwt  # noqa: E402
import pytest  # noqa: E402
import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import clients  # noqa: E402
import models  # noqa: E402
from auth import ALGORITHM, SECRET_KEY  # noqa: E402
from database import get_db  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    models.Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Every test starts with closed (working) circuit breakers.
    clients.product_breaker.close()
    clients.payment_breaker.close()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def services():
    """Fake product-service and payment-service (no real network)."""
    with respx.mock(assert_all_called=False) as mock:
        yield mock


def make_headers(user_id: str = "1") -> dict:
    payload = {"sub": user_id, "email": f"user{user_id}@example.com",
               "exp": datetime.now(timezone.utc) + timedelta(minutes=30)}
    return {"Authorization": f"Bearer {jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)}"}


@pytest.fixture(autouse=True)
def published(monkeypatch):
    """Instead of a real RabbitMQ, collect published messages in a list."""
    import messaging
    sent = []
    monkeypatch.setattr(messaging, "publish_order_placed", lambda msg: sent.append(msg) or True)
    return sent
