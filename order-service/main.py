# Order Service: places orders by talking to product-service and payment-service.
import httpx
import pybreaker
from fastapi import Depends, FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.orm import Session

import clients
import messaging
import models
import schemas
from auth import get_current_user_id, get_token_payload
from database import engine, get_db

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Order Service")

# Exposes Prometheus metrics at GET /metrics
Instrumentator().instrument(app).expose(app)


def call_service(service_name: str, func, *args):
    """Run a client call and turn connection problems into a clear 503 error."""
    try:
        return func(*args)
    except pybreaker.CircuitBreakerError:
        raise HTTPException(
            status_code=503,
            detail=f"{service_name} is unavailable (circuit breaker is open). Try again later.")
    except clients.ServiceUnavailable:
        raise HTTPException(
            status_code=503,
            detail=f"{service_name} is not responding (gave up after retries). Try again later.")
    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=502,
            detail=f"{service_name} returned an unexpected error ({e.response.status_code}).")


def get_own_order(order_id: int, user_id: str, db: Session) -> models.Order:
    order = db.get(models.Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.user_id != user_id:
        raise HTTPException(status_code=403, detail="This order belongs to another user")
    return order


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/orders", response_model=schemas.OrderOut, status_code=201)
def create_order(
    data: schemas.OrderCreate,
    db: Session = Depends(get_db),
    token: dict = Depends(get_token_payload),  # JWT required
):
    user_id = token["sub"]

    # 1. Get the book and check stock.
    book = call_service("Product service", clients.get_book, data.book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    if book["stock"] < data.quantity:
        raise HTTPException(status_code=409, detail="Not enough stock")

    # 2. Save the order as PENDING first, so we have an order id for the payment.
    order = models.Order(
        user_id=user_id,
        book_id=data.book_id,
        quantity=data.quantity,
        total_price=round(book["price"] * data.quantity, 2),
        status="PENDING",
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    # 3. Pay. If payment-service is down, mark the order FAILED and return 503.
    try:
        payment = call_service("Payment service", clients.create_payment,
                               order.id, order.total_price)
    except HTTPException:
        order.status, order.message = "FAILED", "Payment service unavailable"
        db.commit()
        raise
    order.payment_id = payment["id"]

    # 4. On success, decrease stock. On failure, the order is FAILED.
    if payment["status"] != "SUCCESS":
        order.status, order.message = "FAILED", "Payment failed"
    else:
        try:
            decreased = call_service("Product service", clients.decrease_stock,
                                     data.book_id, data.quantity)
        except HTTPException:
            decreased = False
        if decreased:
            order.status, order.message = "PAID", "Order paid successfully"
        else:
            # Rare case (e.g. someone bought the last copies at the same moment).
            # A real shop would refund the payment here.
            order.status, order.message = "FAILED", "Paid, but stock could not be reserved"

    db.commit()
    db.refresh(order)

    # 5. Tell notification-service (through RabbitMQ) about successful orders only.
    if order.status == "PAID":
        messaging.publish_order_placed({
            "event": "order_placed",
            "order_id": order.id,
            "user_id": user_id,
            "email": token.get("email"),
            "book_id": order.book_id,
            "book_title": book.get("title"),
            "quantity": order.quantity,
            "total_price": order.total_price,
            "status": order.status,
        })
    return order


@app.get("/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    return get_own_order(order_id, user_id, db)


@app.put("/orders/{order_id}/status", response_model=schemas.OrderOut)
def update_order_status(
    order_id: int,
    data: schemas.StatusUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),  # only the owner can change it
):
    order = get_own_order(order_id, user_id, db)
    order.status = data.status
    db.commit()
    db.refresh(order)
    return order
