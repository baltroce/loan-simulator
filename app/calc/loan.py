"""Loan amortization with monthly compounding and optional extra payments."""

from decimal import Decimal

from app.calc.rounding import ZERO, money, monthly_rate


def _payment(principal: Decimal, monthly_rate_fraction: Decimal, total_months: int) -> Decimal:
    """Level monthly payment; principal/total_months when the rate is 0."""
    if principal.is_zero():
        return ZERO
    if monthly_rate_fraction.is_zero():
        return money(principal / total_months)
    growth = (1 + monthly_rate_fraction) ** -total_months
    return money(principal * monthly_rate_fraction / (1 - growth))


def _run(
    principal: Decimal,
    monthly_rate_fraction: Decimal,
    payment: Decimal,
    extra_monthly: Decimal,
    total_months: int,
    yearly: list | None,
):
    """Simulate the monthly loop; return (months, total_interest), filling yearly if given."""
    balance, months, total_interest = principal, 0, ZERO
    year_interest = year_principal = ZERO
    while balance > 0:
        months += 1
        interest = money(balance * monthly_rate_fraction)
        amount_due = balance + interest
        # last payment adjusted: clears the rounding residue at the final scheduled month
        paid = amount_due if months >= total_months else min(payment + extra_monthly, amount_due)
        principal_paid = paid - interest
        balance -= principal_paid
        total_interest += interest
        year_interest += interest
        year_principal += principal_paid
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
    return months, total_interest, yearly


def loan_schedule(
    principal: Decimal,
    annual_rate_pct: Decimal,
    years: int,
    extra_monthly: Decimal = ZERO,
) -> dict:
    """Return payment, totals, payoff_months, interest_saved and yearly[] for a loan."""
    principal, extra_monthly = Decimal(principal), Decimal(extra_monthly)
    rate = monthly_rate(annual_rate_pct)
    total_months = years * 12
    payment = _payment(principal, rate, total_months)
    yearly: list = []
    months, total_interest = _run(principal, rate, payment, extra_monthly, total_months, yearly)
    if extra_monthly:
        _, interest_without_extra = _run(principal, rate, payment, ZERO, total_months, None)
    else:
        interest_without_extra = total_interest
    return {
        "payment": payment,
        "total_interest": total_interest,
        "total_paid": principal + total_interest,
        "payoff_months": months,
        "interest_saved": interest_without_extra - total_interest,
        "yearly": yearly,
    }
