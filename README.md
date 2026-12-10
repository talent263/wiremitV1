# Wiremit Transfers Service (Graduate Trainee Practical)

First version of Wiremit's USD transfers service built with **PostgreSQL**, **Python / FastAPI**, **Docker**, and **GitHub Actions**.

## Where I Focused & Why
* **Backend & Data Integrity:** Focused on exact decimal arithmetic (`decimal.Decimal` with `ROUND_HALF_UP`), strict transfer validation (`USD 10` to `USD 1,000`, customer existence, and recipient ownership), and PostgreSQL constraints (including a composite foreign key ensuring a recipient belongs to the transfer's customer).

## Assumptions & Notes
* **Transfer amount bounds vs. fee sample table:** `POST /transfers` enforces transfer amounts between `USD 10.00` and `USD 1,000.00` per the scenario brief, while `calculate_fee` computes 3% with a minimum fee of `USD 2.00` and is unit-tested across the brief's sample figures.
* **Monthly query scope:** Query (b) aggregates transfers within the current calendar month (`DATE_TRUNC('month', NOW())`) ordered by total amount descending.
* **Unfinished items:** Pagination on `GET /customers/{id}/transfers` and auth/idempotency keys on mutating endpoints are noted as next steps.

## Start the Service
1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL and the API with one command (loads `db/schema.sql` and seed data on first DB initialization):
   ```bash
   docker compose up --build
   ```
3. Verify health:
   ```bash
   curl http://localhost:8000/health
   ```

## Run Tests
```bash
PYTHONPATH=. pytest -v
```

## Run SQL Queries
```bash
psql "postgresql://wiremit:wiremit_dev_pass@localhost:5432/wiremit_transfers" -f db/queries.sql
```
