from shop.config import MAX_PER_PRODUCT
from shop.models import Line


class Cart:
    def __init__(self):
        self.lines = {}

    def add(self, product, quantity=1):
        """Add a product. Adding it again increases its quantity.

        Raises ValueError if the quantity is below 1, or if the cart would then
        hold more than MAX_PER_PRODUCT pieces of this product.
        """
        line = self.lines.get(product.name)
        total = quantity + (line.quantity if line else 0)
        if quantity < 1 or total > MAX_PER_PRODUCT:
            raise ValueError("Quantity not allowed")
        self.lines[product.name] = Line(product, total)

    def remove(self, name):
        """Take a product out of the cart. Nothing happens if it is not there."""
        self.lines.pop(name, None)

    def subtotal(self, category=None):
        """Price of the whole cart. With a category, only the products of that category."""
        return sum(
            line.product.price * line.quantity for line in self.lines.values()
            if category is None or line.product.category == category
        )
