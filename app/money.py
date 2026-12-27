"""Money rules. All amounts are whole cents, so nothing is lost to rounding."""

from decimal import Decimal, InvalidOperation

MAX_AMOUNT = Decimal("1000000000")


def parse_amount(text):
    """Turn a string such as '12.50' or '12,50' into cents."""
    try:
        value = Decimal(text.strip().replace(",", "."))
    except (InvalidOperation, AttributeError):
        raise ValueError("Enter an amount such as 12.50.") from None
    if not value.is_finite() or value <= 0 or value > MAX_AMOUNT:
        raise ValueError("The amount must be above 0 and at most 1 billion.")
    if value != value.quantize(Decimal("0.01")):
        raise ValueError("Use at most two decimals.")
    return int(value * 100)


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def split(cents, people):
    """Split an amount evenly; leftover cents go to the first people."""
    share, leftover = divmod(cents, len(people))
    return {p: share + (1 if i < leftover else 0) for i, p in enumerate(people)}


def settle(balances):
    """Return (debtor, creditor, cents) payments that clear all balances.

    The largest debtor repeatedly pays the largest creditor.
    """
    remaining = {k: v for k, v in balances.items() if v}
    payments = []
    while remaining:
        creditor = max(remaining, key=lambda k: (remaining[k], k))
        debtor = min(remaining, key=lambda k: (remaining[k], k))
        amount = min(remaining[creditor], -remaining[debtor])
        payments.append((debtor, creditor, amount))
        remaining[creditor] -= amount
        remaining[debtor] += amount
        for key in (creditor, debtor):
            if remaining.get(key) == 0:
                del remaining[key]
    return payments
