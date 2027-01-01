from library.dates import due_date
from library.models import Loan
from library.settings import MAX_BOOKS


class Library:
    def __init__(self, catalog):
        self.catalog = catalog
        self.loans = []

    def open_loans(self, member=None):
        """Loans that are not returned yet. With a member, only that member's loans."""
        return [
            loan for loan in self.loans
            if loan.returned_on is None and (member is None or loan.member == member)
        ]

    def free_copies(self, title):
        """How many copies can be borrowed right now."""
        borrowed = [loan for loan in self.open_loans() if loan.title == title]
        return self.catalog.count(title) - len(borrowed)

    def borrow(self, member, title, today):
        """Lend a book. Raises ValueError if no copy is free, the member has the
        most books allowed, or the member already has this title."""
        current = self.open_loans(member)
        if self.free_copies(title) < 1:
            raise ValueError("No free copy")
        if len(current) >= MAX_BOOKS[member.kind]:
            raise ValueError("Too many books")
        if any(loan.title == title for loan in current):
            raise ValueError("Already borrowed")

        loan = Loan(title, member, due_date(today, member.kind))
        self.loans.append(loan)
        return loan

    def give_back(self, member, title, today):
        """Return a book. Raises ValueError if the member does not have it."""
        for loan in self.open_loans(member):
            if loan.title == title:
                loan.returned_on = today
                return loan
        raise ValueError("Not borrowed")
