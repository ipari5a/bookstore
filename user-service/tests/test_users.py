from security import decode_access_token

USER = {"email": "ali@example.com", "full_name": "Ali Ahmadi", "password": "secret123"}


def register(client, user=USER):
    return client.post("/register", json=user)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics(client):
    client.get("/health")
    assert "http_requests_total" in client.get("/metrics").text


def test_register(client):
    res = register(client)
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == USER["email"] and body["full_name"] == USER["full_name"]
    assert "password" not in body and "hashed_password" not in body


def test_register_duplicate_email(client):
    register(client)
    assert register(client).status_code == 400


def test_register_invalid_email(client):
    assert register(client, dict(USER, email="not-an-email")).status_code == 422


def test_login_returns_valid_jwt(client):
    user_id = register(client).json()["id"]
    res = client.post("/login", json={"email": USER["email"], "password": USER["password"]})
    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"
    claims = decode_access_token(res.json()["access_token"])
    # Other services rely on these claims:
    assert claims["sub"] == str(user_id)
    assert claims["email"] == USER["email"]
    assert "exp" in claims


def test_login_wrong_password(client):
    register(client)
    res = client.post("/login", json={"email": USER["email"], "password": "wrong"})
    assert res.status_code == 401


def test_login_unknown_email(client):
    res = client.post("/login", json={"email": "nobody@example.com", "password": "x"})
    assert res.status_code == 401
