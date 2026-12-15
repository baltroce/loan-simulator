# AWS services used

All in account `496009540878`, region us-east-2, created by Terraform in `infra/` (except Amplify, which you create by hand).

## What each service does

| Service | What it does here |
|---|---|
| **Amplify** | Hosts the React frontend (static files). |
| **CloudFront** | Public entry point for the API. Gives HTTPS and forwards requests to EC2. Adds the secret header `X-Origin-Secret`. |
| **EC2** | A small virtual server that runs the FastAPI app and the MCP server (systemd service, port 8000). |
| **Elastic IP** | A fixed public address for the EC2 instance, so CloudFront always finds it. |
| **Security groups** | Firewalls. EC2 accepts port 8000 only from CloudFront. RDS accepts port 5432 only from EC2. No SSH. |
| **RDS (PostgreSQL)** | The database for saved scenarios and the daily LLM call counter. Private, no public access. |
| **SSM Parameter Store** | Keeps the two secrets (`DATABASE_URL`, `ORIGIN_SECRET`) so they never sit in code. |
| **IAM role** | The identity of the EC2 instance. It may call one Bedrock model and read the two parameters, nothing else. Session Manager access is attached for debugging without SSH. |
| **Bedrock** | Runs the LLM (`amazon.nova-lite-v1:0`) that explains the results. It never calculates numbers. |
| **Budgets** | Sends an email alert at the $20 budget. |
| **Default VPC and subnets** | The existing network that EC2 and RDS live in. Terraform only looks it up. |

## How they connect

```
Browser
  |
  +--> Amplify (frontend files)
  |
  +--> CloudFront --(HTTPS, adds X-Origin-Secret)--> EC2 (FastAPI + MCP, port 8000)
                                                      |   |
                                    reads secrets  <--+   +--> RDS PostgreSQL (port 5432)
                                    (SSM, via IAM role)   |
                                                          +--> Bedrock (explanations)

Budgets --> email alert (watches the whole account's cost)
```

Claude Code reaches the MCP server through the same CloudFront address (`/mcp`).

## Request flow

1. The browser loads the frontend from Amplify.
2. The frontend calls the API through CloudFront.
3. CloudFront forwards the call to EC2 with the `X-Origin-Secret` header. The app rejects any request without it.
4. EC2 calculates the numbers in Python and reads or writes saved scenarios in RDS.
5. For an explanation, EC2 sends a compact JSON of inputs and key results to Bedrock. At most 30 fresh calls per day.

## Why it is safe

- Only CloudFront can reach EC2, and only EC2 can reach RDS.
- Secrets live in SSM and are read at boot through the IAM role.
- The IAM role is limited to one Bedrock model and two parameters.
- Terraform is pinned to the profile and account ID in `infra/versions.tf`, so it cannot apply to another account.

## Known limits

- There is no user login. The origin secret only stops direct access around CloudFront.
- One EC2 instance and one database: no high availability. This is a learning POC.
