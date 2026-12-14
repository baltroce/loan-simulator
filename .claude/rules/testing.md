---
paths:
  - "backend/tests/**/*.py"
  - "backend/app/**/*.py"
---

# Testing rules

## Workflow
- Write the tests first, then the code, and finish each phase only when all tests pass.
- Run `python -m pytest` before every commit.
- Do not delete, skip or weaken a test to make it pass. Fix the code instead.

## Test design
- Test one behavior per test, and name it so it states the behavior and the expected result, for example `test_loan_zero_rate_has_no_interest`.
- Follow Arrange, Act, Assert.
- Keep tests independent so they pass in any order.
- Work out expected values by hand, never with the code under test.
- Compare money as `Decimal`, never as `float`.

## Required cases
- Loan: 200000 at 4% for 30 years gives a payment of 954.83.
- Loan: extra monthly payments reduce both payoff months and total interest.
- Loan: the final payment is adjusted so the balance ends at exactly 0.
- Loan and savings: a 0% rate works.
- Rounding: half-up to cents each period, with a case that sits exactly on a .5 boundary.
- Validation: every bound returns 422 just outside the range and succeeds exactly on the edge.
- Scenarios: create, list, get, delete, and an unknown id returns 404.
- Explain: a second identical request returns `cached: true` and makes no LLM call.
- Explain: the 31st fresh call in a day returns 429, and cache hits do not count toward the cap.
- Explain: the text ends with "Educational only, not financial advice."
- Origin secret: a missing or wrong header is rejected, while `/health` and an empty `ORIGIN_SECRET` are allowed.
- MCP: all four tools work through the in-memory FastMCP client, `include_yearly` defaults to False, and no write or delete tool exists.

## Isolation
- Never call real AWS, Bedrock or the network from a test. Use a fake Bedrock client.
- Use in-memory SQLite for the database, with a fresh database for each test.
- Test MCP with the FastMCP in-memory `Client`.
- Use only synthetic data. Never add real data to tests.
- Do not write frontend tests (the spec excludes them).

## Quality
- Keep the whole suite fast, under about 10 seconds.
- Do not use random values or the current time without fixing them.
- Report coverage, but do not add meaningless tests only to raise the number.
