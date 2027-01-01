from dataclasses import dataclass
from datetime import date

from shop.money import percent_of


@dataclass
class Coupon:
    """min_total is the smallest cart it works for. With a category, only the
    products of that category get cheaper."""
    percent: int
    expires: date
    min_total: int = 0
    category: str | None = None


def discount(coupon, cart, today):
    """Rupees taken off the cart. 0 if the coupon cannot be used.

    A coupon still works on the day it expires. min_total looks at the whole cart,
    also for a coupon with a category.
    """
    if today > coupon.expires or cart.subtotal() < coupon.min_total:
        return 0
    return percent_of(cart.subtotal(coupon.category), coupon.percent)
