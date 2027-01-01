from collections import Counter

from library.dates import days_late
from library.fees import late_fee


def overdue(library, today):
    """Loans that are late and not returned yet, the latest one first."""
    late = [loan for loan in library.open_loans() if days_late(loan.due, today) > 0]
    return sorted(late, key=lambda loan: loan.due)


def total_fees(library, member, today):
    """All fees of a member, for returned books as well."""
    return sum(late_fee(loan, today) for loan in library.loans if loan.member == member)


def most_borrowed(library):
    """The title borrowed most often. On a tie, the first one from A to Z.

    None if nothing was ever borrowed.
    """
    counts = Counter(loan.title for loan in library.loans)
    if not counts:
        return None
    return min(counts, key=lambda title: (-counts[title], title))
