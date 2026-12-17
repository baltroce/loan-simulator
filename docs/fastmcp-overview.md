# FastMCP overview

A short guide to the MCP server for readers new to the project.

## Purpose
- MCP (Model Context Protocol) is a standard that lets AI assistants call tools on a server.
- FastMCP is the Python library that builds that server. Here it exposes four read-only tools.
- An assistant such as Claude Code connects to `/mcp/`, lists the tools and calls them to compute loans, list saved scenarios or get an explanation.

## Mount point
- `app/main.py` builds the MCP web app and mounts it on the FastAPI app:

```python
mcp_app = mcp.http_app(path="/", stateless_http=True)
app.mount("/mcp", mcp_app)
```

- Clients use `https://<host>/mcp/` (trailing slash).
- `stateless_http=True`: no session is kept between calls.
- The MCP lifespan is combined with FastAPI's, so both start together.

## Tools
All tools are in `app/mcp_server.py`. None writes or deletes data.

| Tool | What it does | Inputs | Returns | Calls |
|---|---|---|---|---|
| `calculate_loan` | Computes a loan | `principal`, `annual_rate_pct`, `years`, `extra_monthly` (default 0), `include_yearly` (default false) | Payment, total interest, total paid, payoff months, interest saved; yearly table only if requested | `services.calculate_loan` |
| `calculate_savings` | Projects savings growth | `initial`, `monthly_contribution`, `annual_rate_pct`, `years`, `inflation_pct` (default 0), `include_yearly` (default false) | Final balance, total contributed, interest earned, real final balance; yearly table only if requested | `services.calculate_savings` |
| `list_scenarios` | Lists saved scenarios, newest first | none | Scenarios with inputs and results, yearly tables removed | `services.list_scenarios` |
| `explain_scenarios` | AI explanation of 1 scenario, or a comparison of 2 of the same type | `scenario_ids` (list of 1 or 2 distinct ids) | `text`, `cached`, `model` | `explain.explain_scenarios` |

- Money values come back as strings.
- Tool inputs reuse the same bounded types as REST (`Amount`, `RatePct`, `Years`, ...), so limits are the same.

## Shared logic
| Service function | REST route | MCP tool |
|---|---|---|
| `calculate_loan` | `POST /api/calc/loan` | `calculate_loan` |
| `calculate_savings` | `POST /api/calc/savings` | `calculate_savings` |
| `list_scenarios` | `GET /api/scenarios` | `list_scenarios` |
| `explain.explain_scenarios` | `POST /api/explain` | `explain_scenarios` |
| `create_scenario`, `get_scenario`, `delete_scenario` | `/api/scenarios` routes | none (read-only) |

- Same functions, so the same numbers come out of both.
- `explain_scenarios` reuses `EXPLAIN_ERRORS` from `app/api.py` for its error messages.
- MCP differences: it opens its own database session (`SessionLocal`), and it drops yearly tables unless `include_yearly` is true.

## Security
- Route: AI client → CloudFront → `OriginSecretMiddleware` → `/mcp`.
- CloudFront adds the `X-Origin-Secret` header. A missing or wrong value returns 403.
- The middleware covers `/mcp` like every other route. It skips only `/health`, CORS preflight (OPTIONS) and an empty `ORIGIN_SECRET` (local use).
- The secret is compared with `hmac.compare_digest` and is never logged.
- Tool-level limits:
  - Input bounds from the shared types (422-style errors).
  - `explain_scenarios` counts toward the 30-fresh-calls-per-day cap. Cached answers don't count.
  - Errors reach the client as generic `ToolError` messages.
- There is no user login. Anyone with the secret can call every tool.

## Dependencies and configuration
| Item | Detail |
|---|---|
| Package | `fastmcp==4.2.9` |
| Related packages | `fastapi`, `pydantic`, `sqlalchemy`, `boto3` (Bedrock) |
| `DATABASE_URL` | Database used by `list_scenarios` and `explain_scenarios` |
| `ORIGIN_SECRET` | Header value checked by the middleware |
| `CORS_ORIGIN` | Allowed browser origins |
| `BEDROCK_MODEL_ID` | AI model for explanations |
| `AWS_REGION` | Region for the Bedrock client |

Register it in Claude Code (see README for the deployed form):

```
claude mcp add --transport http loan-simulator http://localhost:8000/mcp/
```

## Flow
```mermaid
flowchart LR
    A[AI client] --> B[CloudFront]
    B -->|adds X-Origin-Secret| C[security.py<br/>origin check]
    C -->|403 if wrong| X[Rejected]
    C --> D[main.py<br/>mount /mcp]
    D --> E[mcp_server.py<br/>4 tools]
    E --> F[services.py<br/>explain.py]
    F --> G[(Database)]
    F --> H[Bedrock<br/>explain only]
    G --> R[Response]
    H --> R
    F --> R
```
