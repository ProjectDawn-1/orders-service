# Orders Service

Internal FastAPI service behind the order history screen of the mobile app (v3.x) and the
support dashboard. SQLAlchemy 2.x ORM, Alembic migrations, SQLite locally. Requires Python 3.11+.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed            # ~60k orders of synthetic data, takes a few seconds
uvicorn app.main:app --reload # http://127.0.0.1:8000/docs
```

## Checks

```bash
pytest -q                       # includes the mobile-app contract test (tests/golden/)
python scripts/bench.py         # latency + SQL query count for GET /orders
SQL_ECHO=1 uvicorn app.main:app # log every SQL statement
```

## Known issues

- PERF-88: `GET /orders` is slow on production-sized data. Mobile team SLO is p95 < 300 ms.
  The response shape is a contract with mobile v3.x and must not change.

## Before merging

- `pytest -q` must pass, including `tests/golden/` (mobile contract) and `tests/test_query_budget.py`.
- Schema changes need an Alembic migration; `alembic check` must report no new operations.
- Run `python scripts/premerge.py` (or the **premerge** run configuration) and paste its output into the PR. It checks all of the above on scratch databases.

## Refunds (OPS-430)

`POST /orders/{id}/refunds` with header `X-Admin-Token` and body `{"amount": 12.50, "reason": "..."}`
issues a partial refund. Used by the support dashboard.
