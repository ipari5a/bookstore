def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics(client):
    client.get("/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "http_requests_total" in res.text


def test_payment_success(client, monkeypatch):
    monkeypatch.setenv("FAILURE_RATE", "0")  # never fail
    res = client.post("/payments", json={"order_id": 1, "amount": 30.5})
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "SUCCESS"
    assert body["message"] == "Payment successful"
    assert body["order_id"] == 1 and body["amount"] == 30.5


def test_payment_failed(client, monkeypatch):
    monkeypatch.setenv("FAILURE_RATE", "1")  # always fail
    res = client.post("/payments", json={"order_id": 2, "amount": 10})
    assert res.status_code == 201
    assert res.json()["status"] == "FAILED"
    assert res.json()["message"] == "Payment failed"


def test_failed_payment_is_saved(client, monkeypatch):
    monkeypatch.setenv("FAILURE_RATE", "1")
    pay_id = client.post("/payments", json={"order_id": 3, "amount": 10}).json()["id"]
    res = client.get(f"/payments/{pay_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "FAILED"


def test_get_payment(client, monkeypatch):
    monkeypatch.setenv("FAILURE_RATE", "0")
    pay_id = client.post("/payments", json={"order_id": 4, "amount": 99}).json()["id"]
    res = client.get(f"/payments/{pay_id}")
    assert res.status_code == 200
    assert res.json() == {"id": pay_id, "order_id": 4, "amount": 99.0,
                          "status": "SUCCESS", "message": "Payment successful"}


def test_get_unknown_payment(client):
    assert client.get("/payments/9999").status_code == 404


def test_default_failure_rate_is_roughly_20_percent(client, monkeypatch):
    monkeypatch.delenv("FAILURE_RATE", raising=False)  # use default 0.2
    statuses = [client.post("/payments", json={"order_id": 1, "amount": 1}).json()["status"]
                for _ in range(300)]
    failed = statuses.count("FAILED")
    assert 20 < failed < 110  # wide range so the test is not flaky


def test_invalid_input(client):
    assert client.post("/payments", json={"order_id": 1, "amount": 0}).status_code == 422
    assert client.post("/payments", json={"order_id": -1, "amount": 5}).status_code == 422
    assert client.post("/payments", json={"amount": 5}).status_code == 422
