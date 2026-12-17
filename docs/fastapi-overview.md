# FastAPI overview

A short guide to the web server for readers new to the project.

## Role
- FastAPI is the web server. It receives requests from the website and from AI tools, and returns answers.
- It does no math itself. It passes work to the calculation code, the database and the AI explainer.
- Web routes and MCP tools call the same functions in `app/services.py`.

*FastAPI = a Python toolkit for building web servers. MCP = a standard that lets AI assistants call tools on a server.*

## Request flow
Client → security check → `app/api.py` (validates input) → `app/services.py` (logic) → database or Bedrock → response.

## Key files
| File | Job |
|---|---|
| `app/main.py` | Starts the app, adds `/health`, mounts `/mcp`, sets middleware |
| `app/api.py` | The REST routes |
| `app/schemas.py` | Shape and limits of inputs and outputs |
| `app/services.py` | Shared logic for REST and MCP |
| `app/calc/` | Loan and savings math (Decimal, rounded to cents) |
| `app/explain.py` | AI explanations: cache, daily cap, Bedrock call |
| `app/models.py`, `app/db.py` | Database tables and connection |
| `app/security.py` | Origin-secret check |
| `app/mcp_server.py` | Read-only tools for AI assistants |

## Endpoints
| Feature | Method | Path | Purpose | Returns |
|---|---|---|---|---|
| Calculate | POST | `/api/calc/loan` | Compute a loan | Payment, total interest, payoff months, interest saved, yearly table |
| Calculate | POST | `/api/calc/savings` | Project savings | Final balance, interest earned, real value, yearly table |
| Scenarios | POST | `/api/scenarios` | Save a named scenario | Saved scenario (201) |
| Scenarios | GET | `/api/scenarios` | List scenarios | List |
| Scenarios | GET | `/api/scenarios/{id}` | Get one | Scenario, or 404 |
| Scenarios | DELETE | `/api/scenarios/{id}` | Delete one | Empty (204), or 404 |
| Explain | POST | `/api/explain` | Explain 1 scenario, or compare 2 of the same type | `text`, `cached`, `model` |
| Health | GET | `/health` | Liveness check | `{"status": "ok"}` |
| MCP | any | `/mcp/` | Entrance for AI tools | Four read-only tools |

## Input limits
Anything outside these returns 422. Unknown fields are rejected.

| Field | Allowed |
|---|---|
| Principal, initial deposit | 0 to 10,000,000 |
| Extra monthly payment, monthly contribution | 0 to 100,000 |
| Annual rate % | 0 to 30 |
| Inflation % | 0 to 20 |
| Years | 1 to 40 |
| Scenario name | 1 to 100 characters |
| Explain ids | 1 or 2, distinct |

## Key flows
**Save a scenario**
1. Client sends type, name and inputs.
2. FastAPI validates them.
3. The server recomputes the results and ignores any numbers from the client.
4. It stores inputs and results, and returns the scenario.

**Explain**
1. Client sends scenario ids.
2. The server builds a compact summary of inputs and key results (never the full schedule).
3. A matching stored answer is returned with `cached: true`.
4. Otherwise, if 30 fresh calls were already made today, it returns 429.
5. Otherwise it calls Bedrock, stores the text and returns it.

| Explain error | Status |
|---|---|
| Scenario missing | 404 |
| Mixed types | 422 |
| Daily cap reached | 429 |
| Bedrock unavailable | 502 |

## Auth and permissions
- There are no user accounts. Anyone who can reach the server can use it.
- CloudFront adds an `X-Origin-Secret` header. Requests without the right value get 403.
- The check covers every route, including `/mcp`. It skips `/health`, CORS preflight (OPTIONS) and an empty `ORIGIN_SECRET` (local use).
- CORS origins come from `CORS_ORIGIN`. The default is `*`, so narrow it after deploying.
- MCP tools are read-only.

## Config and running
- Start: `uvicorn app.main:app --reload`
- Settings are environment variables:

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | SQLite locally, Postgres in the cloud |
| `ORIGIN_SECRET` | Shared secret header value |
| `CORS_ORIGIN` | Allowed origins |
| `BEDROCK_MODEL_ID` | AI model |
| `AWS_REGION` | Region for Bedrock |

- External services: Amazon Bedrock, RDS PostgreSQL, CloudFront, SSM Parameter Store.

## Glossary
| Term | Meaning |
|---|---|
| Endpoint / route | A URL the server answers |
| Validation | Checking input against rules before use |
| Pydantic | Library that defines and checks those rules |
| Middleware | A checkpoint every request passes through |
| CORS | Browser rule on which websites may call the server |
| Bedrock | Amazon's service for running AI models |
| Cache | Stored answers reused to avoid repeat work |
| Decimal | Exact number type for money |
| SSM | AWS store for settings and secrets |
| CloudFront | AWS front door that forwards traffic to the server |

## Architecture
```mermaid
flowchart LR
    Web["Website (browser)"]
    AI["AI assistant (MCP client)"]
    CF["CloudFront<br/>adds X-Origin-Secret"]
    Sec{"Security check<br/>app/security.py"}
    Blocked["403 Forbidden"]

    subgraph FastAPI["FastAPI server (app/main.py)"]
        CORS["CORS + middleware"]
        REST["REST routes<br/>app/api.py"]
        MCP["MCP entrance /mcp<br/>app/mcp_server.py<br/>4 read-only tools"]
        Schema["schemas.py<br/>validate input"]
    end

    Svc["services.py<br/>shared logic"]
    Calc["calc/<br/>loan and savings math"]
    Explain["explain.py<br/>cache, daily cap"]
    DB[("Database<br/>SQLite locally<br/>RDS PostgreSQL in cloud")]
    Bedrock[("Amazon Bedrock<br/>AI model")]
    Resp["JSON response"]

    Web --> CF
    AI --> CF
    CF --> Sec
    Sec -- "No" --> Blocked
    Sec -- "Yes" --> CORS
    CORS --> REST
    CORS --> MCP
    REST --> Schema
    Schema -- "422 if invalid" --> Resp
    Schema --> Svc
    MCP --> Svc
    Svc --> Calc
    Svc --> Explain
    Svc --> DB
    Explain --> DB
    Explain --> Bedrock
    Explain -- "429 cap / 502 Bedrock down" --> Resp
    Calc --> Resp
    DB --> Resp
    Resp --> Web
    Resp --> AI
```