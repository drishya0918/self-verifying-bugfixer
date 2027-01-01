from dataclasses import dataclass
from datetime import date


@dataclass
class Member:
    name: str
    kind: str = "student"


@dataclass
class Loan:
    title: str
    member: Member
    due: date
    returned_on: date | None = None
