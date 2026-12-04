# Publishing events to RabbitMQ (asynchronous communication with notification-service).
import json
import logging
import os

import pika

logger = logging.getLogger("order-service")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
QUEUE_NAME = "order_placed"


def publish_order_placed(message: dict) -> bool:
    """Send one message to the 'order_placed' queue.
    Returns False (and logs) if RabbitMQ is not reachable: the order itself
    is already saved, so a messaging problem must not break the order."""
    try:
        params = pika.URLParameters(RABBITMQ_URL)
        params.connection_attempts = 1
        params.socket_timeout = 3
        connection = pika.BlockingConnection(params)
        try:
            channel = connection.channel()
            # durable=True: the queue survives a RabbitMQ restart.
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            channel.basic_publish(
                exchange="",
                routing_key=QUEUE_NAME,
                body=json.dumps(message),
                # Persistent: the message itself is written to disk.
                properties=pika.BasicProperties(
                    delivery_mode=pika.DeliveryMode.Persistent,
                    content_type="application/json",
                ),
            )
        finally:
            connection.close()
        logger.info("Published order_placed for order %s", message.get("order_id"))
        return True
    except Exception as e:  # any connection/channel problem
        logger.error("Could not publish order_placed for order %s: %s",
                     message.get("order_id"), e)
        return False
