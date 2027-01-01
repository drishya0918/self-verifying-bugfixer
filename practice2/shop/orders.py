from shop.config import RETURN_DAYS
from shop.models import Order
from shop.pricing import make_bill


class Shop:
    def __init__(self, stock):
        self.stock = stock
        self.orders = []

    def place(self, customer, cart, today, coupon=None):
        """Take the products from the stock and save the order.

        Raises ValueError if the cart is empty or something is out of stock.
        """
        lines = list(cart.lines.values())
        if not lines:
            raise ValueError("Empty cart")
        self.stock.take(lines)
        order = Order(len(self.orders) + 1, customer, lines, make_bill(cart, today, coupon), today)
        self.orders.append(order)
        return order

    def deliver(self, order, today):
        """Mark an order as delivered."""
        order.delivered = today
        order.status = "delivered"

    def cancel(self, order):
        """Cancel an order and put its products back. Only possible before delivery."""
        if order.status != "placed":
            raise ValueError("Cannot be cancelled")
        order.status = "cancelled"
        self.stock.put_back(order.lines)

    def give_back(self, order, today):
        """Return a delivered order and put its products back.

        Possible up to RETURN_DAYS days after the delivery.
        """
        if order.status != "delivered":
            raise ValueError("Not delivered")
        if (today - order.delivered).days > RETURN_DAYS:
            raise ValueError("Too late")
        order.status = "returned"
        self.stock.put_back(order.lines)

    def active_orders(self, customer=None):
        """Orders that count as sold: not cancelled and not returned."""
        return [
            order for order in self.orders
            if order.status not in ("cancelled", "returned")
            and (customer is None or order.customer == customer)
        ]
