# Payment Service: simulates charging money for an order.
import os
import random

from fastapi import Depends, FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.orm import Session

import models
import schemas
from database import engine, get_db

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Payment Service")

# Exposes Prometheus metrics at GET /metrics
Instrumentator().instrument(app).expose(app)

MESSAGES = {"SUCCESS": "Payment successful", "FAILED": "Payment failed"}


def failure_rate() -> float:
    """Chance (0.0 - 1.0) that a payment fails. Read on every call so it can be changed easily."""
    return float(os.getenv("FAILURE_RATE", "0.2"))


def to_out(payment: models.Payment) -> dict:
    """DB row -> response, plus a human-readable message."""
    return {
        "id": payment.id,
        "order_id": payment.order_id,
        "amount": payment.amount,
        "status": payment.status,
        "message": MESSAGES[payment.status],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/payments", response_model=schemas.PaymentOut, status_code=201)
def create_payment(data: schemas.PaymentCreate, db: Session = Depends(get_db)):
    # Simulate the bank: fail randomly according to FAILURE_RATE.
    status = "FAILED" if random.random() < failure_rate() else "SUCCESS"

    # Both results are saved, so we keep a full history of payment attempts.
    payment = models.Payment(order_id=data.order_id, amount=data.amount, status=status)
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return to_out(payment)


@app.get("/payments/{payment_id}", response_model=schemas.PaymentOut)
def get_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = db.get(models.Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return to_out(payment)
