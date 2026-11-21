# InfraPilot

A local dashboard that provisions a group of EC2 instances with Terraform, converges the chosen profiles onto them with Ansible over SSH, and shows per-instance results and live job logs.

One form creates 1–5 identical instances; the app records the profile choice on the group, then runs one `ansible-playbook` per instance and stores each instance's exit code and output.

## What it does and does not do

Does:

- Terraform: plan to a saved file, log the plan, apply only that saved plan.
- Ansible: four roles (`nginx`, `python`, `java`, `docker`), parameters validated per profile against JSON Schema and passed to the playbook as extra vars.
- Per-instance results: exit code and output for every run, plus a re-run action.
- Destroy: typed group name confirmation, then a destroy plan and apply.
- Refresh: re-reads instance state and public IPs from EC2 without creating a job.

Does not:

- Change profiles after creation. A different set means a new group.
- Manage a server. There isn't one — Ansible runs from the api container.
- Start or stop instances. You do that in the console, then press Refresh.
- Verify SSH host keys. Instances are ephemeral, so `StrictHostKeyChecking` is disabled; accept that there is no MITM protection.
- Report drift. Nothing re-converges between app-triggered runs.

## Prerequisites

- Docker with Compose.
- An AWS account on the Free plan, with credits. Instances, EBS and public IPv4 are billed; the UI shows no cost estimate.
- An existing VPC and subnet.
- An EC2 key pair. Its private key must be readable by the api container (mounted from your `.ssh` directory).
- Port 22 reachable on the instances. The create form seeds `22/tcp` and `80/tcp` from `0.0.0.0/0`.

Terraform and Ansible tooling are only needed for their test suites; the app image already contains both.

## Setup order

1. Follow `docs/aws-setup.md` first. It creates the S3 state bucket, the app's IAM identity and the key pair, and tells you every value to copy.
2. `cp .env.example .env` and fill in the values the runbook lists.
3. `docker compose up --build`.
4. Open the dashboard at http://localhost:3000.

The api creates its tables on startup (no migration tool), then starts one background thread that executes jobs one at a time. **Schema changes mean wiping the volume:** `docker compose down -v` before starting again. A job left `queued` or `running` by a restart is marked failed with an "interrupted by restart" log line when the api comes back.

## Running

```
docker compose up --build        # first run, or after changing code
docker compose up                # later runs
docker compose down              # stops containers, keeps the database volume
```

Two services: api and web. The api keeps its SQLite database on the `data` volume, so `docker compose down -v` wipes groups, jobs and results. Terraform state lives in S3, keyed `groups/<group_id>/terraform.tfstate`.

## How a run works

1. Terraform plans and applies from a saved plan in a per-job workspace.
2. The app reads the instance addresses from Terraform's outputs.
3. It waits for SSH to accept the key on every instance, then runs `ansible-playbook` **once per instance**, so each instance gets its own exit code and stdout.
4. Ansible's rule applies: exit 0 is success, anything else is failure. This is the opposite of Puppet, where 2 meant "changes applied".
5. A failed run never removes instances; the group stays `active` and can be re-run or destroyed.

Re-run re-applies the profiles stored on the group, so it is idempotent — Ansible's modules converge rather than reinstall.

## Stopping instances

Nothing stops instances for you, and nothing warns you. Stop or terminate them in the AWS console, then press Refresh so the dashboard reflects reality. Destroy removes the instances and the security group; it leaves the S3 state object in place so the group stays in history.

## Adding a profile

Three edits, no frontend change:

1. Add a role under `ansible/roles/<name>/` with `tasks/main.yml` and prefixed defaults (`<name>_*`).
2. Add a dispatch block to `ansible/site.yml` mapping the API's parameter names to that role's variables.
3. Add an entry to `PROFILES` in `backend/app/services/profiles.py` with a matching JSON Schema and a default port.

## Tests

```
backend\.venv\Scripts\python.exe -m pytest        # from backend/
npm test                                          # from frontend/
sh ansible/test.sh                                # lint, syntax check, real nginx converge
sh terraform/test.sh                              # init, validate, plan tests, static checks
```

Backend tests run against a real migrated SQLite database; Terraform and SSH/Ansible are faked at the process boundary, so no credentials, hosts or resources are needed. `ansible/test.sh` lints at the `production` profile and converges the nginx role inside a disposable `python:3.12-slim` container, asserting the rendered vhost. Terraform runs in `hashicorp/terraform:1.10.5`.

## Layout

```
backend/      FastAPI api, in-process job runner, Terraform and Ansible runners, pipelines
frontend/     Vite + React dashboard
ansible/      playbook and the four profile roles
terraform/    root (partial S3 backend) and the group module
docs/         AWS runbook
```

The previous Puppet implementation is archived under `.scratch/infrapilot/retired/` and is not part of the build.
