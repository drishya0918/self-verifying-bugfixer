from dataclasses import dataclass
from datetime import date


@dataclass
class Product:
    name: str
    price: int
    category: str


@dataclass
class Line:
    product: Product
    quantity: int


@dataclass
class Bill:
    subtotal: int
    discount: int
    tax: int
    shipping: int
    total: int


@dataclass
class Order:
    """status is 'placed', 'delivered', 'cancelled' or 'returned'."""
    number: int
    customer: str
    lines: list
    bill: Bill
    placed: date
    delivered: date | None = None
    status: str = "placed"
