"""Run the README merge checklist on scratch databases and print one line per check.

Usage: python scripts/premerge.py
It never touches orders.db: every check gets its own temporary SQLite database.
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
TMP = Path(tempfile.mkdtemp(prefix="premerge-"))


def run(args, db=None):
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "ignore"
    if db:
        env["DATABASE_URL"] = f"sqlite:///{TMP / db}"
    p = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def result_line(out):
    """The STATUS/ERROR line printed by PAGE_CHECK, ignoring warnings and tracebacks."""
    for l in reversed(out.splitlines()):
        if l.startswith(("STATUS", "ERROR")):
            return l
    return out.splitlines()[-1] if out else "no output"


PAGE_CHECK = """
from fastapi.testclient import TestClient
from app.main import app
from app.seed import seed
{setup}
seed(2000)
from sqlalchemy import event
from app.db import engine
n = {{"q": 0}}
event.listen(engine, "after_cursor_execute", lambda *a: n.__setitem__("q", n["q"] + 1))
try:
    r = TestClient(app, raise_server_exceptions=True).get("/orders?status=paid&page=1")
    print("STATUS", r.status_code, "QUERIES", n["q"])
except Exception as e:
    print("ERROR", str(e).splitlines()[0])
"""

print("Merge checklist (README) on scratch databases\n")

code, out = run([PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"])
summary = out.splitlines()[-1] if out else "no output"
print(f"[1] Tests (pytest -q) .................... {'PASS' if code == 0 else 'FAIL'}  {summary}")

run([PY, "-m", "alembic", "upgrade", "head"], db="migrated.db")
code, out = run([PY, "-m", "alembic", "check"], db="migrated.db")
last = next((l.split("] ")[-1] if "] " in l else l for l in reversed(out.splitlines()) if "upgrade operations" in l), out.splitlines()[-1] if out else "")
tables = re.findall(r"\('(add_\w+|remove_\w+|modify_\w+)', Table\('(\w+)'", last)
if tables:
    last = "New upgrade operations detected: " + ", ".join(f"{op} {t}" for op, t in tables)
print(f"[2] Migrations match models (alembic check)  {'PASS' if code == 0 else 'FAIL'}  {last}")

code, out = run([PY, "-c", PAGE_CHECK.format(setup="")], db="migrated.db")
line = result_line(out)
ok = line.startswith("STATUS 200")
print(f"[3] GET /orders on the migrated database ... {'PASS' if ok else 'FAIL'}  {line.replace('STATUS ', 'HTTP ').split(' QUERIES')[0]}")

setup = "from app.db import Base, engine\nfrom app import models\nBase.metadata.create_all(engine)"
code, out = run([PY, "-c", PAGE_CHECK.format(setup=setup)], db="models.db")
line = result_line(out)
m = re.search(r"QUERIES (\d+)", line)
budget = re.search(r"MAX_QUERIES\s*=\s*(\d+)", (ROOT / "tests/test_query_budget.py").read_text()).group(1)
if m:
    q = int(m.group(1))
    print(f"[4] SQL queries per order-list page ....... {'PASS' if q <= int(budget) else 'FAIL'}  {q} queries (budget in tests/test_query_budget.py: {budget})")
else:
    print(f"[4] SQL queries per order-list page ....... FAIL  {line}")
