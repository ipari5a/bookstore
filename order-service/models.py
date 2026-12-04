# Table definition for orders.
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String

from database import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True)  # 'sub' from the JWT
    book_id = Column(String, nullable=False)  # MongoDB id from product-service
    quantity = Column(Integer, nullable=False)
    total_price = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # PENDING, PAID, FAILED, SHIPPED, ...
    message = Column(String, nullable=True)  # human-readable result
    payment_id = Column(Integer, nullable=True)  # id in payment-service
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
