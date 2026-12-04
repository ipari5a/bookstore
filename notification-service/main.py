# Notification Service: a RabbitMQ consumer plus a tiny web app
# (/health and /metrics) so Docker/Kubernetes can check it.
import logging
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

import consumer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Tests set this to "false" so no real RabbitMQ connection is made.
START_CONSUMER = os.getenv("START_CONSUMER", "true").lower() == "true"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if START_CONSUMER:
        # The consumer blocks forever, so it runs in a background thread.
        threading.Thread(target=consumer.run_consumer, daemon=True).start()
    yield


app = FastAPI(title="Notification Service", lifespan=lifespan)

# Exposes Prometheus metrics at GET /metrics
Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    return {"status": "ok", "rabbitmq_connected": consumer.state["connected"]}
