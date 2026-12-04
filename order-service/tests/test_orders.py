import httpx

import clients
from tests.conftest import make_headers

BOOK_ID = "6b127698edeffc010c2ebc37"
BOOK = {"id": BOOK_ID, "title": "Clean Code", "author": "Robert Martin", "price": 20.0, "stock": 10}
ORDER = {"book_id": BOOK_ID, "quantity": 2}


def mock_book(services, book=BOOK):
    return services.get(f"http://product/books/{BOOK_ID}").respond(200, json=book)


def mock_payment(services, status="SUCCESS"):
    body = {"id": 7, "order_id": 1, "amount": 40.0, "status": status, "message": "x"}
    return services.post("http://payment/payments").respond(201, json=body)


def mock_decrease(services, code=200):
    return services.post(f"http://product/books/{BOOK_ID}/decrease-stock").respond(code, json={})


# ---------- basic ----------

def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics(client):
    client.get("/health")
    assert "http_requests_total" in client.get("/metrics").text


def test_create_order_requires_token(client):
    assert client.post("/orders", json=ORDER).status_code == 401


def test_create_order_invalid_quantity(client):
    res = client.post("/orders", json={"book_id": BOOK_ID, "quantity": 0}, headers=make_headers())
    assert res.status_code == 422


# ---------- happy path and business errors ----------

def test_create_order_paid(client, services):
    mock_book(services)
    pay = mock_payment(services, "SUCCESS")
    dec = mock_decrease(services)
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "PAID"
    assert body["total_price"] == 40.0
    assert body["payment_id"] == 7
    assert body["user_id"] == "1"
    # payment got the right amount, stock was decreased by the quantity
    assert pay.calls.last.request.read() == b'{"order_id":1,"amount":40.0}'
    assert dec.calls.last.request.read() == b'{"quantity":2}'


def test_create_order_payment_failed(client, services):
    mock_book(services)
    mock_payment(services, "FAILED")
    dec = mock_decrease(services)
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 201
    assert res.json()["status"] == "FAILED"
    assert res.json()["message"] == "Payment failed"
    assert dec.call_count == 0  # stock must NOT change when payment failed


def test_create_order_book_not_found(client, services):
    services.get(f"http://product/books/{BOOK_ID}").respond(404, json={"detail": "Book not found"})
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 404


def test_create_order_not_enough_stock(client, services):
    mock_book(services, dict(BOOK, stock=1))
    pay = mock_payment(services)
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 409
    assert pay.call_count == 0  # no payment when stock is too low


def test_stock_taken_after_payment(client, services):
    mock_book(services)
    mock_payment(services, "SUCCESS")
    mock_decrease(services, 409)  # someone else bought the last copies
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.json()["status"] == "FAILED"


# ---------- retry ----------

def test_retry_then_success(client, services):
    # Product service fails twice with 500, then works: retry hides the problem.
    services.get(f"http://product/books/{BOOK_ID}").mock(side_effect=[
        httpx.Response(500), httpx.Response(500), httpx.Response(200, json=BOOK)])
    mock_payment(services)
    mock_decrease(services)
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 201
    assert res.json()["status"] == "PAID"


def test_retry_gives_up_with_503(client, services):
    route = services.get(f"http://product/books/{BOOK_ID}").mock(
        side_effect=httpx.ConnectError("connection refused"))
    res = client.post("/orders", json=ORDER, headers=make_headers())
    assert res.status_code == 503
    assert "not responding" in res.json()["detail"]
    assert route.call_count == clients.RETRY_ATTEMPTS  # 3 tries


def test_no_retry_on_404(client, services):
    route = services.get(f"http://product/books/{BOOK_ID}").respond(404)
    client.post("/orders", json=ORDER, headers=make_headers())
    assert route.call_count == 1


def test_payment_down_marks_order_failed(client, services):
    mock_book(services)
    services.post("http://payment/payments").mock(side_effect=httpx.ConnectError("down"))
    headers = make_headers()
    res = client.post("/orders", json=ORDER, headers=headers)
    assert res.status_code == 503
    # The order was saved first and is now FAILED.
    order = client.get("/orders/1", headers=headers).json()
    assert order["status"] == "FAILED"
    assert order["message"] == "Payment service unavailable"


# ---------- circuit breaker ----------

def test_circuit_breaker_opens(client, services):
    route = services.get(f"http://product/books/{BOOK_ID}").mock(
        side_effect=httpx.ConnectError("down"))
    headers = make_headers()
    for _ in range(clients.CB_FAIL_MAX):
        assert client.post("/orders", json=ORDER, headers=headers).status_code == 503
    calls_before = route.call_count

    # Now the circuit is open: we fail fast without calling product-service.
    res = client.post("/orders", json=ORDER, headers=headers)
    assert res.status_code == 503
    assert "circuit breaker is open" in res.json()["detail"]
    assert route.call_count == calls_before
    assert clients.product_breaker.current_state == "open"


def test_business_errors_do_not_open_circuit(client, services):
    services.get(f"http://product/books/{BOOK_ID}").respond(404)
    for _ in range(clients.CB_FAIL_MAX + 2):
        assert client.post("/orders", json=ORDER, headers=make_headers()).status_code == 404
    assert clients.product_breaker.current_state == "closed"


# ---------- get and update ----------

def place_paid_order(client, services, user_id="1"):
    mock_book(services)
    mock_payment(services)
    mock_decrease(services)
    return client.post("/orders", json=ORDER, headers=make_headers(user_id)).json()


def test_get_own_order(client, services):
    order = place_paid_order(client, services)
    res = client.get(f"/orders/{order['id']}", headers=make_headers("1"))
    assert res.status_code == 200
    assert res.json()["id"] == order["id"]


def test_get_other_users_order_forbidden(client, services):
    order = place_paid_order(client, services, user_id="1")
    assert client.get(f"/orders/{order['id']}", headers=make_headers("2")).status_code == 403


def test_get_unknown_order(client):
    assert client.get("/orders/999", headers=make_headers()).status_code == 404


def test_update_status(client, services):
    order = place_paid_order(client, services)
    res = client.put(f"/orders/{order['id']}/status", json={"status": "SHIPPED"},
                     headers=make_headers("1"))
    assert res.status_code == 200
    assert res.json()["status"] == "SHIPPED"


def test_update_status_other_user_forbidden(client, services):
    order = place_paid_order(client, services, user_id="1")
    res = client.put(f"/orders/{order['id']}/status", json={"status": "SHIPPED"},
                     headers=make_headers("2"))
    assert res.status_code == 403


def test_update_status_invalid_value(client, services):
    order = place_paid_order(client, services)
    res = client.put(f"/orders/{order['id']}/status", json={"status": "FLYING"},
                     headers=make_headers("1"))
    assert res.status_code == 422
