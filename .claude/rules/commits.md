# Commit rules

## When to commit
- Commit once at the end of each phase (P1 to P6), after all tests pass.
- Commit at other times only when I ask.
- Never commit code that fails tests or leaves the app broken.
- Never push to a remote unless I ask.

## Branches
- Create a new branch before committing. Never commit directly to `main`.
- Name it after the work, for example `p1-calc-engine` or `docs-readme`.

## What to include
- Make each commit one logical change. Do not mix unrelated changes.
- Stage specific files by name. Do not use `git add .` or `git add -A`.
- Before committing, run `git status` and `git diff --staged`, and check that nothing unexpected is staged.
- Never commit secrets, `.env` files, `.venv/`, `terraform.tfstate`, `*.tfvars` with real values, or real data.
- Never commit CSV files outside `samples/`.

## Commit message
- Write the first line in the imperative mood, at most 72 characters, for example `Add loan calculation engine`.
- Use a prefix: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:` or `infra:`.
- Add a short body only when the reason for the change is not obvious.
- Mention the phase when relevant, for example `feat(P1): add loan calculation engine`.

## Safety
- Never use `--no-verify`, `--force` or `git reset --hard` unless I explicitly ask.
- Never amend or rewrite commits that were already pushed.
- If a commit fails because of a hook or a test, fix the cause and make a new commit.
- Never run `terraform plan`, `apply` or `destroy` or any AWS command as part of a commit.

## After committing
- Show the commit hash and message.
- Summarize in one or two sentences what the commit contains.
