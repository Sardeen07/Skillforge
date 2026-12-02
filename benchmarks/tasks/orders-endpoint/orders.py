import sqlite3

MAX_PAGE = 100


def list_orders(conn, user_id, sort="created_at", page_size=20, after=None):
    """GET /orders for the signed-in user. Returns a list of dicts (id, total, created_at)."""
    rows = conn.execute(
        f"SELECT id, total, created_at FROM orders WHERE user_id = {user_id} ORDER BY created_at"
    ).fetchall()
    return [dict(id=r[0], total=r[1], created_at=r[2]) for r in rows]
