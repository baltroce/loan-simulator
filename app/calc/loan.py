"""Loan amortization with monthly compounding and optional extra payments."""

from decimal import Decimal

from app.calc.rounding import ZERO, money, monthly_rate


def _payment(principal: Decimal, r: Decimal, n: int) -> Decimal:
    """Level monthly payment; principal/n when the rate is 0."""
    if principal == 0:
        return ZERO
    if r == 0:
        return money(principal / n)
    return money(principal * r / (1 - (1 + r) ** -n))


def _run(principal: Decimal, r: Decimal, payment: Decimal, extra: Decimal, n: int, yearly: list | None):
    """Simulate the monthly loop; return (months, total_interest), filling yearly if given."""
    balance, months, total_interest = principal, 0, ZERO
    year_interest = year_principal = ZERO
    while balance > 0:
        months += 1
        interest = money(balance * r)
        due = balance + interest
        # last payment adjusted: clears the rounding residue at the final scheduled month
        paid = due if months >= n else min(payment + extra, due)
        principal_part = paid - interest
        balance -= principal_part
        total_interest += interest
        year_interest += interest
        year_principal += principal_part
        if yearly is not None and (months % 12 == 0 or balance == 0):
            yearly.append(
                {
                    "year": (months - 1) // 12 + 1,
                    "interest": year_interest,
                    "principal": year_principal,
                    "balance": balance,
                }
            )
            year_interest = year_principal = ZERO
    return months, total_interest


def loan_schedule(
    principal: Decimal,
    annual_rate_pct: Decimal,
    years: int,
    extra_monthly: Decimal = ZERO,
) -> dict:
    """Return payment, totals, payoff_months, interest_saved and yearly[] for a loan."""
    principal, extra = Decimal(principal), Decimal(extra_monthly)
    r = monthly_rate(annual_rate_pct)
    n = years * 12
    payment = _payment(principal, r, n)
    yearly: list = []
    months, total_interest = _run(principal, r, payment, extra, n, yearly)
    _, base_interest = _run(principal, r, payment, ZERO, n, None) if extra else (0, total_interest)
    return {
        "payment": payment,
        "total_interest": total_interest,
        "total_paid": principal + total_interest,
        "payoff_months": months,
        "interest_saved": base_interest - total_interest,
        "yearly": yearly,
    }
