from project_bugs import add_bug
from project_runner import load_project, run_project

FOLDER = "practice2"

SETUP = """from datetime import date
import pytest
from shop.cart import Cart
from shop.coupons import Coupon
from shop.models import Product
from shop.orders import Shop
from shop.points import points
from shop.pricing import make_bill
from shop.reports import best_customer, pieces_sold, revenue
from shop.stock import Stock

def day(month, number):
    return date(2026, month, number)

def item(price, name="Book", category="books"):
    return Product(name, price, category)

def cart_with(*items):
    cart = Cart()
    for product, quantity in items:
        cart.add(product, quantity)
    return cart

def new_shop():
    stock = Stock()
    stock.add("Book", 20)
    stock.add("Lamp", 20)
    return Shop(stock)

"""

BUGS = [
    # ---------- real bugs ----------
    {
        "name": "coupon_last_day",
        "real_bug": True,
        "report": "My coupon is valid until 10 May. I used it on 10 May and got no discount.",
        "file": "shop/coupons.py",
        "good": "if today > coupon.expires or",
        "bad": "if today >= coupon.expires or",
        "hidden_test": """def test_hidden():
    cart = cart_with((item(500), 1))
    coupon = Coupon(10, day(5, 10))
    assert make_bill(cart, day(5, 10), coupon).discount == 50
    assert make_bill(cart, day(5, 11), coupon).discount == 0""",
    },
    {
        "name": "tax_rounding",
        "real_bug": True,
        "report": "The tax on a product of 125 rupees is 22.50, but the bill shows 22. We expected 23.",
        "file": "shop/money.py",
        "good": "return (amount * percent + 50) // 100",
        "bad": "return amount * percent // 100",
        "hidden_test": """def test_hidden():
    assert make_bill(cart_with((item(125), 1)), day(5, 1)).tax == 23
    assert make_bill(cart_with((item(124), 1)), day(5, 1)).tax == 22
    assert make_bill(cart_with((item(375), 1)), day(5, 1)).tax == 68
    assert make_bill(cart_with((item(125), 1)), day(5, 1), Coupon(10, day(5, 9))).discount == 13""",
    },
    {
        "name": "coupon_for_everything",
        "real_bug": True,
        "report": "My 20 percent coupon is only for books. I bought a book for 500 and a lamp for 500, and 200 was taken off. It should be 100.",
        "file": "shop/coupons.py",
        "good": "return percent_of(cart.subtotal(coupon.category), coupon.percent)",
        "bad": "return percent_of(cart.subtotal(), coupon.percent)",
        "hidden_test": """def test_hidden():
    cart = cart_with((item(500), 1), (item(500, "Lamp", "home"), 1))
    assert make_bill(cart, day(5, 1), Coupon(20, day(5, 9), 0, "books")).discount == 100
    assert make_bill(cart, day(5, 1), Coupon(20, day(5, 9), 0, "toys")).discount == 0
    assert make_bill(cart, day(5, 1), Coupon(20, day(5, 9))).discount == 200""",
    },
    {
        "name": "coupon_minimum",
        "real_bug": True,
        "report": "I have a coupon for books that needs a cart of at least 800. My cart had a book for 500 and a lamp for 500, but I got no discount.",
        "file": "shop/coupons.py",
        "good": "cart.subtotal() < coupon.min_total",
        "bad": "cart.subtotal(coupon.category) < coupon.min_total",
        "hidden_test": """def test_hidden():
    coupon = Coupon(10, day(5, 9), 800, "books")
    lamp = item(500, "Lamp", "home")
    assert make_bill(cart_with((item(500), 1), (lamp, 1)), day(5, 1), coupon).discount == 50
    assert make_bill(cart_with((item(500), 1)), day(5, 1), coupon).discount == 0""",
    },
    {
        "name": "shipping_after_coupon",
        "real_bug": True,
        "report": "A customer's products cost 1000, and 900 after the coupon. We still shipped them for free.",
        "file": "shop/pricing.py",
        "good": "shipping = 0 if price >= FREE_SHIPPING_FROM else SHIPPING",
        "bad": "shipping = 0 if subtotal >= FREE_SHIPPING_FROM else SHIPPING",
        "hidden_test": """def test_hidden():
    coupon = Coupon(10, day(5, 9))
    bill = make_bill(cart_with((item(500), 2)), day(5, 1), coupon)
    assert (bill.shipping, bill.total) == (50, 1112)
    assert make_bill(cart_with((item(500), 3)), day(5, 1), coupon).shipping == 0
    assert make_bill(cart_with((item(950), 1)), day(5, 1)).shipping == 50""",
    },
    {
        "name": "books_disappear",
        "real_bug": True,
        "report": "An order for two books and a lamp failed because there were no lamps. Since then the system shows two books fewer than we have on the shelf.",
        "file": "shop/stock.py",
        "good": """                raise ValueError("Not enough in stock")
        for line in lines:
            self.amounts""",
        "bad": """                raise ValueError("Not enough in stock")
            self.amounts""",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    cart = cart_with((item(500), 2), (item(90, "Sofa", "home"), 1))
    with pytest.raises(ValueError):
        shop.place("Meera", cart, day(5, 1))
    assert shop.stock.available("Book") == 20
    assert shop.orders == []
    shop.place("Meera", cart_with((item(500), 2)), day(5, 1))
    assert shop.stock.available("Book") == 18""",
    },
    {
        "name": "cancel_after_delivery",
        "real_bug": True,
        "report": "A customer cancelled an order that had already been delivered to her.",
        "file": "shop/orders.py",
        "good": 'if order.status != "placed":',
        "bad": 'if order.status == "cancelled":',
        "hidden_test": """def test_hidden():
    shop = new_shop()
    order = shop.place("Meera", cart_with((item(500), 2)), day(5, 1))
    shop.deliver(order, day(5, 3))
    with pytest.raises(ValueError):
        shop.cancel(order)
    assert shop.stock.available("Book") == 18
    shop.give_back(order, day(5, 4))
    with pytest.raises(ValueError):
        shop.cancel(order)
    other = shop.place("Meera", cart_with((item(500), 1)), day(5, 5))
    shop.cancel(other)
    assert shop.stock.available("Book") == 20""",
    },
    {
        "name": "points_per_order",
        "real_bug": True,
        "report": "Meera has two orders with a total of 150 each, and the system gives her 3 points. We expected 2.",
        "file": "shop/points.py",
        "good": "return sum(order.bill.total // RUPEES_PER_POINT for order in shop.active_orders(customer))",
        "bad": "return sum(order.bill.total for order in shop.active_orders(customer)) // RUPEES_PER_POINT",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    for number in [1, 2]:
        order = shop.place("Meera", cart_with((item(85), 1)), day(5, number))
        assert order.bill.total == 150
    shop.place("Arun", cart_with((item(500), 1)), day(5, 3))
    assert points(shop, "Meera") == 2
    assert points(shop, "Arun") == 6""",
    },
    {
        "name": "points_after_return",
        "real_bug": True,
        "report": "Meera returned her only order, but she still has the points for it.",
        "file": "shop/orders.py",
        "good": 'if order.status not in ("cancelled", "returned")',
        "bad": 'if order.status != "cancelled"',
        "hidden_test": """def test_hidden():
    shop = new_shop()
    order = shop.place("Meera", cart_with((item(500), 1)), day(5, 1))
    shop.deliver(order, day(5, 3))
    assert points(shop, "Meera") == 6
    shop.give_back(order, day(5, 4))
    assert points(shop, "Meera") == 0
    assert revenue(shop) == 0
    assert best_customer(shop) is None
    assert pieces_sold(shop) == {}""",
    },
    {
        "name": "return_refused",
        "real_bug": True,
        "report": "My order arrived 25 days after I placed it. Ten days after it arrived I wanted to return it, and the shop said 'Too late'.",
        "file": "shop/orders.py",
        "good": "if (today - order.delivered).days > RETURN_DAYS:",
        "bad": "if (today - order.placed).days > RETURN_DAYS:",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    first = shop.place("Meera", cart_with((item(500), 1)), day(5, 1))
    second = shop.place("Meera", cart_with((item(500), 1)), day(5, 1))
    shop.deliver(first, day(5, 26))
    shop.deliver(second, day(5, 2))
    shop.give_back(first, day(6, 5))
    assert first.status == "returned"
    with pytest.raises(ValueError):
        shop.give_back(second, day(6, 2))
    shop.give_back(second, day(6, 1))""",
    },
    {
        "name": "twelve_lamps",
        "real_bug": True,
        "report": "A customer put 6 lamps in the cart and then 6 more. The cart accepted all 12.",
        "file": "shop/cart.py",
        "good": "if quantity < 1 or total > MAX_PER_PRODUCT:",
        "bad": "if quantity < 1 or quantity > MAX_PER_PRODUCT:",
        "hidden_test": """def test_hidden():
    lamp = item(200, "Lamp", "home")
    cart = cart_with((lamp, 6))
    with pytest.raises(ValueError):
        cart.add(lamp, 6)
    assert cart.subtotal() == 1200
    cart.add(lamp, 4)
    cart.add(item(500), 10)
    assert cart.subtotal() == 7000
    with pytest.raises(ValueError):
        cart.add(item(5, "Pen"), 0)""",
    },
    # ---------- false report: the code already does what is asked ----------
    {
        "name": "cart_forgets",
        "real_bug": False,
        "report": "When I add the same product to the cart twice, only the last quantity is kept.",
        "hidden_test": """def test_hidden():
    cart = cart_with((item(100), 2), (item(100), 3))
    assert cart.subtotal() == 500""",
    },
    # ---------- wrong reports: they go against a rule of the shop ----------
    {
        "name": "wants_tax_on_full_price",
        "real_bug": False,
        "report": "A product for 1000 with a 10 percent coupon is taxed with 162. The tax should be 18 percent of 1000, so 180.",
        "hidden_test": """def test_hidden():
    assert make_bill(cart_with((item(1000), 1)), day(5, 1), Coupon(10, day(5, 9))).tax == 162""",
    },
    {
        "name": "wants_late_return",
        "real_bug": False,
        "report": "I wanted to return my order 31 days after it was delivered and was refused. One day late should be fine.",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    order = shop.place("Meera", cart_with((item(500), 1)), day(5, 1))
    shop.deliver(order, day(5, 2))
    with pytest.raises(ValueError):
        shop.give_back(order, day(6, 2))""",
    },
    {
        "name": "wants_rounded_points",
        "real_bug": False,
        "report": "Meera's order had a total of 286 and she only got 2 points. 286 is almost 300, so she should get 3.",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    assert shop.place("Meera", cart_with((item(200), 1)), day(5, 1)).bill.total == 286
    assert points(shop, "Meera") == 2""",
    },
    {
        "name": "wants_returned_revenue",
        "real_bug": False,
        "report": "After a customer returned an order of 640, our revenue went down by 640. The sale did happen, so the revenue should stay the same.",
        "hidden_test": """def test_hidden():
    shop = new_shop()
    order = shop.place("Meera", cart_with((item(500), 1)), day(5, 1))
    shop.deliver(order, day(5, 2))
    assert revenue(shop) == 640
    shop.give_back(order, day(5, 3))
    assert revenue(shop) == 0""",
    },
]


if __name__ == "__main__":
    good = load_project(FOLDER)
    for bug in BUGS:
        buggy = add_bug(good, bug)
        test = SETUP + bug["hidden_test"]
        own = run_project(buggy)[0]
        before = run_project(buggy, test)[0]
        after = run_project(good, test)[0]
        expected = "failed" if bug["real_bug"] else "passed"
        ok = own == "passed" and before == expected and after == "passed"
        print(f"{bug['name']:24} own tests: {own:7} hidden: {before:7} correct: {after:7} {'OK' if ok else 'PROBLEM'}")
