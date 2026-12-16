# Technical overview

Source of truth for requirements: `SPEC.md`. AWS services: `docs/AWS.md`. Deploy steps: `docs/DEPLOY.md`.

## Principles
- Python computes every number. The LLM only explains results.
- Money is `Decimal`, EUR only, rounded half-up to cents each period. Never `float`.
- REST and MCP call the same service functions (`app/services.py`).
- The LLM gets compact JSON (inputs and key results), never the full schedule.

## Architecture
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

## Backend modules (`app/`)

| Module | Role |
|---|---|
| `calc/rounding.py` | Half-up rounding to cents. |
| `calc/loan.py` | Amortization: monthly payment, extra payments, payoff time, interest saved, yearly summary. Handles 0% rate and adjusts the final payment. |
| `calc/savings.py` | Monthly compounding with contributions, plus inflation-adjusted (real) balance. |
| `schemas.py` | Pydantic request and response models. Enforce the spec bounds (422 outside them). |
| `models.py`, `db.py` | SQLAlchemy models and session. SQLite locally, Postgres via `DATABASE_URL`. |
| `services.py` | The shared functions called by REST and MCP. |
| `api.py` | REST routes. |
| `explain.py` | Builds the compact LLM input, calls Bedrock Converse, caches, enforces the daily cap. |
| `mcp_server.py` | Hand-written FastMCP tools. Read-only. |
| `security.py` | Origin-secret middleware. |
| `main.py` | App assembly: CORS, middleware, routes, MCP mount. |

## Endpoints

| Method and path | Purpose |
|---|---|
| `POST /api/calc/loan` | Loan result with yearly rows. |
| `POST /api/calc/savings` | Savings result with yearly rows. |
| `POST/GET /api/scenarios` | Save (server recomputes) and list scenarios. |
| `GET/DELETE /api/scenarios/{id}` | Read or delete one scenario. |
| `POST /api/explain` | Explain 1 scenario, or compare 2 of the same type. Returns `{text, cached, model}`. |
| `GET /health` | Health check, no secret needed. |
| `/mcp` | MCP server (stateless HTTP). All routes except `/health` need `X-Origin-Secret` when `ORIGIN_SECRET` is set. |

## Explain flow
1. Load the scenario or scenarios and build the compact JSON.
2. Compute the cache key: hash of inputs, `PROMPT_VERSION` and model. A hit returns the stored text and does not count toward the cap.
3. A miss checks the cap of 30 fresh calls per day, kept in the database. Over the cap returns 429.
4. Call Bedrock Converse (`BEDROCK_MODEL_ID`, temperature 0.2, max 400 tokens). The prompt asks for plain language, up to 150 words, only the given numbers, no advice.
5. Code appends "Educational only, not financial advice." The model output is shown as plain text only.

## MCP tools
`calculate_loan`, `calculate_savings` (yearly rows off by default), `list_scenarios`, `explain_scenarios`. No write or delete tools. Mounted at `/mcp` with `http_app(path="/", stateless_http=True)` and `combine_lifespans`.

## Middleware order
1. CORS (outermost, so preflight requests pass). Allowed origins come from `CORS_ORIGIN`.
2. Origin-secret check. It covers every route including `/mcp`, compares with `hmac.compare_digest`, and is skipped only for `/health` or an empty `ORIGIN_SECRET`.

## Configuration (environment)

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | Database connection. Local default is SQLite. From SSM in the cloud. |
| `ORIGIN_SECRET` | Value of the `X-Origin-Secret` header. From SSM in the cloud. Empty means no check (local only). |
| `CORS_ORIGIN` | Allowed origins. `*` only for local dev and the first deploy. |
| `BEDROCK_MODEL_ID` | Bedrock model. Default `amazon.nova-lite-v1:0`. |
| `VITE_API_BASE_URL` | Frontend build setting for the API address. |

## Frontend (`frontend/`)
Vite, React, TypeScript, Recharts. One page with tabs Loan, Savings and Saved. Sliders recalculate live (debounced 300 ms) through the REST API. Includes a chart, Save, Explain, Compare (two scenarios from the Saved tab) and a disclaimer footer. API text is rendered as plain text.

## Infrastructure (`infra/`)
Flat Terraform files with local state. The provider is pinned to one profile and account ID in `versions.tf`. The EC2 boot script and systemd unit are in `user_data.sh.tftpl`. Only `terraform fmt` and `init -backend=false && validate` are allowed for Claude.

## Tests
`pytest -q`. The calc engine has unit tests (for example 200,000 at 4% for 30 years gives a payment of 954.83). The API runs against a test database. The explainer uses a fake Bedrock client. MCP tests use the FastMCP in-memory client. There are no frontend tests.

## Known limits
- No user login. The origin secret only blocks direct access around CloudFront.
- One EC2 instance and one single-AZ database, with no high availability.
- EUR only.
