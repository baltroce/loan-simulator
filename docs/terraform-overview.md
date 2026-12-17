# Terraform overview

A short guide to the infrastructure code in `infra/`, for readers new to the project.

## Purpose
- Terraform builds the whole AWS backend: server, database, public entry point, secrets and a cost alert.
- It makes the setup repeatable and reviewable, and removable with one command.
- The website (Amplify) is not created by Terraform. You create it by hand.

## Resources
| Name | Type | Purpose |
|---|---|---|
| `app` | EC2 instance | Runs the API and MCP server |
| `app` | Elastic IP | Fixed public address for the server |
| `app` | Security group | Firewall: port 8000 from CloudFront only, no SSH |
| `postgres` | RDS database | Stores scenarios and the daily AI counter. Private, encrypted |
| `db` | Security group | Firewall: port 5432 from the server only |
| `db` | DB subnet group | Subnets RDS may use |
| `app` | CloudFront distribution | Public HTTPS entry. Adds the secret header |
| `database_url` | SSM parameter | Stores the database address and login |
| `origin_secret` | SSM parameter | Stores the shared header secret |
| `db`, `origin_secret` | Random passwords | Generate the database password and header secret |
| `app` | IAM role, policy, instance profile | Server identity: one Bedrock model plus the two parameters |
| `session_manager` | IAM policy attachment | Debug access without SSH |
| `monthly` | Budget | Email alert at the $20 monthly budget (optional) |

Looked up, not created: the default VPC and subnets, the latest Amazon Linux image, CloudFront's address list and two CloudFront policies.

## Structure (`infra/`)
| File | Job |
|---|---|
| `versions.tf` | Terraform and provider versions, AWS profile, account lock |
| `variables.tf` | Settings you can change |
| `main.tf` | Network lookups, secrets, IAM, server, Elastic IP |
| `rds.tf` | Database and its firewall |
| `cloudfront.tf` | Public entry point |
| `budget.tf` | Cost alert |
| `outputs.tf` | Values printed after apply |
| `user_data.sh.tftpl` | Boot script that installs and starts the app |
| `terraform.tfvars.example` | Template for your own values |
| `.terraform.lock.hcl` | Pins exact provider versions |

## Variables
| Variable | Meaning | Default |
|---|---|---|
| `region` | AWS region | `us-east-2` |
| `instance_type` | Server size | `t3.micro` |
| `python_version` | Python installed on the server | `3.14` |
| `repo_url` | Git URL the server clones (must be public) | none, required |
| `repo_ref` | Branch or tag to deploy | `main` |
| `bedrock_model_id` | AI model allowed by IAM | `amazon.nova-lite-v1:0` |
| `cors_origin` | Allowed website origins | `*` |
| `postgres_version` | Database major version | `16` |
| `enable_budget` | Create the budget alert | `true` |
| `budget_email` | Alert recipient | empty (required if budget on) |

## Outputs
| Output | Meaning |
|---|---|
| `cloudfront_url` | HTTPS base address of the API |
| `instance_id` | Server id, for a debug session |
| `origin_secret` | Header secret. Marked sensitive, shown only on request |

## Dependencies
```mermaid
flowchart LR
    PW[random passwords] --> RDS[(RDS)]
    RDS --> P1[SSM database_url]
    PW --> P2[SSM origin_secret]
    IAM[IAM role + profile] --> EC2
    P1 --> EC2
    P2 --> EC2
    SGA[app security group] --> SGD[db security group] --> RDS
    EC2 --> EIP[Elastic IP] --> CF[CloudFront]
```
- The server waits for both SSM parameters, because its boot script reads them.
- CloudFront points at the Elastic IP's address.
- The database firewall allows only the server's firewall group.

## Workflow
Explained only. Claude does not run plan or apply in this project.
1. Copy `terraform.tfvars.example` to `terraform.tfvars` and fill in your values.
2. `terraform init`: downloads the AWS and random providers.
3. `terraform plan`: previews what would be created.
4. `terraform apply`: builds everything after you confirm.
5. `terraform output`: shows the CloudFront address.

Full steps are in [DEPLOY.md](DEPLOY.md).

## State
- State is a file recording what Terraform built, so it knows what to change or remove.
- It is stored locally as `infra/terraform.tfstate`, with no remote backend.
- It contains secrets such as passwords, so never commit or share it.
- If it is lost, Terraform forgets the resources. It is also tied to one machine.

## Environments
- One environment only. No dev/prod split, no workspaces and no modules.
- Names are fixed (`loan-simulator`).
- Terraform is locked to one AWS account through `allowed_account_ids` in `versions.tf`.

## Glossary
| Term | Meaning |
|---|---|
| Terraform | Tool that builds cloud resources from text files |
| Resource | One thing Terraform creates |
| Data source | Something Terraform looks up but doesn't create |
| Provider | Plugin that lets Terraform talk to a cloud |
| Variable / output | A setting you change / a value shown after apply |
| State | File recording what Terraform built |
| Plan / apply | Preview / build |
| Module | A reusable bundle of resources (none here) |
| EC2 / RDS | Virtual server / managed database |
| VPC / subnet | A private network / a slice of it |
| Security group | A firewall |
| IAM | AWS permissions system |
| SSM Parameter Store | AWS store for settings and secrets |
| CloudFront | AWS front door with HTTPS |
| Elastic IP | A fixed public address |
| user data | Script that runs at first boot |
| tfvars | File holding your own variable values |

## Summary
- Terraform builds the AWS backend in one step and removes it in one step.
- Only CloudFront can reach the server, and only the server can reach the database.
- Secrets are generated by Terraform and kept in SSM.
- State is local and sensitive. Guard it.
- There is a single environment, locked to one AWS account.
