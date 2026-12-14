# Plan: phases only
Rules are in CLAUDE.md and requirements in SPEC.md. Read ONLY your phase's section here. Commit after each phase.

## Before P1 (manual)
- Bedrock playground (us-east-2, amazon.nova-lite-v1:0): finalize the explainer system prompt and paste it into SPEC.md.
- Confirm the default VPC exists in us-east-2.

## P1 Calc engine
Files: requirements.txt, pytest.ini (pythonpath = .), app/calc/{rounding,loan,savings}.py, tests/{test_rounding,test_loan,test_savings}.py
- Pure Decimal functions: loan_schedule(), savings_projection(). Loan payment = P*r/(1-(1+r)^-n), r=0 branch = P/n, last payment adjusted.
- Loan results include payoff_months and interest_saved_vs_no_extra (second run without extra). yearly[] is aggregated from the monthly loop.
- Savings: interest first, then contribution at month end. real_balance = nominal / (1+infl)^years.
- Done when: pytest -q passes: 200000/4%/30y -> 954.83; extra lowers months and interest; 0% works; final balance is 0.00; savings matches the closed form; inflation case.

## P2 API + DB + security
Files: app/{schemas,db,models,services,api,security,main}.py, tests/{conftest,test_api,test_security}.py
- services.py holds calc + scenario functions (REST and MCP both use it). db.py exposes get_session().
- conftest sets DATABASE_URL to a temp SQLite file before imports (no dependency overrides, and MCP tests share it).
- create_all on startup (no Alembic). Decimals serialized as strings. CORS_ORIGIN env (default "*").
- Middleware: CORS outermost, origin-secret inside. It skips /health, OPTIONS and an empty secret.
- /explain is not created yet.
- Done when: calc, scenario CRUD, /health, 422 bounds, and 403-without-header (secret set) tests pass.

## P3 Explainer
Files: app/explain.py, tests/{fakes,test_explain}.py
- Injected Bedrock client (fake in tests). Compact payload. PROMPT_VERSION. Cache key = sha256(inputs + version + model).
- Cap = explanations rows since 00:00 UTC (cache hits don't count). Disclaimer appended in code.
- Bedrock error -> 502, nothing cached or stored.
- Done when: cache hit makes no 2nd call; the 31st fresh call returns 429; mixed types return 422; unknown id returns 404; Bedrock error returns 502 and stores nothing.

## P4 MCP
Files: app/mcp_server.py, main.py (mount), tests/test_mcp.py
- 4 hand-written tools call services.py. Mount at /mcp with http_app(path="/", stateless_http=True) + combine_lifespans.
- Done when: in-memory Client lists 4 tools; calculate_loan returns 954.83; include_yearly defaults to False; /mcp returns 403 without the header (secret set).

## P5 Frontend
Files: frontend/ (Vite template), src/{api.ts, App.tsx, Calculator.tsx, Saved.tsx, styles.css}, .env.example, amplify.yml (repo root)
- Calculator.tsx is ONE config-driven component for Loan and Savings (fields, endpoint, chart series).
- API Decimals arrive as strings; convert with Number() only for charts. 300 ms debounce inline.
- Compare = exactly 2 same-type items.
- Done when: `npm run build --silent` passes (includes tsc). I check it manually against the local backend.

## P6 Terraform + docs
Files: infra/{versions,variables,main,rds,cloudfront,budget,outputs}.tf, user_data.sh.tftpl, terraform.tfvars.example, docs/DEPLOY.md
- Systemd unit is inline in user_data (no deploy/ folder).
- SSM SecureString /loan-simulator/{DATABASE_URL,ORIGIN_SECRET}. DATABASE_URL ends with ?sslmode=require. EC2 depends_on the params.
- Python: dnf install python${var.python_version} (default 3.14, fallback 3.13). No uv.
- CloudFront origin = aws_eip.public_dns. SG rules as in SPEC. enable_budget variable (default true).
- Bedrock IAM: only the in-region foundation-model ARN.
- Done when: `terraform fmt -check` and `init -backend=false && validate` pass. DEPLOY.md covers: apply (by me), smoke tests (/health, POST calc, /mcp), Amplify steps, `claude mcp add`, teardown.

## Resolved assumptions
- Use the in-region model ID. Use us.amazon.nova-lite-v1:0 only if in-region fails (the IAM policy then needs wider ARNs).
- CORS "*" on the first apply; tighten to the Amplify URL later.