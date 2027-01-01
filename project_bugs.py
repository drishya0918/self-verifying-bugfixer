from project_runner import load_project, run_project

SETUP = """from datetime import date
import pytest
from library.catalog import Catalog
from library.loans import Library
from library.models import Member
from library.reports import most_borrowed, overdue, total_fees

ANU = Member("Anu")
RAVI = Member("Ravi", "teacher")

def day(month, number):
    return date(2026, month, number)

def new_library():
    catalog = Catalog()
    for title in ["Emma", "Dune", "Ulysses", "Dracula", "Ivanhoe"]:
        catalog.add(title, 2)
    return Library(catalog)

"""

BUGS = [
    # ---------- real bugs ----------
    {
        "name": "fee_keeps_growing",
        "real_bug": True,
        "report": "Anu returned Dune 3 days late and owed 15. A week later her total shows 50, although she has no books.",
        "file": "library/fees.py",
        "good": "last_day = loan.returned_on or today",
        "bad": "last_day = today",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    assert total_fees(lib, ANU, day(3, 18)) == 15
    lib.give_back(ANU, "Dune", day(3, 18))
    assert total_fees(lib, ANU, day(3, 25)) == 15""",
    },
    {
        "name": "early_return_costs",
        "real_bug": True,
        "report": "Anu brought Dune back 10 days before it was due, and the system says she owes 50.",
        "file": "library/dates.py",
        "good": "return max(0, (day - due).days)",
        "bad": "return abs((day - due).days)",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    assert overdue(lib, day(3, 5)) == []
    lib.give_back(ANU, "Dune", day(3, 5))
    assert total_fees(lib, ANU, day(3, 5)) == 0
    lib.borrow(ANU, "Emma", day(3, 1))
    assert total_fees(lib, ANU, day(3, 17)) == 10""",
    },
    {
        "name": "wrong_person_returned",
        "real_bug": True,
        "report": "Anu and Ravi both had Dune. Ravi returned his copy, but the system still says Ravi has it and Anu does not.",
        "file": "library/loans.py",
        "good": "for loan in self.open_loans(member):\n            if loan.title == title:",
        "bad": "for loan in self.open_loans():\n            if loan.title == title:",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    lib.borrow(RAVI, "Dune", day(3, 1))
    lib.give_back(RAVI, "Dune", day(3, 2))
    assert lib.open_loans(RAVI) == []
    assert len(lib.open_loans(ANU)) == 1
    with pytest.raises(ValueError):
        lib.give_back(RAVI, "Dune", day(3, 3))""",
    },
    {
        "name": "cannot_borrow_again",
        "real_bug": True,
        "report": "Anu returned Emma last month. Now she wants to read it again, but she gets 'Already borrowed'.",
        "file": "library/loans.py",
        "good": "if any(loan.title == title for loan in current):",
        "bad": "if any(loan.title == title and loan.member == member for loan in self.loans):",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Emma", day(3, 1))
    with pytest.raises(ValueError):
        lib.borrow(ANU, "Emma", day(3, 2))
    lib.give_back(ANU, "Emma", day(3, 3))
    lib.borrow(ANU, "Emma", day(4, 3))
    assert len(lib.open_loans(ANU)) == 1""",
    },
    {
        "name": "teacher_limit",
        "real_bug": True,
        "report": "Ravi is a teacher, but he gets 'Too many books' when he tries to borrow a fourth book.",
        "file": "library/loans.py",
        "good": "MAX_BOOKS[member.kind]",
        "bad": 'MAX_BOOKS["student"]',
        "hidden_test": """def test_hidden():
    lib = new_library()
    for title in ["Emma", "Dune", "Ulysses"]:
        lib.borrow(ANU, title, day(3, 1))
        lib.borrow(RAVI, title, day(3, 1))
    lib.borrow(RAVI, "Dracula", day(3, 1))
    with pytest.raises(ValueError):
        lib.borrow(ANU, "Ivanhoe", day(3, 1))
    for number in range(6):
        lib.catalog.add(str(number))
        lib.borrow(RAVI, str(number), day(3, 1))
    with pytest.raises(ValueError):
        lib.borrow(RAVI, "Ivanhoe", day(3, 1))""",
    },
    {
        "name": "fee_too_high",
        "real_bug": True,
        "report": "Anu forgot one book for a long time and was charged 230 for it.",
        "file": "library/fees.py",
        "good": "return min(days_late(loan.due, last_day) * FEE_PER_DAY, MAX_FEE)",
        "bad": "return days_late(loan.due, last_day) * FEE_PER_DAY",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    lib.borrow(ANU, "Emma", day(3, 1))
    assert total_fees(lib, ANU, day(3, 16)) == 10
    assert total_fees(lib, ANU, day(4, 30)) == 200""",
    },
    {
        "name": "tie_order",
        "real_bug": True,
        "report": "Emma and Dune were both borrowed once. The most borrowed book shows Emma, but we expected Dune.",
        "file": "library/reports.py",
        "good": "return min(counts, key=lambda title: (-counts[title], title))",
        "bad": "return max(counts, key=lambda title: counts[title])",
        "hidden_test": """def test_hidden():
    lib = new_library()
    assert most_borrowed(lib) is None
    lib.borrow(ANU, "Emma", day(3, 1))
    lib.borrow(ANU, "Dune", day(3, 1))
    assert most_borrowed(lib) == "Dune"
    lib.borrow(RAVI, "Emma", day(3, 1))
    assert most_borrowed(lib) == "Emma" """,
    },
    {
        "name": "late_list_order",
        "real_bug": True,
        "report": "The book that is late by the most days is at the bottom of the late list. It should be at the top.",
        "file": "library/reports.py",
        "good": "return sorted(late, key=lambda loan: loan.due)",
        "bad": "return sorted(late, key=lambda loan: loan.due, reverse=True)",
        "hidden_test": """def test_hidden():
    lib = new_library()
    second = lib.borrow(ANU, "Dune", day(3, 5))
    first = lib.borrow(ANU, "Emma", day(3, 1))
    lib.borrow(RAVI, "Emma", day(3, 20))
    assert overdue(lib, day(3, 30)) == [first, second]""",
    },
    # ---------- false report: the code already does what is asked ----------
    {
        "name": "copy_not_free",
        "real_bug": False,
        "report": "When somebody returns a book, its number of free copies does not go up.",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Emma", day(3, 1))
    assert lib.free_copies("Emma") == 1
    lib.give_back(ANU, "Emma", day(3, 2))
    assert lib.free_copies("Emma") == 2""",
    },
    # ---------- wrong reports: they go against a rule of the library ----------
    {
        "name": "wants_bigger_fee",
        "real_bug": False,
        "report": "Anu returned a book 40 days late and only paid 100. 40 days at 5 a day should be 200.",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    assert total_fees(lib, ANU, day(4, 24)) == 100""",
    },
    {
        "name": "wants_open_fees_only",
        "real_bug": False,
        "report": "Anu's total still includes the late fee of a book she has already returned. It should only count books she still has.",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    lib.give_back(ANU, "Dune", day(3, 18))
    assert total_fees(lib, ANU, day(3, 25)) == 15""",
    },
    {
        "name": "wants_fee_on_due_day",
        "real_bug": False,
        "report": "Anu's book was due on 15 March. She returned it on 15 March and paid nothing, but she should pay 5 for that day.",
        "hidden_test": """def test_hidden():
    lib = new_library()
    lib.borrow(ANU, "Dune", day(3, 1))
    assert total_fees(lib, ANU, day(3, 15)) == 0
    assert total_fees(lib, ANU, day(3, 16)) == 5""",
    },
]


def add_bug(files, bug):
    """A copy of the project with this bug in it. Wrong reports change nothing."""
    files = dict(files)
    if bug["real_bug"]:
        text = files[bug["file"]]
        assert text.count(bug["good"]) == 1, bug["name"]
        files[bug["file"]] = text.replace(bug["good"], bug["bad"])
    return files


if __name__ == "__main__":
    good = load_project()
    for bug in BUGS:
        buggy = add_bug(good, bug)
        test = SETUP + bug["hidden_test"]
        own = run_project(buggy)[0]
        before = run_project(buggy, test)[0]
        after = run_project(good, test)[0]
        expected = "failed" if bug["real_bug"] else "passed"
        ok = own == "passed" and before == expected and after == "passed"
        print(f"{bug['name']:22} own tests: {own:7} hidden: {before:7} correct: {after:7} {'OK' if ok else 'PROBLEM'}")
