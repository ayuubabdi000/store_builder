"""Months as people count them."""

import calendar
from datetime import datetime


def add_months(start: datetime, months: int) -> datetime:
    """The same day of a later month, or its last day."""
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return start.replace(year=year, month=month + 1, day=min(start.day, last))
