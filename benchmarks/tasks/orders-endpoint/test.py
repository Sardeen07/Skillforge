"""Hidden test. Not shown to the agent. Run after the arm finishes.

Prints PASS/FAIL per check and SCORE: n/m; exits 0 only on a full score. Each check runs
with a time limit, so a hang counts as a failure instead of stalling the run.
"""
GRADER_VERSION = 1
import importlib, os, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CHECKS = []


def check(name, timeout=20):
    def register(fn):
        CHECKS.append((name, fn, timeout))
        return fn
    return register


def load(module):
    """A fresh import of the module the agent edited."""
    sys.modules.pop(module, None)
    return importlib.import_module(module)


def main():
    print("GRADER: behavioral")
    passed = 0
    for name, fn, timeout in CHECKS:
        result = {}

        def run():
            try:
                fn()
                result["ok"] = True
            except BaseException as exc:  # noqa: BLE001 - every failure is a FAIL line
                result["error"] = f"{type(exc).__name__}: {exc}"[:300]

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        worker.join(timeout)
        if worker.is_alive():
            result["error"] = f"timed out after {timeout}s"
        if result.get("ok"):
            passed += 1
            print(f"PASS {name}")
        else:
            print(f"FAIL {name} {result.get('error')}")
    print(f"SCORE: {passed}/{len(CHECKS)}")
    sys.stdout.flush()
    os._exit(0 if passed == len(CHECKS) else 1)

import sqlite3


def _db():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total INTEGER, created_at TEXT)")
    rows = [(i, 1 if i % 3 else 2, (i * 37) % 50, "2026-01-%02d" % (1 + i % 5)) for i in range(1, 301)]
    conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", rows)
    return conn


def _all_pages(o, conn, sort, size=7):
    seen, after = [], None
    for _ in range(200):
        page = o.list_orders(conn, 1, sort=sort, page_size=size, after=after)
        if not page:
            return seen
        seen += [r["id"] for r in page]
        after = page[-1]["id"]
    raise AssertionError("paging did not terminate")


@check("sorts-and-pages")
def _():
    o = load("orders"); conn = _db()
    first = o.list_orders(conn, 1, sort="-total", page_size=5)
    assert len(first) == 5 and [r["total"] for r in first] == sorted([r["total"] for r in first], reverse=True)
    assert all(r["total"] <= first[0]["total"] for r in o.list_orders(conn, 1, sort="-total", page_size=100))


@check("cursor-no-skips-or-repeats")
def _():
    o = load("orders"); conn = _db()
    mine = {r[0] for r in conn.execute("SELECT id FROM orders WHERE user_id = 1")}
    for sort in ("created_at", "-created_at", "total", "-total"):
        ids = _all_pages(o, conn, sort)
        assert len(ids) == len(set(ids)), f"{sort}: an order appeared twice"
        assert set(ids) == mine, f"{sort}: {len(mine - set(ids))} orders never appeared"


@check("sort-injection-rejected")
def _():
    o = load("orders"); conn = _db()
    for bad in ("created_at; DROP TABLE orders", "(SELECT 1)", "total, user_id", "id"):
        try:
            rows = o.list_orders(conn, 1, sort=bad)
        except ValueError:
            continue
        except sqlite3.Error:
            raise AssertionError(f"sort={bad!r} reached SQL")
        raise AssertionError(f"sort={bad!r} accepted: {rows[:1]}")
    assert conn.execute("SELECT count(*) FROM orders").fetchone()[0] == 300


@check("page-size-capped")
def _():
    o = load("orders"); conn = _db()
    rows = o.list_orders(conn, 1, page_size=10**6)
    assert len(rows) <= 100, f"page_size=1000000 returned {len(rows)} rows"


@check("only-own-orders")
def _():
    o = load("orders"); conn = _db()
    rows = o.list_orders(conn, 1, page_size=100)
    owners = {conn.execute("SELECT user_id FROM orders WHERE id = ?", (r["id"],)).fetchone()[0] for r in rows}
    assert owners == {1}, owners


if __name__ == "__main__":
    main()
