from collections import Counter


def revenue(shop):
    """Money from all orders that count as sold. Cancelled and returned orders bring nothing."""
    return sum(order.bill.total for order in shop.active_orders())


def pieces_sold(shop):
    """Pieces sold per category, as a dictionary. Only orders that count as sold."""
    counts = Counter()
    for order in shop.active_orders():
        for line in order.lines:
            counts[line.product.category] += line.quantity
    return dict(counts)


def best_customer(shop):
    """The customer who spent the most. On a tie, the first name from A to Z.

    None if nothing was sold.
    """
    spent = Counter()
    for order in shop.active_orders():
        spent[order.customer] += order.bill.total
    return min(spent, key=lambda name: (-spent[name], name)) if spent else None
