# MongoDB has no fixed tables, so "models" here are small helpers
# that convert between MongoDB documents and plain dicts.
from typing import Optional

from bson import ObjectId
from bson.errors import InvalidId


def to_object_id(book_id: str) -> Optional[ObjectId]:
    """Turn a string id into an ObjectId. Returns None if it is not valid."""
    try:
        return ObjectId(book_id)
    except (InvalidId, TypeError):
        return None


def book_from_doc(doc: dict) -> dict:
    """Mongo stores the id as '_id' (ObjectId). The API returns 'id' (string)."""
    book = dict(doc)
    book["id"] = str(book.pop("_id"))
    return book
