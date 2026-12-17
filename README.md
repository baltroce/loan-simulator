# Loan & Savings Simulator

Learning POC for AWS, FastAPI, FastMCP and Terraform. Python computes all numbers (Decimal, EUR only); an LLM (Amazon Bedrock) only explains them. Educational only, not financial advice.

## Features
- Loan calculator with optional extra monthly payments (payment, total interest, payoff time, interest saved).
- Savings calculator with monthly contributions and inflation (final balance, interest earned, real value).
- Save, list and delete scenarios.
- AI explanation of one scenario or a comparison of two (cached, 30 fresh calls per day).
- Read-only MCP server: `calculate_loan`, `calculate_savings`, `list_scenarios`, `explain_scenarios`.

## Stack
- **Backend:** Python 3.14, FastAPI, Pydantic, SQLAlchemy, boto3, FastMCP, pytest
- **Frontend:** Vite, React, TypeScript, Recharts (Amplify)
- **AWS (us-east-2):** EC2, RDS PostgreSQL, CloudFront, SSM, Bedrock, Terraform

## Setup and commands
```
pip install -r requirements-dev.txt
pytest -q
uvicorn app.main:app --reload
cd frontend && npm ci && npm run dev          # needs frontend/.env.local
cd frontend && npm run build --silent
cd infra && terraform fmt && terraform init -backend=false && terraform validate -no-color
```

## Configuration
| Variable | Meaning |
|---|---|
| `DATABASE_URL` | SQLite locally, Postgres in the cloud |
| `ORIGIN_SECRET` | `X-Origin-Secret` value; empty means no check (local only) |
| `CORS_ORIGIN` | Allowed origins |
| `BEDROCK_MODEL_ID` | Default `amazon.nova-lite-v1:0` |
| `VITE_API_BASE_URL` | Frontend API address, no trailing slash and no `/api` (e.g. `http://localhost:8000`). Copy `frontend/.env.example` to `frontend/.env.local` |

## Using the frontend
Tabs **Loan** and **Savings** (sliders update results about 300 ms later), **Saved** (select one to **Explain**, or exactly two of the same type to **Compare**). **Save** stores the inputs under a name and the server recomputes the results; **Explain** works only on a saved scenario. Fresh explanations are capped at 30 per day.

## Using the MCP server
Tools are read-only. Money values come back as strings. `explain_scenarios` needs Bedrock credentials and counts toward the daily cap.
```
# local (no secret needed)
claude mcp add --transport http loan-simulator http://localhost:8000/mcp/

# deployed
claude mcp add --transport http loan-simulator https://<cloudfront-domain>/mcp/ --header "X-Origin-Secret: <secret>"
```
Check with `claude mcp list` or `/mcp`. Never commit the secret.

> Deploying needs a **public** GitHub repo: the EC2 boot script clones it without credentials.

## Screenshots
![Loan tab](images/loan-simulator-loan.png)
![Savings tab](images/loan-simulator-savings.png)
![Saved scenarios tab](images/loan-simulator-saved.png)

## Architecture
![AWS tools diagram](docs/images/aws-tools-diagram.png)

## Docs
- [SPEC.md](SPEC.md): requirements and decisions
- [docs/PLAN.md](docs/PLAN.md): build phases P1 to P6
- [docs/technical.md](docs/technical.md): architecture diagram, modules, endpoints, explain flow, middleware
- [docs/fastapi-overview.md](docs/fastapi-overview.md): beginner guide to the FastAPI server
- [docs/terraform-overview.md](docs/terraform-overview.md): beginner guide to the Terraform setup
- [docs/AWS.md](docs/AWS.md): AWS services and how they connect
- [docs/DEPLOY.md](docs/DEPLOY.md): AWS account check, apply, smoke tests, Amplify, CORS, teardown

## Status
P1 to P6 done and deployed. See the checklist in CLAUDE.md.
