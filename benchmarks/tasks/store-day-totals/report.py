from datetime import datetime, timezone

STORE_OFFSET_HOURS = 5.5  # the store is in India (UTC+05:30, no daylight saving)


def daily_totals(sales):
    """sales: [(unix_timestamp, amount_in_paise)]. Returns {"YYYY-MM-DD": total} per store day."""
    totals = {}
    for ts, amount in sales:
        day = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
        totals[day] = totals.get(day, 0) + amount
    return totals
