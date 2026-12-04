import os
import sys

import pytest
from fastapi.testclient import TestClient

os.environ["START_CONSUMER"] = "false"  # no real RabbitMQ in unit tests
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import app  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
