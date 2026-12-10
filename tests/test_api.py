from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


class FakeCursor:
    def __init__(self, state: dict):
        self.state = state
        self._one = None
        self._all = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, query: str, params=None):
        q = " ".join(query.split()).upper()
        if q == "SELECT 1":
            self._one = (1,)
        elif "SELECT ID FROM CUSTOMERS WHERE ID = %S" in q:
            cid = params[0]
            self._one = {"id": cid} if cid in self.state["customers"] else None
        elif "SELECT ID, CUSTOMER_ID FROM RECIPIENTS WHERE ID = %S" in q:
            rid = params[0]
            self._one = self.state["recipients"].get(rid)
        elif "INSERT INTO TRANSFERS" in q:
            cid, rid, amt, fee, tot = params
            tid = self.state["next_id"]
            self.state["next_id"] += 1
            row = {
                "id": tid,
                "customer_id": cid,
                "recipient_id": rid,
                "amount": Decimal(str(amt)),
                "fee": Decimal(str(fee)),
                "total": Decimal(str(tot)),
                "status": "PENDING",
                "created_at": datetime.now(timezone.utc),
            }
            self.state["transfers"][tid] = row
            self._one = row
        elif "SELECT ID, CUSTOMER_ID, RECIPIENT_ID, AMOUNT, FEE, TOTAL, STATUS, CREATED_AT FROM TRANSFERS WHERE ID = %S" in q:
            self._one = self.state["transfers"].get(params[0])
        elif "SELECT ID, STATUS FROM TRANSFERS WHERE ID = %S" in q:
            t = self.state["transfers"].get(params[0])
            self._one = {"id": t["id"], "status": t["status"]} if t else None
        elif "UPDATE TRANSFERS SET STATUS = 'CANCELLED'" in q:
            t = self.state["transfers"][params[0]]
            t["status"] = "CANCELLED"
            self._one = t
        elif "FROM TRANSFERS WHERE CUSTOMER_ID = %S AND STATUS = %S" in q:
            cid, st = params
            self._all = [
                t for t in self.state["transfers"].values()
                if t["customer_id"] == cid and t["status"] == st
            ]
        elif "FROM TRANSFERS WHERE CUSTOMER_ID = %S" in q:
            cid = params[0]
            self._all = [t for t in self.state["transfers"].values() if t["customer_id"] == cid]

    def fetchone(self):
        return self._one

    def fetchall(self):
        return self._all


class FakeConn:
    def __init__(self, state: dict):
        self.state = state

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def cursor(self):
        return FakeCursor(self.state)

    def commit(self):
        return None

    def rollback(self):
        return None

    def close(self):
        return None


def test_health_endpoint(monkeypatch):
    state = {"customers": {1}, "recipients": {}, "transfers": {}, "next_id": 1}

    @contextmanager
    def fake_conn():
        yield FakeConn(state)

    monkeypatch.setattr("src.main.get_connection", fake_conn)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_create_transfer_and_reject_invalid_amount(monkeypatch):
    state = {
        "customers": {1, 2},
        "recipients": {10: {"id": 10, "customer_id": 1}},
        "transfers": {},
        "next_id": 1,
    }

    @contextmanager
    def fake_conn():
        yield FakeConn(state)

    monkeypatch.setattr("src.main.get_connection", fake_conn)

    res = client.post("/transfers", json={"customerId": 1, "recipientId": 10, "amount": "100.00"})
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "PENDING"
    assert body["amount"] == "100.00"
    assert body["fee"] == "3.00"
    assert body["total"] == "103.00"

    bad = client.post("/transfers", json={"customerId": 1, "recipientId": 10, "amount": "5.00"})
    assert bad.status_code == 400
    assert "between USD 10.00 and USD 1000.00" in bad.json()["detail"]

    mismatch = client.post("/transfers", json={"customerId": 2, "recipientId": 10, "amount": "50.00"})
    assert mismatch.status_code == 400


def test_cancel_transfer_conflict_when_not_pending(monkeypatch):
    state = {
        "customers": {1},
        "recipients": {10: {"id": 10, "customer_id": 1}},
        "transfers": {
            1: {
                "id": 1,
                "customer_id": 1,
                "recipient_id": 10,
                "amount": Decimal("100.00"),
                "fee": Decimal("3.00"),
                "total": Decimal("103.00"),
                "status": "PAID",
                "created_at": datetime.now(timezone.utc),
            }
        },
        "next_id": 2,
    }

    @contextmanager
    def fake_conn():
        yield FakeConn(state)

    monkeypatch.setattr("src.main.get_connection", fake_conn)
    res = client.patch("/transfers/1/cancel")
    assert res.status_code == 409
