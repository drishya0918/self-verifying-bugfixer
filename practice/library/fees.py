from library.dates import days_late
from library.settings import FEE_PER_DAY, MAX_FEE


def late_fee(loan, today):
    """Fee for one loan. It stops growing on the day the book is returned.

    One loan never costs more than MAX_FEE.
    """
    last_day = loan.returned_on or today
    return min(days_late(loan.due, last_day) * FEE_PER_DAY, MAX_FEE)
