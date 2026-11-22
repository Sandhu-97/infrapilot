# InfraPilot

A local dashboard that provisions a group of EC2 instances with Terraform, converges the chosen
profiles onto them with Ansible over SSH, and shows group-level results and live job logs.

One form creates 1–5 identical instances. The app stores the profile choice on the group, then runs
one `ansible-playbook` against all instances and keeps the combined output in the job log.

## What it does

- **Terraform**: applies with `-auto-approve`; the plan it is about to execute appears in the job log.
- **Ansible**: one playbook handles the four profiles (`nginx`, `python`, `java`, `docker`).
  Parameters are validated per profile against JSON Schema and passed as extra vars.
- **Ansible results**: one group-level success/failure and combined output, plus a re-run action.
- **Destroy**: typed group-name confirmation, then `terraform apply -destroy`.
- **Refresh**: re-reads instance state and public IPs from EC2 without creating a job.

## What it does not do

- Change profiles after creation, or start/stop instances.
- Manage a server — there isn't one; Ansible runs from the api container.
- Verify SSH host keys. Instances are ephemeral and `StrictHostKeyChecking` is disabled, so there
  is no MITM protection.
- Report drift; nothing re-converges between app-triggered runs.
- Estimate cost. Instances, EBS and public IPv4 are billed on your account.

## Prerequisites

- Docker with Compose.
- An AWS account with credits, an existing VPC and subnet, and an EC2 key pair.
- Port 22 reachable on the instances (the form seeds `22/tcp` and `80/tcp` from `0.0.0.0/0`).

## Setup

1. Follow [docs/aws-setup.md](docs/aws-setup.md): it creates the IAM identity and the key pair, and
   lists every value to copy.
2. `cp .env.example .env` and fill in those values.
3. `docker compose up --build`, then open http://localhost:3000.

The api creates its tables on startup. **Schema changes mean wiping the volume:** run
`docker compose down -v` before starting again.

## Commands

```
docker compose up --build     # first run, or after changing code
docker compose up             # later runs
docker compose down           # stops containers, keeps the database volume
docker compose down -v        # also deletes groups, jobs and results
```

```
backend\.venv\Scripts\python.exe -m pytest        # from backend/
npm test                                          # from frontend/
sh ansible/test.sh                                # lint, syntax check, real nginx converge
sh terraform/test.sh                              # init, validate, plan tests
```

## Layout

```
backend/      FastAPI api, in-process job runner, Terraform and Ansible runners, pipelines
frontend/     Vite + React dashboard, built to static files and served by nginx
ansible/      playbook and the four profile roles
terraform/    root (local backend) and the group module
docs/         runbook, architecture, decisions
```

## Documentation

- [Architecture](docs/architecture.md) — how a run works, failure semantics, adding a profile.
- [AWS setup](docs/aws-setup.md) — bucket, IAM, key pair, `.env` mapping, first-run troubleshooting.
- [Decisions](docs/decisions.md) — what was chosen and why, plus the one open item.
