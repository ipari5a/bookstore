import json
from types import SimpleNamespace

import pytest

import consumer

MESSAGE = {"event": "order_placed", "order_id": 1, "user_id": "1", "email": "ali@example.com",
           "book_id": "abc", "book_title": "Clean Code", "quantity": 2,
           "total_price": 40.0, "status": "PAID"}


class FakeChannel:
    """Records basic_ack calls instead of talking to RabbitMQ."""
    def __init__(self):
        self.acked = []

    def basic_ack(self, delivery_tag):
        self.acked.append(delivery_tag)


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["rabbitmq_connected"] is False


def test_metrics_include_custom_counters(client):
    text = client.get("/metrics").text
    assert "notifications_sent_total" in text
    assert "notifications_failed_total" in text


def test_handle_message_builds_email(caplog):
    caplog.set_level("INFO")
    email = consumer.handle_message(json.dumps(MESSAGE).encode())
    assert "ali@example.com" in email
    assert "#1" in email and "Clean Code" in email and "$40.00" in email
    assert "[EMAIL SENT]" in caplog.text


def test_handle_message_counts(client):
    before = consumer.NOTIFICATIONS_SENT._value.get()
    consumer.handle_message(json.dumps(MESSAGE).encode())
    assert consumer.NOTIFICATIONS_SENT._value.get() == before + 1


def test_handle_invalid_message():
    with pytest.raises(ValueError):
        consumer.handle_message(b"not json")
    with pytest.raises(ValueError):
        consumer.handle_message(json.dumps({"order_id": 1}).encode())  # missing fields


def test_on_message_acks_valid_message():
    channel = FakeChannel()
    consumer.on_message(channel, SimpleNamespace(delivery_tag=5), None, json.dumps(MESSAGE).encode())
    assert channel.acked == [5]


def test_on_message_drops_invalid_message():
    channel = FakeChannel()
    before = consumer.NOTIFICATIONS_FAILED._value.get()
    consumer.on_message(channel, SimpleNamespace(delivery_tag=9), None, b"garbage")
    assert channel.acked == [9]  # acked, so it does not loop forever
    assert consumer.NOTIFICATIONS_FAILED._value.get() == before + 1
