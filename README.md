# InfraPilot

A local dashboard that creates a group of EC2 instances with Terraform and installs software on them
with Ansible over SSH. One form creates 1-5 identical instances and picks which of the seven profiles
to run on all of them.

## What it does

- Terraform creates the instances and the security group, and opens the ports you list.
- Ansible installs the selected profiles on every instance.
- The job log keeps the Terraform plan and the Ansible output.
- A group can be re-run (Ansible only) or destroyed (Terraform destroy).

## Prerequisites

- Docker with Compose.
- An AWS account with an existing VPC, a public subnet and an EC2 key pair.
- Instances, EBS volumes and public IPs are billed to your account.

## Setup

1. Create an IAM user with EC2 permissions and an EC2 key pair in the AWS console.
2. `cp .env.example .env` and fill it in:

   | Key | Value |
   | --- | --- |
   | `AWS_REGION` | Region of the VPC and key pair |
   | `VPC_ID` | Existing VPC |
   | `SUBNET_ID` | A public subnet in that VPC |
   | `KEY_PAIR_NAME` | The key pair |
   | `SSH_PRIVATE_KEY` | Path to the key inside the container, e.g. `/root/.ssh/lab.pem` |
   | `SSH_USER` | `ubuntu` for Ubuntu AMIs |
   | `AWS_DIR` | Host path to your `.aws` directory |
   | `SSH_DIR` | Host path to your `.ssh` directory |

3. `docker compose up --build` starts the api on port 8000.
4. In another terminal: `cd frontend && npm install && npm run dev`, then open
   http://localhost:3000.

The api creates its tables on startup, so a schema change means running `docker compose down -v`
first.

## Commands

```
docker compose up --build     # first run, or after changing code
docker compose up             # later runs
docker compose down           # stops containers, keeps the database volume
docker compose down -v        # also deletes groups, jobs and results
```

```
cd frontend
npm install                   # first run
npm run dev                   # dashboard on http://localhost:3000
```

```
backend\.venv\Scripts\python.exe -m pytest        # from backend/
npm test                                          # from frontend/
```

## Layout

```
backend/      FastAPI api, job runner, Terraform and Ansible runners
frontend/     Vite + React dashboard, run with npm run dev
ansible/      playbook with the seven profiles
terraform/    root configuration
```
