class Stock:
    def __init__(self):
        self.amounts = {}

    def add(self, name, quantity):
        """Put new products on the shelf."""
        self.amounts[name] = self.available(name) + quantity

    def available(self, name):
        """How many pieces are on the shelf. 0 if the product is unknown."""
        return self.amounts.get(name, 0)

    def take(self, lines):
        """Take the products of an order from the shelf.

        If even one product is short, raise ValueError and take nothing at all.
        """
        for line in lines:
            if self.available(line.product.name) < line.quantity:
                raise ValueError("Not enough in stock")
        for line in lines:
            self.amounts[line.product.name] -= line.quantity

    def put_back(self, lines):
        """Put the products of an order back on the shelf."""
        for line in lines:
            self.add(line.product.name, line.quantity)
