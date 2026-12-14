# Security rules

## Secrets
- Never hardcode secrets, keys, passwords or connection strings in code, tests, docs or Terraform files.
- Read `DATABASE_URL` and `ORIGIN_SECRET` from environment variables, which come from SSM Parameter Store in the cloud.
- Never print or log secrets, or the `X-Origin-Secret` value.
- Never commit `.env`, `.venv/`, `terraform.tfstate*`, `.terraform/` or `*.tfvars` with real values. Keep them in `.gitignore`.
- Compare the origin secret with `hmac.compare_digest`.

## Access control
- The origin-secret middleware must cover every route, including `/mcp`, and may skip only `/health` and an empty `ORIGIN_SECRET`.
- Do not weaken or remove the middleware to make a test or feature pass.
- Read allowed origins from `CORS_ORIGIN`. Never hardcode them.
- `*` is allowed only for local development and the first deploy, because the Amplify domain isn't known yet.
- After Amplify is created, set `CORS_ORIGIN` to the Amplify domain (plus localhost for dev). Add this step to `docs/DEPLOY.md`.
- Never use `*` together with credentials or cookies.
- Keep CORS as the outermost middleware so preflight requests pass.
- Keep MCP read-only: no write or delete tools.

## Input and data
- Validate all input with Pydantic and enforce the spec bounds, returning 422 outside them.
- Use SQLAlchemy parameters only, and never build SQL from strings.
- Use `Decimal` for money and never `float`.
- Return generic error messages to users, and keep details in the logs only.
- Do not log full request bodies.

## LLM safety
- Send the model only compact numeric inputs and key results, never the full schedule or free text from users.
- Keep the 30-per-day cap on fresh LLM calls, and never bypass it.
- Add the disclaimer in code, not in the prompt.
- Treat model output as text only. Never execute it or render it as HTML.

## Frontend
- Show API text with React's normal rendering. Never use `dangerouslySetInnerHTML` or `innerHTML`.
- Do not hardcode secrets or the API URL. Use `VITE_API_BASE_URL`.
- Only `VITE_` variables are public, so never put secrets in them.
- Bundle libraries with the app, and add dependencies only when necessary.

## Infrastructure
- Never run `terraform plan`, `apply` or `destroy`, or any AWS command. Only `terraform fmt` and `terraform init -backend=false && terraform validate` are allowed.
- Keep RDS private, with no public access.
- The EC2 security group must allow only the CloudFront prefix list, and must have no SSH.
- Give the IAM role only `bedrock:InvokeModel` (and `InvokeModelWithResponseStream` if streaming is used), plus read access to the two SSM parameters.
- Scope Bedrock access to the specific model ARN from `BEDROCK_MODEL_ID`. Never use `Action: "*"`, `bedrock:*` or `Resource: "*"`.
- If the `us.` inference profile fallback is needed, allow the inference profile ARN plus the foundation model ARN with a wildcard in the region segment only. Add a comment in the Terraform explaining why.
- Keep the $20 budget alert.

## Dependencies
- Pin dependency versions.
- Before adding a package, state why it is needed.
- Run a dependency audit (`pip-audit`) when dependencies change.

## Working rules for Claude
- Before changing code that touches auth, input handling, the database or IAM, state the security risk.
- Add a test for each security behavior, such as a rejected secret or an out-of-range value.
- Document known limits, such as the lack of user login, instead of hiding them.
