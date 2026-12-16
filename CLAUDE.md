# Loan & Savings Simulator (POC)
Python 3.14. Python computes all numbers (Decimal, EUR). The LLM only explains results.
Source of truth: SPEC.md. Phases: docs/PLAN.md. Decisions are FINAL; don't propose alternatives.

## Rules
- Read only files named in the task. Don't explore the repo or re-read files you just edited.
- Never read or print .env, *.tfvars, *.tfstate*.
- Never run terraform plan/apply/destroy or any AWS command. Only `terraform fmt` and `terraform init -backend=false && terraform validate`.
- Money: Decimal, ROUND_HALF_UP to cents each period. Never float.
- LLM input: compact JSON (inputs + key results), never the full schedule.
- REST and MCP call the same service functions.
- Use `Enum` (e.g. `StrEnum`) for fixed value sets (scenario type, etc.), not bare strings.
- Use descriptive names for variables and parameters (`total_months`, not `n`). No one-letter names except loop indexes.
- Use `fastapi.status` constants (`status.HTTP_404_NOT_FOUND`) for HTTP codes, not numbers.
- After each change, update README.md if it affects features, API, commands, config or status.
- Add a short docstring to every public module, class, and function.
- No pandas/numpy, auth, extra features, or frontend tests.
- Ask only real blockers (max 3 questions).
- Replies: max 5 lines. No recap of code you wrote.
- Tests run quietly; show failures only.
- After a phase: update Status, then stop. Don't start the next phase.

## Detailed rules
- Commits: .claude/rules/commits.md
- Testing: .claude/rules/testing.md
- Security: .claude/rules/security.md

## Layout
- app/: calc/ (rounding, loan, savings), schemas, db, models, api, explain, mcp_server, security, main
- tests/
- frontend/: Vite + React + TS + Recharts
- infra/: flat Terraform, local state
- infra/user_data.sh.tftpl: boot script with the inline systemd unit (no deploy/ folder)
- docs/: PLAN.md, technical.md, DEPLOY.md (SPEC.md is at the repo root)

## Commands
- Test backend: `pytest -q`
- Run API: `uvicorn app.main:app --reload`
- Build frontend: `cd frontend && npm run build --silent`
- Check Terraform: `cd infra && terraform fmt && terraform init -backend=false && terraform validate -no-color`

## Status
- [x] P1 calc engine + tests
- [x] P2 API + DB + tests
- [x] P3 explainer + tests (fake Bedrock client)
- [x] P4 MCP + tests (FastMCP in-memory Client)
- [x] P5 frontend
- [x] P6 Terraform + docs/DEPLOY.md + systemd unit
- [x] Deployed: Terraform applied (account pinned in infra/versions.tf), Amplify frontend built from `main`
- [x] CORS tightened to the Amplify domain (DEPLOY.md section 4) and smoke tests passed