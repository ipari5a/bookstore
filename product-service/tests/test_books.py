from tests.conftest import make_token

PAPER_BOOK = {"title": "Clean Code", "author": "Robert Martin", "price": 30.5, "stock": 10, "pages": 464}
EBOOK = {"title": "Python Tricks", "author": "Dan Bader", "price": 15, "stock": 100,
         "file_size_mb": 4.2, "format": "pdf"}


def create(client, headers, book):
    res = client.post("/books", json=book, headers=headers)
    assert res.status_code == 201
    return res.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics(client):
    client.get("/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "http_requests_total" in res.text


def test_create_and_get_book_keeps_extra_fields(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)
    assert book["pages"] == 464
    res = client.get(f"/books/{book['id']}")
    assert res.status_code == 200
    assert res.json()["title"] == "Clean Code"

    ebook = create(client, auth_headers, EBOOK)
    assert ebook["format"] == "pdf" and ebook["file_size_mb"] == 4.2


def test_create_requires_token(client):
    assert client.post("/books", json=PAPER_BOOK).status_code == 401


def test_create_rejects_bad_token(client):
    headers = {"Authorization": "Bearer not-a-real-token"}
    assert client.post("/books", json=PAPER_BOOK, headers=headers).status_code == 401


def test_create_rejects_expired_token(client):
    headers = {"Authorization": f"Bearer {make_token(minutes=-1)}"}
    assert client.post("/books", json=PAPER_BOOK, headers=headers).status_code == 401


def test_create_validates_input(client, auth_headers):
    bad = dict(PAPER_BOOK, price=-5)
    assert client.post("/books", json=bad, headers=auth_headers).status_code == 422


def test_list_books(client, auth_headers):
    create(client, auth_headers, PAPER_BOOK)
    create(client, auth_headers, EBOOK)
    assert len(client.get("/books").json()) == 2


def test_get_unknown_or_invalid_id_returns_404(client):
    assert client.get("/books/507f1f77bcf86cd799439011").status_code == 404
    assert client.get("/books/not-an-id").status_code == 404


def test_search_by_title_and_author(client, auth_headers):
    create(client, auth_headers, PAPER_BOOK)
    create(client, auth_headers, EBOOK)
    assert len(client.get("/books/search?q=clean").json()) == 1
    assert len(client.get("/books/search?q=BADER").json()) == 1
    assert client.get("/books/search?q=nothing").json() == []


def test_update_book(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)
    res = client.put(f"/books/{book['id']}", json={"price": 25}, headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["price"] == 25
    assert res.json()["title"] == "Clean Code"  # unchanged fields stay


def test_update_requires_token(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)
    assert client.put(f"/books/{book['id']}", json={"price": 1}).status_code == 401


def test_delete_book(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)
    assert client.delete(f"/books/{book['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/books/{book['id']}").status_code == 404


def test_decrease_stock(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)  # stock = 10
    res = client.post(f"/books/{book['id']}/decrease-stock", json={"quantity": 3})
    assert res.status_code == 200
    assert res.json()["stock"] == 7


def test_decrease_stock_not_enough(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)  # stock = 10
    res = client.post(f"/books/{book['id']}/decrease-stock", json={"quantity": 11})
    assert res.status_code == 409
    assert client.get(f"/books/{book['id']}").json()["stock"] == 10


def test_decrease_stock_invalid_quantity(client, auth_headers):
    book = create(client, auth_headers, PAPER_BOOK)
    res = client.post(f"/books/{book['id']}/decrease-stock", json={"quantity": 0})
    assert res.status_code == 422


def test_decrease_stock_unknown_book(client):
    res = client.post("/books/507f1f77bcf86cd799439011/decrease-stock", json={"quantity": 1})
    assert res.status_code == 404
