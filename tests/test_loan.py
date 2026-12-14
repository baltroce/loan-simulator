from decimal import Decimal as D

from app.calc.loan import loan_schedule


def test_spec_payment():
    """200000 at 4% for 30 years pays 954.83 over 360 months and ends at 0.00."""
    res = loan_schedule(D(200000), D(4), 30)
    assert res["payment"] == D("954.83")
    assert res["payoff_months"] == 360
    assert res["interest_saved"] == 0
    assert res["yearly"][-1]["balance"] == D("0.00")
    assert len(res["yearly"]) == 30


def test_extra_lowers_months_and_interest():
    """Extra payments cut payoff months and interest; interest_saved is the difference."""
    base = loan_schedule(D(200000), D(4), 30)
    res = loan_schedule(D(200000), D(4), 30, D(200))
    assert res["payoff_months"] < base["payoff_months"]
    assert res["total_interest"] < base["total_interest"]
    assert res["interest_saved"] == base["total_interest"] - res["total_interest"]
    assert res["yearly"][-1]["balance"] == D("0.00")


def test_zero_rate():
    """A 0% loan has equal payments and no interest."""
    res = loan_schedule(D(12000), D(0), 1)
    assert res["payment"] == D("1000.00")
    assert res["total_interest"] == D("0.00")
    assert res["payoff_months"] == 12


def test_totals_consistent():
    """Yearly principal and interest add up to the loan totals."""
    res = loan_schedule(D(15000), D("7.3"), 5, D(50))
    assert res["total_paid"] == D(15000) + res["total_interest"]
    assert sum(y["principal"] for y in res["yearly"]) == D(15000)
    assert sum(y["interest"] for y in res["yearly"]) == res["total_interest"]
