# Entry point used by Docker: the same app from main.py, plus Prometheus metrics.
# (main.py stays unchanged; this file only adds GET /metrics.)
from prometheus_fastapi_instrumentator import Instrumentator

from main import app

Instrumentator().instrument(app).expose(app)
