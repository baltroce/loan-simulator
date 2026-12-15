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

## Frontend
Copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_API_BASE_URL` (the API base URL, no trailing slash). Then `cd frontend && npm ci && npm run dev` and open the printed URL with the API running. Tabs: Loan, Savings, Saved (select 2 scenarios of the same type to Compare). `amplify.yml` at the repo root builds it on Amplify.

## Configuration
Environment variables: `DATABASE_URL` (SQLite locally, Postgres in the cloud), `ORIGIN_SECRET`, `CORS_ORIGIN`, `BEDROCK_MODEL_ID` (default `amazon.nova-lite-v1:0`). Frontend: `VITE_API_BASE_URL`.

## Using the MCP server
```mermaid
flowchart LR
    Claude["Claude Code / MCP client"] -->|"HTTP /mcp/ + X-Origin-Secret"| Guard
    Web["React frontend"] -->|"REST /api/*"| Guard
    subgraph API["FastAPI app"]
        Guard["Origin-secret middleware"] --> MCP["MCP tools (read-only)"]
        Guard --> REST["REST routes"]
        MCP --> Services["services.py + explain.py"]
        REST --> Services
    end
    Services --> Calc["calc/ (Decimal)"]
    Services --> DB[("SQLite / Postgres")]
    Services -->|"cached, 30 per day"| Bedrock["Bedrock"]
```

Tools (all read-only, no write or delete):
- `calculate_loan(principal, annual_rate_pct, years, extra_monthly=0, include_yearly=False)`
- `calculate_savings(initial, monthly_contribution, annual_rate_pct, years, inflation_pct=0, include_yearly=False)`
- `list_scenarios()` lists scenarios saved through the REST API
- `explain_scenarios(scenario_ids)` explains 1 scenario or compares 2 of the same type

Steps:
1. Start the API: `uvicorn app.main:app --reload`. Without `ORIGIN_SECRET` no header is needed locally.
2. Register the server. Use the trailing slash in the URL.
   ```
   # local
   claude mcp add --transport http loan-simulator http://localhost:8000/mcp/

   # deployed (ORIGIN_SECRET is set): CloudFront domain plus the secret header
   claude mcp add --transport http loan-simulator https://<cloudfront-domain>/mcp/ --header "X-Origin-Secret: <secret>"
   ```
3. Check it: run `claude mcp list`, or type `/mcp` inside Claude Code.
4. Ask in plain language, for example:
   - "Calculate a 200000 loan at 4% for 30 years."
   - "What if I add 200 a month extra? How much interest do I save?"
   - "List my saved scenarios and explain the first one."

Notes: money values come back as strings. `explain_scenarios` needs AWS credentials for Bedrock and counts toward the 30 fresh calls per day. Never commit the secret.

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
Done: P1 calc engine, P2 API + DB + security, P3 explainer, P4 MCP, P5 frontend. Next: P6 Terraform. See the Status checklist in CLAUDE.md.
