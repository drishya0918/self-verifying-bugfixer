from shop.config import RUPEES_PER_POINT


def points(shop, customer):
    """Points a customer has earned. Only orders that count as sold give points.

    Every order is counted on its own: 1 point for each full RUPEES_PER_POINT
    of its total. What is left over in one order does not count for the next.
    """
    return sum(order.bill.total // RUPEES_PER_POINT for order in shop.active_orders(customer))
