# RabbitMQ consumer: reads 'order_placed' messages and "sends" an email (a log line).
import logging
import os
import time

import pika
from prometheus_client import Counter
from pydantic import ValidationError

from schemas import OrderPlaced

logger = logging.getLogger("notification-service")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
QUEUE_NAME = "order_placed"
RECONNECT_DELAY = 5  # seconds to wait before reconnecting to RabbitMQ

# Custom Prometheus metrics (shown at /metrics, useful for Grafana).
NOTIFICATIONS_SENT = Counter("notifications_sent_total", "Emails sent (simulated)")
NOTIFICATIONS_FAILED = Counter("notifications_failed_total", "Messages that could not be processed")

# Read by /health so we can see if the consumer is connected.
state = {"connected": False}


def build_email(order: OrderPlaced) -> str:
    title = order.book_title or f"book {order.book_id}"
    return (f"To: {order.email or 'user ' + order.user_id} | "
            f"Your order #{order.order_id} is confirmed: {order.quantity} x '{title}', "
            f"total ${order.total_price:.2f}. Thank you!")


def handle_message(body: bytes) -> str:
    """Parse one message and simulate sending the email. Raises ValueError if invalid."""
    try:
        order = OrderPlaced.model_validate_json(body)
    except ValidationError as e:
        raise ValueError(f"Invalid message: {e}")
    email = build_email(order)
    logger.info("[EMAIL SENT] %s", email)
    NOTIFICATIONS_SENT.inc()
    return email


def on_message(channel, method, properties, body):
    """Called by pika for every message."""
    try:
        handle_message(body)
    except ValueError as e:
        # A broken message will never become valid, so we drop it (ack)
        # instead of putting it back in the queue forever.
        logger.error("Dropping message: %s", e)
        NOTIFICATIONS_FAILED.inc()
    # Manual ack: the message is removed from the queue only AFTER we processed it.
    channel.basic_ack(delivery_tag=method.delivery_tag)


def run_consumer():
    """Runs forever. If RabbitMQ is down (or restarts), wait and reconnect."""
    while True:
        try:
            connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
            channel = connection.channel()
            channel.queue_declare(queue=QUEUE_NAME, durable=True)  # same settings as the publisher
            channel.basic_qos(prefetch_count=1)  # one message at a time
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=on_message)
            state["connected"] = True
            logger.info("Connected to RabbitMQ, waiting for messages on '%s'", QUEUE_NAME)
            channel.start_consuming()
        except Exception as e:
            logger.warning("RabbitMQ connection problem: %s. Retrying in %ss", e, RECONNECT_DELAY)
        state["connected"] = False
        time.sleep(RECONNECT_DELAY)
