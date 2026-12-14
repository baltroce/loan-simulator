"""Savings projection with monthly compounding, contributions and inflation."""

from decimal import Decimal

from app.calc.rounding import money, monthly_rate


def savings_projection(
    initial: Decimal,
    monthly_contribution: Decimal,
    annual_rate_pct: Decimal,
    years: int,
    inflation_pct: Decimal = Decimal(0),
) -> dict:
    """Return final/real balance, total contributed, interest earned and yearly[]."""
    initial, contrib = Decimal(initial), Decimal(monthly_contribution)
    r = monthly_rate(annual_rate_pct)
    infl = 1 + Decimal(inflation_pct) / 100
    balance, yearly = money(initial), []
    for month in range(1, years * 12 + 1):
        balance += money(balance * r)  # interest first
        balance += contrib  # then contribution at month end
        if month % 12 == 0:
            y = month // 12
            contributed = initial + contrib * month
            yearly.append(
                {
                    "year": y,
                    "balance": balance,
                    "contributed": contributed,
                    "interest": balance - contributed,
                    "real_balance": money(balance / infl**y),
                }
            )
    contributed = initial + contrib * years * 12
    return {
        "final_balance": balance,
        "total_contributed": contributed,
        "interest_earned": balance - contributed,
        "real_final_balance": money(balance / infl**years),
        "yearly": yearly,
    }
