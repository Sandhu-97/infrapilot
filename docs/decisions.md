# Decisions

Why InfraPilot looks the way it does. Each entry is a choice that was made deliberately and is still
in force.

## Runtime

- **One process, one thread.** Jobs need "background work with recorded progress", not a broker. The
  runner is a dict of task functions, one FIFO queue and one daemon thread. No Celery, no Redis, no
  worker image.
- **SQLite instead of Postgres.** A single file on a volume is enough for one user. `docker compose
  down -v` is the reset button and the only copy of the data.
- **No migration tool.** Tables are created at startup. A schema change therefore requires
  `docker compose down -v`; there is no upgrade path, and that is accepted.
- **Polling instead of SSE.** The job log is one `jobs.log` text column. The job page polls
  `GET /api/jobs/{id}` every two seconds and stops on a terminal status.
- **No refresh and no job list.** EC2 state is read only by Terraform, and a job page is reached
  from its group; there is no separate audit screen.
- **Static React instead of Next.js.** Every page was a client component, so Next only supplied
  routing and a Node server for five static pages. Vite builds a static bundle that nginx serves
  with a SPA fallback; Node exists only at build time.

## Provisioning

- **Terraform applies directly.** `apply -auto-approve` with a variables file; destroy is
  `apply -destroy -auto-approve`. Terraform always plans internally and prints that plan into the
  job log, so the earlier `plan -out` step was removed: a saved plan only means something when a
  human reads and approves it, and this app is unattended.
- **State on the data volume, configured at init.** The backend block is `local` with no path; the
  path arrives via `-backend-config`, so `docker compose down -v` takes the state with it. There is
  no bucket and no S3 permission, and the only setup left is credentials, a VPC, a subnet and a key
  pair. The accepted cost: wiping the volume while instances run leaves them to be terminated in the
  console.
- **One working directory, per-group data dirs.** Every group runs Terraform from the image's
  single `terraform` configuration. Each group's `TF_DATA_DIR` and tfvars file live next to its
  state file. `TF_PLUGIN_CACHE_DIR` is shared, so the provider downloads once and nothing is copied
  into `/tmp`.
  `init` still runs per group because the backend path is per group; it is now cheap.
- **No startup job recovery.** A container restart can leave a job queued or running; this one-time
  demo accepts manual cleanup instead of reconciling interrupted jobs.
- **A hardcoded instance allowlist** (`t3.micro`, `t3.small`), 1–5 instances, 8–16 GB volumes. There
  is no free-tier-eligibility API and no `ce:GetCostAndUsage`; spend is bounded by the credit balance
  and by running one group at a time.
- **Intake never calls AWS.** Creating a group only writes rows and enqueues work; a test proves the
  endpoint does not touch EC2.

## Configuration and transport

- **Ansible over SSH instead of Puppet.** Puppet is pull-based and needs a Puppet Server for a
  handful of instances. Ansible pushes from the api container, so there is no server, no autosign,
  no agent TLS, no facts file. The full Puppet implementation is in the baseline commit history.
- **Exit codes:** Ansible's 0 is the only success. Puppet treated 0 and 2 as success; that rule was
  inverted with the migration.
- **One `ansible-playbook` per group**, using one temporary inventory for its instances. The combined
  output is kept in the job log; the job fails if any host fails.
- **SSH on 22, opened by the user's inbound rules.** The form seeds 22 and 80. Host keys are not
  verified: instances are ephemeral, and disabling verification is the accepted trade-off for
  automation without a known_hosts lifecycle.
- **Key material**: an existing EC2 key pair, private key mounted read-only. No Parameter Store, no
  instance profile, no user_data, no IAM role on the instances.

## Domain rules

- **A group name is required, unique, and is the destroy confirmation token.**
- **Inbound rules are independent of profiles.** The form seeds SSH (22) and HTTP (80), but users
  control the rules separately; selecting nginx does not require port 80 to be open. nginx uses the
  package's default site on port 80.
- **Profiles are fixed at creation.** A different set means a new group.
- **Failure semantics:** a Terraform failure fails the group; an Ansible failure keeps it `active`,
  with the combined result in the job log, so it can be re-run or destroyed.
- **Concurrency:** one job globally, one per group; a busy group returns 409 with the active job id.
- **Destroy leaves the state file** so the group stays on the dashboard.

## Open

- **Real-AWS verification is the one unfinished item.** Nothing in this repository has run against a
  real account or a real machine: the SSH/Ansible path is proven only by unit tests, not by an
  actual provision. Closing it needs `KEY_PAIR_NAME`, a private key readable at `SSH_PRIVATE_KEY`,
  real `VPC_ID` and `SUBNET_ID`, and one consistent region. Then: create a two-instance
  `t3.micro` group with nginx, confirm both instances serve on the chosen port and report success;
  create with all three profiles; confirm 422s for a disallowed type, too many instances and a
  malformed rule; force a Terraform failure and verify the group fails at that step; confirm a
  second action returns 409; destroy and confirm the instances and security group are gone. Stop or
  destroy everything afterwards.
