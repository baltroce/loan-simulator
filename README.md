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
- `frontend/src/` `api.ts` (API client), `Calculator.tsx` (config-driven Loan and Savings), `Saved.tsx`, `App.tsx` (tabs), `styles.css`
- `frontend/` React app
- `infra/` Terraform (flat files, local state); the systemd unit is inline in `user_data.sh.tftpl`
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

## AWS account for Terraform
Terraform takes no credentials in `.tf` or `.tfvars` files. The AWS provider uses the standard credential chain: `AWS_*` environment variables, then the `default` profile in `~/.aws/`. `plan` and `apply` build in whatever account those credentials belong to, so check it first:
- The provider in `infra/versions.tf` pins the profile `admin-loan-simulator` and `allowed_account_ids = ["496009540878"]`, so Terraform fails instead of applying to any other account.
- Run `aws sts get-caller-identity` and confirm the account ID is the intended one.
- Select a profile with `$env:AWS_PROFILE = "<name>"` (PowerShell), and run `aws sso login --profile <name>` first if you use SSO.
- Run `terraform plan` and `apply` from `infra/` only after that check.
- To see what was created, open the console in `us-east-2` and look for the tag `Project = loan-simulator`.

## Using the frontend
A single page built with Vite, React, TypeScript and Recharts. It talks to the REST API only.

Run it locally:
1. Start the API: `uvicorn app.main:app --reload` (default `http://localhost:8000`).
2. Copy `frontend/.env.example` to `frontend/.env.local`. Set `VITE_API_BASE_URL` to the address where the backend runs, with no trailing slash and no `/api` (the app adds `/api/...` itself). Locally that is `http://localhost:8000`. When deployed it is the CloudFront HTTPS domain from the Terraform outputs (for example `https://d1234abcd.cloudfront.net`), set as an Amplify environment variable. Only `VITE_` variables are public, so never put secrets there.
3. `cd frontend && npm ci && npm run dev`, then open the printed URL.

Tabs:
- **Loan** and **Savings**: move the sliders and the results and chart update about 300 ms later. Values outside the allowed ranges are not possible with the sliders; the API enforces the same bounds.
- **Save**: stores the current inputs under the name you type (or the tab title). The server recomputes and stores the results.
- **Explain**: enabled after saving. Shows a plain-language explanation of the saved scenario. Changing a slider clears it, so save again first.
- **Saved**: lists saved scenarios with their key results. Tick one scenario and click **Explain**, or tick exactly two of the same type and click **Compare**. **Delete** removes a scenario.

Notes:
- Explanations are cached, and fresh ones are capped at 30 per day. When the cap is reached the page shows the API message.
- Money values are shown as the exact strings the API returns. The footer carries the "not financial advice" disclaimer.
- The deployed frontend must call the CloudFront URL. CloudFront adds the `X-Origin-Secret` header, so the browser never needs the secret. Set `CORS_ORIGIN` on the backend to the Amplify domain after the first deploy.
- Build: `cd frontend && npm run build --silent`. `amplify.yml` at the repo root builds it on Amplify (`npm ci`, then `npm run build`, output in `frontend/dist`).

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
- [docs/technical.md](docs/technical.md): modules, endpoints, explain flow, middleware, configuration
- [docs/AWS.md](docs/AWS.md): the AWS services used, what they do and how they connect
- [docs/DEPLOY.md](docs/DEPLOY.md): apply, smoke tests, Amplify, CORS, `claude mcp add`, teardown

## API
- `POST /api/calc/loan`, `POST /api/calc/savings`
- `POST/GET /api/scenarios`, `GET/DELETE /api/scenarios/{id}`
- `POST /api/explain` (1 or 2 scenario ids of the same type; cached, 30 fresh calls per day)
- `/mcp` MCP endpoint (streamable HTTP, stateless) with read-only tools; `include_yearly` is off by default.
- `GET /health` (no secret needed). All other routes need the `X-Origin-Secret` header when `ORIGIN_SECRET` is set.

## Status
Done: P1 calc engine, P2 API + DB + security, P3 explainer, P4 MCP, P5 frontend, P6 Terraform + deploy docs (validated only, never applied by Claude). See the Status checklist in CLAUDE.md.
