from datetime import date

import pytest

from library.catalog import Catalog
from library.loans import Library
from library.models import Member
from library.reports import most_borrowed, overdue, total_fees

DAY = date(2026, 3, 1)
ANU = Member("Anu")
RAVI = Member("Ravi", "teacher")


@pytest.fixture
def library():
    catalog = Catalog()
    catalog.add("Dune", 2)
    catalog.add("Emma", 1)
    catalog.add("Ulysses", 1)
    catalog.add("Dracula", 1)
    return Library(catalog)


def test_search(library):
    assert library.catalog.search("du") == ["Dune"]


def test_add_same_title_twice(library):
    library.catalog.add("Emma")
    assert library.catalog.count("Emma") == 2


def test_due_dates(library):
    assert library.borrow(ANU, "Dune", DAY).due == date(2026, 3, 15)
    assert library.borrow(RAVI, "Dune", DAY).due == date(2026, 3, 31)


def test_no_free_copy(library):
    library.borrow(ANU, "Emma", DAY)
    with pytest.raises(ValueError):
        library.borrow(RAVI, "Emma", DAY)


def test_returned_book_is_free_again(library):
    library.borrow(ANU, "Emma", DAY)
    library.give_back(ANU, "Emma", DAY)
    assert library.free_copies("Emma") == 1


def test_student_limit(library):
    for title in ["Dune", "Emma", "Ulysses"]:
        library.borrow(ANU, title, DAY)
    with pytest.raises(ValueError):
        library.borrow(ANU, "Dracula", DAY)


def test_late_fee(library):
    library.borrow(ANU, "Dune", DAY)
    assert total_fees(library, ANU, date(2026, 3, 15)) == 0
    assert total_fees(library, ANU, date(2026, 3, 18)) == 15


def test_overdue(library):
    loan = library.borrow(ANU, "Dune", DAY)
    assert overdue(library, date(2026, 3, 15)) == []
    assert overdue(library, date(2026, 3, 16)) == [loan]


def test_most_borrowed(library):
    library.borrow(ANU, "Emma", DAY)
    library.borrow(ANU, "Dune", DAY)
    library.borrow(RAVI, "Dune", DAY)
    assert most_borrowed(library) == "Dune"
