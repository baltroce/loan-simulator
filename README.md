# Loan & Savings Simulator

A small learning POC for AWS, FastAPI, FastMCP and Terraform. Python computes all numbers (Decimal, EUR only). An LLM (Amazon Bedrock) only explains the results. Educational only, not financial advice.

## Features
- Loan calculator with optional extra monthly payments (payment, total interest, payoff time, interest saved).
- Savings calculator with monthly contributions and inflation (final balance, interest earned, real value).
- Save, list and delete scenarios.
- AI explanation of one scenario, or a comparison of two (cached, capped at 30 fresh calls per day).
- MCP server with read-only tools: `calculate_loan`, `calculate_savings`, `list_scenarios`, `explain_scenarios`.

## Stack
- **Backend:** Python 3.14, FastAPI, Pydantic, SQLAlchemy, boto3, FastMCP, pytest
- **Frontend:** Vite, React, TypeScript, Recharts (hosted on Amplify)
- **AWS (us-east-2):** EC2, RDS PostgreSQL, CloudFront, SSM Parameter Store, Bedrock, managed with Terraform

## Project layout
- `app/` and `tests/` FastAPI backend and pytest tests
- `frontend/` React app
- `infra/` Terraform (flat files, local state)
- `SPEC.md` requirements; `docs/` PLAN.md, technical.md, DEPLOY.md

## Commands
```
# Install (dev)
pip install -r requirements-dev.txt

# Test backend
pytest -q

# Run API
uvicorn app.main:app --reload

# Build frontend
cd frontend && npm run build --silent

# Check Terraform
cd infra && terraform fmt && terraform init -backend=false && terraform validate -no-color
```

## Configuration
Environment variables: `DATABASE_URL` (SQLite locally, Postgres in the cloud), `ORIGIN_SECRET`, `CORS_ORIGIN`, `BEDROCK_MODEL_ID` (default `amazon.nova-lite-v1:0`). Frontend: `VITE_API_BASE_URL`.

## Docs
- [SPEC.md](SPEC.md): requirements and decisions
- [docs/PLAN.md](docs/PLAN.md): build phases P1 to P6
- docs/DEPLOY.md: deployment steps (added in P6)

## API
- `POST /api/calc/loan`, `POST /api/calc/savings`
- `POST/GET /api/scenarios`, `GET/DELETE /api/scenarios/{id}`
- `POST /api/explain` (1 or 2 scenario ids of the same type; cached, 30 fresh calls per day)
- `/mcp` MCP endpoint (streamable HTTP, stateless) with read-only tools; `include_yearly` is off by default.
- `GET /health` (no secret needed). All other routes need the `X-Origin-Secret` header when `ORIGIN_SECRET` is set.

## Status
Done: P1 calc engine, P2 API + DB + security, P3 explainer, P4 MCP. Next: P5 frontend, P6 Terraform. See the Status checklist in CLAUDE.md.
