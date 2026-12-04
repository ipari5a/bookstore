# Request / response shapes.
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# All statuses an order can have.
OrderStatus = Literal["PENDING", "PAID", "FAILED", "SHIPPED", "DELIVERED", "CANCELLED"]


class OrderCreate(BaseModel):
    book_id: str = Field(min_length=1)
    quantity: int = Field(gt=0)


class StatusUpdate(BaseModel):
    status: OrderStatus


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: str
    book_id: str
    quantity: int
    total_price: float
    status: str
    message: Optional[str] = None
    payment_id: Optional[int] = None
