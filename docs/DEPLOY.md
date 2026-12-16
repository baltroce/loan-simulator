# Deploy to AWS (us-east-2)

Claude never runs `terraform plan/apply/destroy` or any AWS command. You run every step below yourself.

## What gets created
EC2 t3.micro (Amazon Linux 2023, Elastic IP, no SSH), RDS PostgreSQL db.t4g.micro (private), CloudFront in front of the EC2 API (HTTPS), two SSM SecureString parameters, an IAM role (Bedrock on one model, read of the two parameters, Session Manager) and a $20 budget alert. The frontend lives on Amplify and is created by hand.

## Before you start
- AWS credentials for the target account, Terraform 1.6 or newer.
- Terraform takes no credentials in `.tf` or `.tfvars` files. The AWS provider uses the standard credential chain: `AWS_*` environment variables, then the `default` profile in `~/.aws/`. `plan` and `apply` build in whatever account those credentials belong to, so check it first:
  - `infra/versions.tf` pins the profile `admin-loan-simulator` and `allowed_account_ids = ["496009540878"]`, so Terraform fails instead of applying to any other account. Run `aws sso login --profile admin-loan-simulator` (if SSO) before `plan`.
  - Run `aws sts get-caller-identity` and confirm the account ID is the intended one.
  - Select a profile with `$env:AWS_PROFILE = "<name>"` (PowerShell), and run `aws sso login --profile <name>` first if you use SSO.
  - To see what was created, open the console in us-east-2 and look for the tag `Project = loan-simulator`.
- Bedrock model access for `amazon.nova-lite-v1:0` enabled in us-east-2 (Bedrock console, Model access).
- The default VPC exists in us-east-2.
- **The GitHub repository must be public.** The EC2 boot script runs `git clone` without credentials, so a private repo makes the deploy fail.
- The branch you deploy (`repo_ref`, default `main`) contains the code you want, pushed to GitHub.

## 1. Apply (you run it)
```
cd infra
cp terraform.tfvars.example terraform.tfvars    # then edit: repo_url, budget_email
terraform init
terraform plan
terraform apply
```
`terraform.tfvars` and the state files are git-ignored. State is local and contains the generated database password and origin secret, so keep it private. Apply takes about 10 minutes (RDS is the slow part). Give the instance another 2 to 3 minutes after apply to finish its boot script.

Useful values:
```
terraform output cloudfront_url                 # https://dxxxx.cloudfront.net
terraform output instance_id
terraform output -raw origin_secret             # for the smoke tests below
```

## 2. Smoke tests
Set the variables once (do not paste the secret into files or chat):
```
URL=$(terraform output -raw cloudfront_url)
SECRET=$(terraform output -raw origin_secret)
```
- Health (no secret needed): `curl -s "$URL/health"` returns `{"status":"ok"}`.
- Calculation: `curl -s -X POST "$URL/api/calc/loan" -H "X-Origin-Secret: $SECRET" -H "Content-Type: application/json" -d '{"principal":"200000","annual_rate_pct":"4","years":30}'` returns `"payment":"954.83"`.
- Secret check: the same request without the header returns 403.
- MCP: `curl -s -o /dev/null -w "%{http_code}\n" -X POST "$URL/mcp/" -H "X-Origin-Secret: $SECRET" -H "Accept: application/json, text/event-stream" -H "Content-Type: application/json" -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"smoke","version":"1"}}}'` returns 200. Without the header it returns 403.

## 3. Amplify (frontend, created by hand)
1. Amplify console, Create new app, Host web app, connect the GitHub repository and the `main` branch.
2. In Settings, Build, Edit, set Root directory `frontend`, Install command `npm ci`, Build command `npm run build`, Output directory `dist`. The newer console uses these fields and ignores `amplify.yml`. If the build fails with `Could not read package.json` at the repo root, the root directory is still `./`.
3. Add the environment variable `VITE_API_BASE_URL` = the `cloudfront_url` output (no trailing slash, no `/api`). Only `VITE_` variables are public: never put the origin secret there.
4. Deploy and open the Amplify URL (`https://main.<id>.amplifyapp.com`).

## 4. Tighten CORS (do this after Amplify exists)
The first deploy uses `cors_origin = "*"` because the Amplify domain was not known. Now restrict it:
1. In `infra/terraform.tfvars` set `cors_origin = "https://main.<id>.amplifyapp.com"` (comma separated, you can add `http://localhost:5173` for development).
2. Run `terraform apply`. The instance is replaced, boots again with the new setting and keeps the same address through the Elastic IP.

Quick alternative without replacing the instance: start an SSM session, edit `CORS_ORIGIN` in `/etc/loan-simulator.env`, then `sudo systemctl restart loan-simulator`. Also set `cors_origin` in `terraform.tfvars` so the next apply does not undo it.

## 5. Connect Claude Code to MCP
```
claude mcp add --transport http loan-simulator "$URL/mcp/" --header "X-Origin-Secret: $SECRET"
claude mcp list
```
Keep the trailing slash in the URL.

## Operations
- Shell on the server (no SSH): `aws ssm start-session --target <instance_id>` (needs the Session Manager plugin).
- Service logs: `sudo journalctl -u loan-simulator -f`. Boot script log: `/var/log/loan-simulator-setup.log`.
- Update the app: push to GitHub, then in a session run `cd /opt/loan-simulator && sudo -u loan git pull && sudo -u loan .venv/bin/pip install -r requirements.txt && sudo systemctl restart loan-simulator`. Or run `terraform apply -replace=aws_instance.app`.

## Troubleshooting
- `dnf` cannot find `python3.14`: set `python_version = "3.13"` and apply again.
- Explain returns 502: check Bedrock model access, the region, and `journalctl` (the log shows the error type only). If only the `us.` inference profile works, the IAM policy needs wider ARNs (see the comment in `infra/main.tf`).
- Apply fails on the security group rule quota: the CloudFront prefix list counts as many rules. Request a quota increase or remove unused groups.
- Known limit: there is no user login. Anyone who can reach the CloudFront URL can use the API, and all saved scenarios are shared. The origin secret only stops direct access to the server, and the 30 fresh Bedrock calls per day cap limits cost.

## Teardown (you run it)
1. Delete the Amplify app in the console (it is not in Terraform).
2. `cd infra && terraform destroy`. The database is deleted with no final snapshot.
3. Check the console for leftovers (Elastic IP, CloudFront, budget) and remove `terraform.tfvars` if you no longer need it.
