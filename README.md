# InfraPilot

A local dashboard that provisions a group of EC2 instances with Terraform, converges the chosen
profiles onto them with Ansible over SSH, and shows group-level results and live job logs.

One form creates 1–5 identical instances. The app stores the profile choice on the group, then runs
one `ansible-playbook` against all instances and keeps the combined output in the job log.

## What it does

- **Terraform**: applies with `-auto-approve`; the plan it is about to execute appears in the job log.
- **Ansible**: one playbook handles the seven profiles (`nginx`, `java`, `docker`, `git`, `node`, `redis`, `postgresql`).
  Parameters are validated per profile and passed as extra vars.
- **Ansible results**: one group-level success/failure and combined output, plus a re-run action.
- **Destroy**: typed group-name confirmation, then `terraform apply -destroy`.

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

1. Create an IAM user with EC2 permissions and an EC2 key pair in the AWS console.
2. `cp .env.example .env` and fill it in:

   | Key | Where it comes from |
   | --- | --- |
   | `AWS_REGION` | Region of the VPC and key pair |
   | `VPC_ID` | Existing VPC |
   | `SUBNET_ID` | A public subnet in that VPC |
   | `KEY_PAIR_NAME` | The key pair |
   | `SSH_PRIVATE_KEY` | Path to the key inside the container, e.g. `/root/.ssh/lab.pem` |
   | `SSH_USER` | `ubuntu` for Ubuntu AMIs |
   | `AWS_DIR` | Host path to your `.aws` directory |
   | `SSH_DIR` | Host path to your `.ssh` directory |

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
```

## Layout

```
backend/      FastAPI api, in-process job runner, Terraform and Ansible runners, pipelines
frontend/     Vite + React dashboard, built to static files and served by nginx
ansible/      playbook with the seven profiles
terraform/    root configuration (local backend)
```
