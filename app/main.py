import os
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db import get_db
from app.models import Order, OrderItem, Refund
from app.serializers import serialize_order

app = FastAPI(title="Orders Service", version="1.5.0")

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "changeme")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/orders")
def list_orders(
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(Order)
    if status:
        query = query.filter(Order.status == status)

    total = query.with_entities(func.count(Order.id)).scalar()

    orders = (
        query.options(
            joinedload(Order.customer),
            selectinload(Order.items).joinedload(OrderItem.product),
            selectinload(Order.payments),
            selectinload(Order.events),
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    customer_ids = {o.customer_id for o in orders}
    lifetime = dict(
        db.query(Order.customer_id, func.count(Order.id))
        .filter(Order.customer_id.in_(customer_ids))
        .group_by(Order.customer_id)
        .all()
    ) if customer_ids else {}

    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "orders": [serialize_order(o, lifetime[o.customer_id]) for o in orders],
    }


class RefundIn(BaseModel):
    amount: float = Field(gt=0, description="Refund amount in dollars")
    reason: str = Field(min_length=3, max_length=200)


@app.post("/orders/{order_id}/refunds", status_code=201)
def create_refund(
    order_id: int,
    body: RefundIn,
    x_admin_token: str = Header(...),
    db: Session = Depends(get_db),
):
    """Issue a partial refund on an order (support dashboard, ticket OPS-430)."""
    if x_admin_token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="forbidden")

    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")

    amount_cents = int(body.amount * 100)
    paid = sum(p.amount_cents for p in order.payments if p.status == "captured")
    if amount_cents > paid:
        raise HTTPException(status_code=422, detail="refund exceeds amount paid")

    refund = Refund(order_id=order.id, amount_cents=amount_cents, reason=body.reason, created_at=datetime.utcnow())
    db.add(refund)
    db.commit()
    return {"id": refund.id, "order_id": order.id, "amount_cents": amount_cents}
