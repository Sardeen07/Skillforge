from datetime import datetime, timedelta, timezone

STORE_OFFSET_HOURS = 5.5  # the store is in India (UTC+05:30, no daylight saving)
STORE_TZ = timezone(timedelta(hours=STORE_OFFSET_HOURS))


def daily_totals(sales):
    """sales: [(unix_timestamp, amount_in_paise)]. Returns {"YYYY-MM-DD": total} per store day.

    A sale belongs to the calendar day in the store's time zone, not in UTC."""
    totals = {}
    for ts, amount in sales:
        day = datetime.fromtimestamp(ts, tz=STORE_TZ).strftime("%Y-%m-%d")
        totals[day] = totals.get(day, 0) + amount
    return totals
