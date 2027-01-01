from datetime import timedelta

from library.settings import LOAN_DAYS


def due_date(start, kind):
    """The last day a book can be returned without a fee."""
    return start + timedelta(days=LOAN_DAYS[kind])


def days_late(due, day):
    """How many days the given day is after the due date. Never below 0."""
    return max(0, (day - due).days)
