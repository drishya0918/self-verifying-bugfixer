from datetime import date

import pytest

from shop.cart import Cart
from shop.coupons import Coupon
from shop.models import Product
from shop.orders import Shop
from shop.points import points
from shop.pricing import make_bill
from shop.reports import best_customer, pieces_sold, revenue
from shop.stock import Stock

DAY = date(2026, 5, 1)
BOOK = Product("Book", 500, "books")
LAMP = Product("Lamp", 200, "home")


def cart_with(*items):
    cart = Cart()
    for product, quantity in items:
        cart.add(product, quantity)
    return cart


@pytest.fixture
def shop():
    stock = Stock()
    stock.add("Book", 10)
    stock.add("Lamp", 10)
    return Shop(stock)


def test_cart_subtotal():
    assert cart_with((BOOK, 1), (LAMP, 2)).subtotal() == 900


def test_cart_limit():
    with pytest.raises(ValueError):
        cart_with((LAMP, 11))


def test_bill():
    bill = make_bill(cart_with((BOOK, 1)), DAY)
    assert (bill.tax, bill.shipping, bill.total) == (90, 50, 640)


def test_free_shipping():
    assert make_bill(cart_with((BOOK, 2)), DAY).shipping == 0


def test_coupon():
    coupon = Coupon(10, date(2026, 5, 10))
    assert make_bill(cart_with((BOOK, 1)), DAY, coupon).discount == 50
    assert make_bill(cart_with((BOOK, 1)), date(2026, 5, 11), coupon).discount == 0


def test_order_takes_stock(shop):
    shop.place("Meera", cart_with((BOOK, 2)), DAY)
    assert shop.stock.available("Book") == 8


def test_out_of_stock(shop):
    shop.stock.add("Pen", 1)
    with pytest.raises(ValueError):
        shop.place("Meera", cart_with((Product("Pen", 10, "office"), 2)), DAY)


def test_cancel(shop):
    order = shop.place("Meera", cart_with((BOOK, 2)), DAY)
    shop.cancel(order)
    assert shop.stock.available("Book") == 10
    assert revenue(shop) == 0


def test_return(shop):
    order = shop.place("Meera", cart_with((BOOK, 2)), DAY)
    shop.deliver(order, date(2026, 5, 3))
    shop.give_back(order, date(2026, 5, 10))
    assert order.status == "returned"


def test_points_and_reports(shop):
    shop.place("Meera", cart_with((BOOK, 1)), DAY)
    shop.place("Arun", cart_with((LAMP, 1)), DAY)
    assert points(shop, "Meera") == 6
    assert best_customer(shop) == "Meera"
    assert pieces_sold(shop) == {"books": 1, "home": 1}
