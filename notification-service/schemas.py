# Shape of the 'order_placed' message sent by order-service.
from typing import Optional

from pydantic import BaseModel


class OrderPlaced(BaseModel):
    event: str = "order_placed"
    order_id: int
    user_id: str
    email: Optional[str] = None
    book_id: str
    book_title: Optional[str] = None
    quantity: int
    total_price: float
    status: str
