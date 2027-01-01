from shop.config import FREE_SHIPPING_FROM, SHIPPING, TAX_PERCENT
from shop.coupons import discount
from shop.models import Bill
from shop.money import percent_of


def make_bill(cart, today, coupon=None):
    """The full bill for a cart.

    Tax is charged on the price after the discount. Shipping is free if the price
    after the discount, without tax, is at least FREE_SHIPPING_FROM.
    """
    subtotal = cart.subtotal()
    off = discount(coupon, cart, today) if coupon else 0
    price = subtotal - off
    tax = percent_of(price, TAX_PERCENT)
    shipping = 0 if price >= FREE_SHIPPING_FROM else SHIPPING
    return Bill(subtotal, off, tax, shipping, price + tax + shipping)
