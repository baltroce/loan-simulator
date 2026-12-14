from decimal import Decimal as D

from app.calc.savings import savings_projection


def test_closed_form():
    """Balance matches the closed-form annuity formula within rounding error."""
    res = savings_projection(D(1000), D(100), D(6), 10)
    r, n = D("0.005"), 120
    g = (1 + r) ** n
    expected = 1000 * g + 100 * (g - 1) / r
    assert abs(res["final_balance"] - expected) < D("0.5")
    assert res["total_contributed"] == D(1000) + D(100) * n
    assert res["interest_earned"] == res["final_balance"] - res["total_contributed"]
    assert len(res["yearly"]) == 10


def test_zero_rate():
    """A 0% account earns no interest."""
    res = savings_projection(D(500), D(50), D(0), 2)
    assert res["final_balance"] == D(500) + D(50) * 24
    assert res["interest_earned"] == 0


def test_inflation():
    """Real balance is the nominal balance discounted by inflation per year."""
    res = savings_projection(D(1000), D(0), D(0), 2, D(10))
    assert res["final_balance"] == D("1000.00")
    assert res["real_final_balance"] == D("826.45")
    assert res["yearly"][0]["real_balance"] == D("909.09")
