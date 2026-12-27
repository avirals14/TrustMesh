"""Validate the small, synthetic-only demo inputs before they reach the agents."""

from decimal import Decimal
import re


def label(value, size=32):
    if not isinstance(value, str):
        raise ValueError("Expected text.")
    value = " ".join(value.split())
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .'-]*", value) or len(value) > size:
        raise ValueError(
            f"Use 1 to {size} letters, digits, spaces, periods, hyphens or apostrophes."
        )
    return value


def batch(rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 24:
        raise ValueError("Enter 1 to 24 synthetic receipts.")
    bills = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError("Each receipt needs four fields.")
        code, merchant, description, price = row
        if (
            not isinstance(price, str)
            or not re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,2})?", price)
            or Decimal(price) <= 0
        ):
            raise ValueError(
                "Enter a positive amount with up to six digits and two decimal places."
            )
        bills.append(
            (
                label(code, 16).upper(),
                label(merchant),
                label(description, 60),
                f"{Decimal(price):.2f}",
            )
        )
    return bills


def fingerprint(bills):
    # Renumbering receipts or changing their order must not create new credit.
    return tuple(
        sorted(
            (merchant.casefold(), description.casefold(), Decimal(value))
            for _, merchant, description, value in bills
        )
    )
