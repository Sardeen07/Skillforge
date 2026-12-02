import sqlite3

MAX_PAGE = 100
SORTS = {"created_at": "created_at", "total": "total"}  # column names cannot be bound parameters


def list_orders(conn, user_id, sort="created_at", page_size=20, after=None):
    """GET /orders for the signed-in user. Returns a list of dicts (id, total, created_at).

    sort is a column name, optionally prefixed with '-' for descending. after is the id of the
    last order on the previous page; ties on the sort column are broken by id so no order is
    skipped or repeated across pages."""
    desc = sort.startswith("-")
    column = SORTS.get(sort.lstrip("-"))
    if column is None:
        raise ValueError(f"unsupported sort: {sort!r}")
    size = max(1, min(int(page_size), MAX_PAGE))
    direction, cmp = ("DESC", "<") if desc else ("ASC", ">")
    params = [user_id]
    where = "user_id = ?"
    if after is not None:
        last = conn.execute(f"SELECT {column}, id FROM orders WHERE id = ? AND user_id = ?",
                            (after, user_id)).fetchone()
        if last is None:
            raise ValueError("unknown cursor")
        where += f" AND ({column}, id) {cmp} (?, ?)"
        params += [last[0], last[1]]
    rows = conn.execute(
        f"SELECT id, total, created_at FROM orders WHERE {where} "
        f"ORDER BY {column} {direction}, id {direction} LIMIT ?", (*params, size)).fetchall()
    return [dict(id=r[0], total=r[1], created_at=r[2]) for r in rows]
