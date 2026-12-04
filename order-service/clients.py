# Calls to other services (product-service, payment-service).
# Fault tolerance:
#   - retry (tenacity): try again with growing waits when the error is temporary
#   - circuit breaker (pybreaker): after many failures, stop calling for a while
import os

import httpx
import pybreaker
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

PRODUCT_URL = os.getenv("PRODUCT_SERVICE_URL", "http://localhost:8001")
PAYMENT_URL = os.getenv("PAYMENT_SERVICE_URL", "http://localhost:8002")

TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "3"))  # seconds per request
RETRY_ATTEMPTS = int(os.getenv("RETRY_ATTEMPTS", "3"))
RETRY_WAIT = float(os.getenv("RETRY_WAIT_SECONDS", "0.5"))  # 0.5s, 1s, 2s, ...
CB_FAIL_MAX = int(os.getenv("CB_FAIL_MAX", "5"))  # failures before the circuit opens
CB_RESET_TIMEOUT = int(os.getenv("CB_RESET_TIMEOUT", "30"))  # seconds the circuit stays open

# One breaker per service: if payment is down, product calls still work.
product_breaker = pybreaker.CircuitBreaker(
    fail_max=CB_FAIL_MAX, reset_timeout=CB_RESET_TIMEOUT, name="product-service")
payment_breaker = pybreaker.CircuitBreaker(
    fail_max=CB_FAIL_MAX, reset_timeout=CB_RESET_TIMEOUT, name="payment-service")


class ServiceUnavailable(Exception):
    """The other service did not answer, or answered with a 5xx error."""


@retry(
    stop=stop_after_attempt(RETRY_ATTEMPTS),
    wait=wait_exponential(multiplier=RETRY_WAIT, max=5),
    retry=retry_if_exception_type(ServiceUnavailable),  # only temporary errors
    reraise=True,
)
def _send(method: str, url: str, **kwargs) -> httpx.Response:
    try:
        res = httpx.request(method, url, timeout=TIMEOUT, **kwargs)
    except httpx.HTTPError as e:  # connection refused, timeout, ...
        raise ServiceUnavailable(str(e))
    if res.status_code >= 500:
        raise ServiceUnavailable(f"{url} returned {res.status_code}")
    # 4xx (e.g. 404, 409) is a normal answer: no retry, and not a breaker failure.
    return res


def _call(breaker: pybreaker.CircuitBreaker, method: str, url: str, **kwargs) -> httpx.Response:
    # The breaker wraps the whole retried call:
    # one breaker failure = all retry attempts failed.
    return breaker.call(_send, method, url, **kwargs)


def get_book(book_id: str):
    """Returns the book as a dict, or None if it does not exist."""
    res = _call(product_breaker, "GET", f"{PRODUCT_URL}/books/{book_id}")
    if res.status_code == 404:
        return None
    res.raise_for_status()
    return res.json()


def decrease_stock(book_id: str, quantity: int) -> bool:
    """Returns True if stock was decreased, False if there was not enough stock."""
    res = _call(product_breaker, "POST", f"{PRODUCT_URL}/books/{book_id}/decrease-stock",
                json={"quantity": quantity})
    if res.status_code in (404, 409):
        return False
    res.raise_for_status()
    return True


def create_payment(order_id: int, amount: float) -> dict:
    """Returns the payment dict; its 'status' is SUCCESS or FAILED."""
    res = _call(payment_breaker, "POST", f"{PAYMENT_URL}/payments",
                json={"order_id": order_id, "amount": amount})
    res.raise_for_status()
    return res.json()
