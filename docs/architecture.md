# Architecture

InfraPilot is one FastAPI process, one background thread, and a static dashboard.

## Process shape

```
browser (nginx :3000, static React)
   │  fetch + CORS
   ▼
api (:8000)
   ├── FastAPI routers      /api/config, /api/profiles, /api/groups, /api/jobs
   ├── SQLite (/data)       groups, instances, jobs
   ├── JobRunner            one daemon thread, one FIFO queue
   ├── TerraformRunner      terraform init/apply, state on the data volume
   └── AnsibleRunner        wait for SSH, then ansible-playbook per instance
```

- The database is a single SQLite file on the `data` volume, in WAL mode. There is no migration
  tool: `Base.metadata.create_all` runs at startup, so a schema change means `docker compose down -v`.
- Terraform state lives on the `data` volume at
  `/data/tfstate/groups/<group_id>/terraform.tfstate`. The backend block is `local` with no path;
  the path is passed with `-backend-config` on every `init`.
- Terraform runs from the image's `terraform/root`, not a per-run copy. Each group keeps its `init`
  metadata in `tfdata/` next to its state file, and providers download once into the shared
  `/data/tfstate/tf-plugins` cache.
- The browser talks to the api directly. `WEB_ORIGIN` is the only allowed CORS origin, and
  `VITE_API_URL` is baked into the dashboard at build time.

## A provision run

1. `POST /api/groups` validates the request (allowlist, counts, volume, CIDR, JSON Schema per
   profile, and that each selected profile's port has a matching inbound rule — a 422 if not),
   writes the group, its instance rows and a `queued` job, and enqueues `provision_group`.
2. The runner picks the job up. The job log is one text column, appended line by line.
3. Terraform: `init`, then `apply -auto-approve`. Apply plans internally and prints that plan into
   the log before applying, so you still see what is about to happen; there is no separate saved
   plan because nothing reviews one.
4. The app reads `instance_ids`, `private_ips` and `public_ips` from Terraform's outputs and stores
   them on the instance rows.
5. It waits (bounded) for SSH to accept the key on every instance with a public IP.
6. One `ansible-playbook` per instance, with a single-host inventory, the mounted key, and the
   group's profiles as extra vars.
7. Results are written onto each instance row (`last_status`, `last_exit_code`, `last_output`,
   `last_reason`). Only the latest result is kept.

Failures:

- **Terraform fails** → the job fails, the group becomes `failed`, later steps are skipped.
- **Ansible fails** → the job fails, but the group stays `active` so it can be re-run or destroyed.
- **A restart interrupts a job** → at startup, any `queued`/`running` job is marked failed with
  "interrupted by restart"; the group's status follows the job type.

## Re-run, refresh, destroy

- **Re-run** applies the stored profiles again, with no Terraform step. Ansible modules converge, so
  this is idempotent.
- **Refresh** calls EC2, updates instance state and public IPs, and creates no job.
- **Destroy** requires the group name as a confirmation token, then plans and applies a destroy.
  It removes the instances and the security group and leaves the state file so the group stays in
  history. A failed destroy restores the group to `active`.

Concurrency: one job runs at a time globally, and a group with an active job returns **409** with
that job's id, which the UI links to.

## Profiles

The catalog lives in `backend/app/services/profiles.py`. Each entry has a name and a JSON Schema; a
profile that listens declares a `listen_port` property there, which is also the port the API checks
against the inbound rules. The dashboard renders the form from that schema, so adding a profile needs
no frontend change.

Ansible's rule applies: **exit 0 is success, anything else is failure.**

Adding a profile is three edits:

1. `ansible/roles/<name>/` with `tasks/main.yml` and prefixed defaults (`<name>_*`).
2. A dispatch block in `ansible/site.yml` mapping the API's parameter names to those variables.
3. An entry in `PROFILES` with a matching schema, and a `listen_port` property if the role serves on
   a port.

## Why it is this small

An earlier design had Celery, Redis, Postgres, SSE and Puppet. Each was removed for a reason that
still holds; see [decisions.md](decisions.md).
