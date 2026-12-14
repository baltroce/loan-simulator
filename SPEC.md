# SPEC: Loan & Savings Simulator with AI Explainer

All decisions are FINAL.

## Goal
Small, cheap learning POC for AWS, FastAPI, FastMCP and Terraform. Python computes all numbers (Decimal, EUR only). The LLM only explains results. No auth, no extra features.

## Stack
- **Backend:** Python 3.14, FastAPI, Pydantic, SQLAlchemy, boto3, FastMCP, pytest. Plain Decimal, no pandas or numpy. SQLite locally, Postgres in the cloud via `DATABASE_URL`.
- **Frontend:** Vite, React, TypeScript, Recharts, plain CSS, no frontend tests. Amplify Hosting (connected to GitHub, created manually, not in Terraform).
- **AWS (us-east-2):** All in Terraform in `infra/` (flat files, no modules, local state, default VPC):
  - EC2 t3.micro, Amazon Linux 2023, Elastic IP, SSM Session Manager, no SSH
  - RDS PostgreSQL db.t4g.micro, private, single-AZ, 20 GB
  - CloudFront in front of EC2 (HTTP origin :8000) for HTTPS, adds `X-Origin-Secret` header. EC2 SG allows only the CloudFront prefix list.
  - SSM Parameter Store for `DATABASE_URL` and `ORIGIN_SECRET`
  - Bedrock Converse API, model from env `BEDROCK_MODEL_ID` (default `amazon.nova-lite-v1:0`), via EC2 IAM role
  - Budget alert at $20
- **Claude must NEVER** run terraform plan/apply/destroy or any AWS command. Only `terraform fmt` and `init -backend=false && validate` are allowed.

## Features
- `POST /api/calc/loan` (principal, annual_rate_pct, years, extra_monthly) returns payment, total_interest, total_paid, payoff_months, interest_saved, yearly[].
- `POST /api/calc/savings` (initial, monthly_contribution, annual_rate_pct, years, inflation_pct) returns final_balance, total_contributed, interest_earned, real_final_balance, yearly[].
- `POST/GET /api/scenarios`, `GET/DELETE /api/scenarios/{id}`. Server recomputes and stores results.
- `POST /api/explain` (1 or 2 scenario ids of the same type, 2 = comparison) returns `{text, cached, model}`.
  - Input: compact JSON of inputs and key results, never the full schedule.
  - Prompt: plain language, max 150 words, only the given numbers, no advice.
  - temperature 0.2, maxTokens 400. Code appends "Educational only, not financial advice."
  - Cache key: hash(inputs + PROMPT_VERSION + model).
  - Cap: 30 fresh LLM calls per day, counted in DB. Cache hits don't count. Over cap returns 429.
- `GET /health`, no auth.
- **MCP:** hand-written FastMCP tools (do NOT use from_fastapi): `calculate_loan`, `calculate_savings` (include_yearly=False by default), `list_scenarios`, `explain_scenarios`. No write or delete tools. Mounted at `/mcp` with `http_app(path="/", stateless_http=True)` and `combine_lifespans`. Shares functions with REST.
- **Middleware:** CORS outermost so preflight OPTIONS passes. Origin-secret check is HTTP middleware (covers /mcp), skipped when ORIGIN_SECRET is empty or path is /health.
- **Frontend:** one page, tabs Loan | Savings | Saved. Sliders, live results debounced 300 ms, chart, Save, Explain, Compare (select 2 on Saved tab), footer disclaimer. API base URL from `VITE_API_BASE_URL`.

## Conventions
Monthly compounding, payments at end of month, round half-up to cents each period, adjust final loan payment, 0% rate must work.

Validation (422 if exceeded): principal and initial 0–10,000,000; rate 0–30; years 1–40; extra and contribution 0–100,000; inflation 0–20.

## Acceptance
- 200,000 at 4% for 30 years gives payment 954.83.
- Extra payments reduce both payoff time and total interest.
- Explain is cached and capped.

## Process
One phase per session (`/clear` between, commit after each): P1 calc engine + tests, P2 API + DB + tests, P3 explainer + tests (fake Bedrock client), P4 MCP + tests (FastMCP in-memory Client), P5 frontend, P6 Terraform + docs/DEPLOY.md + systemd unit. Details in docs/PLAN.md.