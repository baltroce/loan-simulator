from decimal import Decimal as D

from app.calc.rounding import money, monthly_rate


def test_half_up():
    """Values on a .5 boundary round up; below it round down."""
    assert money(D("0.005")) == D("0.01")
    assert money(D("2.675")) == D("2.68")
    assert money(D("1.004")) == D("1.00")


def test_monthly_rate():
    """12% a year is 1% a month."""
    assert monthly_rate(D("12")) == D("0.01")
