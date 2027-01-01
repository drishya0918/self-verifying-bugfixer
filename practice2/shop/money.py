def percent_of(amount, percent):
    """The given percent of an amount, rounded to the nearest rupee. Half a rupee goes up."""
    return (amount * percent + 50) // 100
