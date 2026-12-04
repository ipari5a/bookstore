# Product Service: manages books in MongoDB.
import re
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Query
from prometheus_fastapi_instrumentator import Instrumentator
from pymongo import ReturnDocument

from auth import get_current_user_id
from database import get_books_collection
from models import book_from_doc, to_object_id
from schemas import BookCreate, BookOut, BookUpdate, DecreaseStock

app = FastAPI(title="Product Service")

# Exposes Prometheus metrics at GET /metrics
Instrumentator().instrument(app).expose(app)


def find_book_or_404(books, book_id: str) -> dict:
    oid = to_object_id(book_id)
    doc = books.find_one({"_id": oid}) if oid else None
    if doc is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return doc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/books", response_model=BookOut, status_code=201)
def create_book(
    book: BookCreate,
    books=Depends(get_books_collection),
    user_id: str = Depends(get_current_user_id),  # JWT required
):
    doc = book.model_dump()  # includes extra fields like pages / format
    result = books.insert_one(doc)
    doc["_id"] = result.inserted_id
    return book_from_doc(doc)


@app.get("/books", response_model=List[BookOut])
def list_books(books=Depends(get_books_collection)):
    return [book_from_doc(d) for d in books.find()]


# NOTE: this route must come BEFORE /books/{book_id},
# otherwise "search" would be treated as a book id.
@app.get("/books/search", response_model=List[BookOut])
def search_books(q: str = Query(min_length=1), books=Depends(get_books_collection)):
    # Case-insensitive search in title or author. re.escape makes user input safe.
    pattern = {"$regex": re.escape(q), "$options": "i"}
    query = {"$or": [{"title": pattern}, {"author": pattern}]}
    return [book_from_doc(d) for d in books.find(query)]


@app.get("/books/{book_id}", response_model=BookOut)
def get_book(book_id: str, books=Depends(get_books_collection)):
    return book_from_doc(find_book_or_404(books, book_id))


@app.put("/books/{book_id}", response_model=BookOut)
def update_book(
    book_id: str,
    changes: BookUpdate,
    books=Depends(get_books_collection),
    user_id: str = Depends(get_current_user_id),  # JWT required
):
    find_book_or_404(books, book_id)
    # Only update the fields the client actually sent.
    data = changes.model_dump(exclude_unset=True)
    data.pop("id", None)
    data.pop("_id", None)
    if data:
        books.update_one({"_id": to_object_id(book_id)}, {"$set": data})
    return book_from_doc(find_book_or_404(books, book_id))


@app.delete("/books/{book_id}", status_code=204)
def delete_book(
    book_id: str,
    books=Depends(get_books_collection),
    user_id: str = Depends(get_current_user_id),  # JWT required
):
    find_book_or_404(books, book_id)
    books.delete_one({"_id": to_object_id(book_id)})


@app.post("/books/{book_id}/decrease-stock", response_model=BookOut)
def decrease_stock(
    book_id: str, body: DecreaseStock, books=Depends(get_books_collection)
):
    # Internal endpoint (called by order-service), no JWT.
    # Atomic: only decreases if stock >= quantity, so stock never goes negative.
    doc = find_book_or_404(books, book_id)
    updated = books.find_one_and_update(
        {"_id": doc["_id"], "stock": {"$gte": body.quantity}},
        {"$inc": {"stock": -body.quantity}},
        return_document=ReturnDocument.AFTER,
    )
    if updated is None:
        raise HTTPException(status_code=409, detail="Not enough stock")
    return book_from_doc(updated)
