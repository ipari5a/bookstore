import pika

import messaging
from tests.conftest import make_headers
from tests.test_orders import ORDER, mock_book, mock_decrease, mock_payment

# The real function, saved before the 'published' fixture replaces it in each test.
REAL_PUBLISH = messaging.publish_order_placed


def test_paid_order_publishes_message(client, services, published):
    mock_book(services)
    mock_payment(services, "SUCCESS")
    mock_decrease(services)
    order = client.post("/orders", json=ORDER, headers=make_headers("1")).json()
    assert len(published) == 1
    msg = published[0]
    assert msg["event"] == "order_placed"
    assert msg["order_id"] == order["id"]
    assert msg["email"] == "user1@example.com"
    assert msg["book_title"] == "Clean Code"
    assert msg["quantity"] == 2 and msg["total_price"] == 40.0
    assert msg["status"] == "PAID"


def test_failed_order_publishes_nothing(client, services, published):
    mock_book(services)
    mock_payment(services, "FAILED")
    client.post("/orders", json=ORDER, headers=make_headers())
    assert published == []


def test_rabbitmq_down_does_not_break_order(client, services, monkeypatch):
    # Use the REAL publish function, but make the connection fail.
    monkeypatch.setattr(messaging, "publish_order_placed", REAL_PUBLISH)

    def broken_connection(params):
        raise pika.exceptions.AMQPConnectionError("RabbitMQ is down")

    monkeypatch.setattr(pika, "BlockingConnection", broken_connection)
    mock_book(services)
    mock_payment(services, "SUCCESS")
    mock_decrease(services)
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 201
    assert res.json()["status"] == "PAID"


def test_publish_returns_false_when_rabbitmq_down(monkeypatch):
    monkeypatch.setattr(messaging, "RABBITMQ_URL", "amqp://guest:guest@127.0.0.1:1/")
    assert REAL_PUBLISH({"order_id": 1}) is False
