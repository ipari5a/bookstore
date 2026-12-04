# Table definition for payments.
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String

from database import Base


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    status = Column(String, nullable=False)  # "SUCCESS" or "FAILED"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
