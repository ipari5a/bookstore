# Connection to MongoDB (each service has its own database).
import os

from pymongo import MongoClient

# Values come from environment variables, with local dev defaults.
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "product_db")

# MongoClient connects lazily, so creating it here is cheap.
client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=3000)


def get_books_collection():
    """FastAPI dependency: returns the 'books' collection.
    Tests override this with an in-memory fake (mongomock)."""
    return client[MONGO_DB]["books"]
