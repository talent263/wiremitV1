from decimal import Decimal
from typing import Any
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.db import get_connection
from src.fees import calculate_transfer_breakdown

ALLOWED_STATUSES = {"PENDING", "PAID", "FAILED", "CANCELLED"}

app = FastAPI(title="Wiremit Transfers Service", version="0.1.0")


class CreateTransferRequest(BaseModel):
    customerId: int = Field(..., gt=0)
    recipientId: int = Field(..., gt=0)
    amount: Decimal


def _format_transfer(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": str(Decimal(str(row["amount"])).quantize(Decimal("0.01"))),
        "fee": str(Decimal(str(row["fee"])).quantize(Decimal("0.01"))),
        "total": str(Decimal(str(row["total"])).quantize(Decimal("0.01"))),
        "status": row["status"],
        "createdAt": row["created_at"].isoformat() if hasattr(row["created_at"], "isoformat") else str(row["created_at"]),
    }


@app.get("/health")
def health_check():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return {"status": "ok"}
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "detail": f"Database unreachable: {exc}"},
        )


@app.post("/transfers", status_code=status.HTTP_201_CREATED)
def create_transfer(payload: CreateTransferRequest):
    try:
        amount_2dp, fee_2dp, total_2dp = calculate_transfer_breakdown(payload.amount)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM customers WHERE id = %s", (payload.customerId,))
            if cur.fetchone() is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Customer {payload.customerId} does not exist.",
                )

            cur.execute(
                "SELECT id, customer_id FROM recipients WHERE id = %s",
                (payload.recipientId,),
            )
            recipient = cur.fetchone()
            if recipient is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Recipient {payload.recipientId} does not exist.",
                )
            if recipient["customer_id"] != payload.customerId:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Recipient {payload.recipientId} does not belong to customer {payload.customerId}.",
                )

            cur.execute(
                """
                INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
                VALUES (%s, %s, %s, %s, %s, 'PENDING')
                RETURNING id, customer_id, recipient_id, amount, fee, total, status, created_at
                """,
                (payload.customerId, payload.recipientId, amount_2dp, fee_2dp, total_2dp),
            )
            created = cur.fetchone()
            return _format_transfer(created)


@app.get("/transfers/{transfer_id}")
def get_transfer(transfer_id: int):
    if transfer_id <= 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
                FROM transfers
                WHERE id = %s
                """,
                (transfer_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")
            return _format_transfer(row)


@app.patch("/transfers/{transfer_id}/cancel")
def cancel_transfer(transfer_id: int):
    if transfer_id <= 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, status FROM transfers WHERE id = %s",
                (transfer_id,),
            )
            existing = cur.fetchone()
            if existing is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found.")
            if existing["status"] != "PENDING":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot cancel transfer with status '{existing['status']}'. Only PENDING transfers can be cancelled.",
                )

            cur.execute(
                """
                UPDATE transfers
                SET status = 'CANCELLED'
                WHERE id = %s
                RETURNING id, customer_id, recipient_id, amount, fee, total, status, created_at
                """,
                (transfer_id,),
            )
            updated = cur.fetchone()
            return _format_transfer(updated)


@app.get("/customers/{customer_id}/transfers")
def list_customer_transfers(
    customer_id: int,
    status_filter: str | None = Query(default=None, alias="status"),
):
    if status_filter is not None and status_filter not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status filter '{status_filter}'. Allowed values: {sorted(ALLOWED_STATUSES)}.",
        )

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM customers WHERE id = %s", (customer_id,))
            if cur.fetchone() is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

            if status_filter is not None:
                cur.execute(
                    """
                    SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
                    FROM transfers
                    WHERE customer_id = %s AND status = %s
                    ORDER BY created_at DESC, id DESC
                    """,
                    (customer_id, status_filter),
                )
            else:
                cur.execute(
                    """
                    SELECT id, customer_id, recipient_id, amount, fee, total, status, created_at
                    FROM transfers
                    WHERE customer_id = %s
                    ORDER BY created_at DESC, id DESC
                    """,
                    (customer_id,),
                )
            rows = cur.fetchall()
            return {"customerId": customer_id, "transfers": [_format_transfer(r) for r in rows]}
