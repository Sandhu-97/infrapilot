# InfraPilot — Execution Plan and Tickets

Source spec: `InfraPilot_Implementation_Plan.md` (intentionally unchanged; where the spec's wording conflicts with a decision below, the ticket wins).

Created: 2026-11-17

## Decisions encoded in these tickets

- Cost: instance types are a hardcoded allowlist (`t3.micro`, `t3.small`). There is no free-tier-eligibility API and no `ce:GetCostAndUsage`. No cost estimate in the UI. Spend is bounded by the $30 credit balance and one group at a time.
- Apply policy: no ticket before 13 creates real AWS resources. Provision/destroy pipelines are proven against recorded Terraform output and a faked Ansible runner.
- Terraform state: the backend block holds no bucket; bucket and region arrive via `-backend-config` at init.
- Names: group name is required, unique, and is the destroy confirmation token.
- Configuration: Ansible roles applied from the api container over SSH, one `ansible-playbook` per instance; exit 0 is the only success (Ansible's 2 means failure, the inverse of Puppet).
- Transport: SSH on 22, opened by the user's inbound rules (the form seeds 22 and 80); host keys are not verified.
- Key material: an existing EC2 key pair; the private key is mounted read-only into the api container. No Parameter Store secret, no instance profile, no user_data.
- Plumbing: tables are created at api startup (no migration tool — schema changes mean `docker compose down -v`); jobs run one at a time on an in-process thread (ticket 14 replaced the original Celery/Redis worker); the browser is a Vite-built React SPA that talks to the API directly via `VITE_API_URL`, with a CORS allowlist.
- Logs: one `jobs.log` text column appended to line by line; the job page polls `GET /api/jobs/{id}` every two seconds and stops on a terminal status.
- Ports: creating a group whose selected profile port has no matching inbound rule is a 422, not a warning.

## Execution order and frontier

Frontier (start now): **none**. Done: **01–12, 14–18**. Remaining: **13** (needs your AWS account, a key pair and real SSH reachability).

```
01 ──┬─ 03 ─ 04 ─┬─ 05 ─ 08 ─┬─ 09
     └─ 07 ──────┘           └─ 10
                                                    12 ─ 13
04 ────────────────────────── 11
06 (any time; needed for 13)
02 (any time)
```

Work one ticket per session. Do not start a ticket whose blockers are unfinished.

---

# 01: Walking skeleton

**What to build:** From a clean checkout, `docker compose up` brings up the whole stack — web, api, worker, postgres, redis — the schema is at head, and the dashboard renders an empty state that came from the API rather than from hardcoded markup.

**Blocked by:** None (can start immediately).

**Status:** done — verified 2026-11-17 (stack built and ran; containers stopped afterwards, volume kept)

- [x] Five services come up; the web port serves a page and the API answers `GET /api/health` without any AWS call
- [x] Both api and worker bring the database schema to head on startup, idempotently and without racing each other into an error
- [x] Restarting any container preserves all rows
- [x] `GET /api/config` returns region, allowed types, size range and volume range, sourced from environment settings
- [x] The browser reaches the API cross-origin: CORS allows the web origin, and the API base URL is configurable
- [x] The dashboard's empty state (no groups, call to action to create one) is rendered from API data
- [x] `.env` is ignored and no secret is committed; `.env.example` lists every setting with a one-line comment

---

# 02: AWS and Puppet Server runbook

**What to build:** A reader with a fresh AWS account can follow one document and finish with every value the app needs plus a reachable Puppet Server — no app code involved.

**Blocked by:** None (can start immediately).

**Status:** done — written 2026-11-17 (`docs/aws-setup.md`); account-specific values left as placeholders for you to fill

- [x] S3 state bucket with versioning, and the exact permission set for the app identity (EC2 describe/instance/security-group/tag, `iam:PassRole` on the workload profile, SSM send-command and invocation reads, instance information, state-bucket read/write)
- [x] Workload instance profile role: SSM core plus read on the single parameter, created once by hand
- [x] Puppet Core developer tier: accepting the EULA, obtaining the key, storing it as one SecureString, and documenting the exact non-interactive mechanism the bootstrap uses to accept the EULA and authenticate the install
- [x] Puppet Server launch: t3.small, Ubuntu 24.04, target VPC/subnet, small heap, port 8140 open only inside the VPC, `puppet/environment` copied into the production environment, autosign enabled for `*.infrapilot.local`
- [x] The server's private DNS name is recorded as the value the app will use (not its IP), with a note on why
- [x] Manual start/stop is documented, including that Puppet runs fail while the server is down
- [x] Cost notes reflect reality: $30 of credits on the Free plan, public IPv4 is billed, there is no free-tier-eligibility API, and the console cost of leaving instances running
- [x] Every value the app reads is enumerated, matching `.env.example`
- [x] The manual `puppetserver ca clean` command is documented

---

# 03: Profile catalog and schema-driven form

**What to build:** The profile picker on the create form is generated from the API catalog, so a profile added later needs no frontend change — and its parameters are the same ones Puppet exposes.

**Blocked by:** 01.

**Status:** done — verified 2026-11-17 (catalog API tests + 5 RTL form tests)

- [x] `GET /api/profiles` returns exactly nginx, python, java and docker, each with a JSON Schema and a default port
- [x] Each schema exposes precisely the parameters the Puppet classes manage: nginx listen port and server name; python version and pip packages; java JDK version; docker channel and default-user group membership
- [x] The form builds its inputs from the schema rather than from per-profile hardcoded fields
- [x] Selecting a profile shows its default port as the inbound-rule hint
- [x] An unknown profile, or parameters failing the schema, is rejected with 422 naming the offending field, and the form shows that error next to the field

---

# 04: Group intake without AWS

**What to build:** A user names a group, picks instances and profiles, submits once, and lands on a group view showing the instances queued for provisioning — with every guardrail enforced and no AWS call made.

**Blocked by:** 03.

**Status:** done — verified 2026-11-17 (backend intake tests + live compose smoke run)

- [x] Group name is required and unique; a duplicate is rejected with 422 naming the field
- [x] t3.medium, 0 or 6 instances, 7 or 17 GB, a malformed CIDR or port, an unknown profile, or schema-invalid parameters each return 422 naming the field
- [x] A selected profile whose effective port has no matching inbound rule is rejected with 422 pointing at the rule rows
- [x] A successful create persists the group in `provisioning`, one row per instance, and a queued provision job identified in the response
- [x] Any second mutating request on a group with a queued or running job returns 409 carrying the active job id
- [x] The dashboard lists groups with status and instance counts; the group view shows the instance table and links to its job; explicit back links exist
- [x] A test asserts no AWS client call is made during intake or listing

---

# 05: Live job view — log streaming superseded by 16 (now a polled text column)

**What to build:** Submitting a group gives a job page that streams ordered steps and logs as they are written, survives a reload mid-run without repeating or losing lines, and remains readable after the job ends.

**Blocked by:** 04.

**Status:** done — verified 2026-11-17 (SSE tests incl. Last-Event-ID resume; live compose smoke run saw ids 1-7 then stream close)

- [x] Jobs, step records and log rows are persisted; each log row carries a monotonic id
- [x] `GET /api/jobs/{id}/events` streams log lines with the log id as the SSE event id
- [x] Reconnecting with `Last-Event-ID` returns only newer rows, so a reload never duplicates lines and never drops them
- [x] The stream closes when the job reaches a final status; a completed job's page replays the full log once
- [x] A fake pipeline, driven from the API with no AWS, writes multiple steps and dozens of log lines so the whole path is demoable
- [x] Job detail shows ordered steps with status plus the live log; history lists jobs and links into them; explicit back links exist

---

# 06: Puppet profile code — superseded by 15 (archived under .scratch/infrapilot/retired/puppet)

**What to build:** A node that receives a profiles fact is configured with exactly those profiles, and a node with no fact converges to no changes — with the profile parameters matching the API schemas one for one.

**Blocked by:** None (can start immediately).

**Status:** done — verified 2026-11-17 (19 rspec examples, environment checks, parser validate)

- [x] `site.pp` reads the profiles from the fact `infrapilot.profiles` and declares each named profile class with its parameters
- [x] Fact file location and shape are documented identically to what the Terraform bootstrap writes: `facts.d/infrapilot.json` containing `{"infrapilot": {"profiles": {...}}}`
- [x] Nginx, Python, Java and Docker classes install their software, manage their services where they have one, and expose only the parameters the API schemas expose
- [x] `puppet parser validate` passes on every manifest
- [x] A node with an empty or missing fact applies a catalog with no changes and no errors
- [x] Autosign example contains only the `*.infrapilot.local` pattern

---

# 07: Terraform module and root

**What to build:** One module call turns a validated group into a security group plus N tagged Ubuntu instances carrying the profiles fact — provable with `validate` and a real plan, and with no resources created.

**Blocked by:** 01.

**Status:** done — verified 2026-11-17 (validate, 5 terraform test runs with a mocked provider, static scans proven against a planted violation)

- [x] `terraform validate` passes in the root
- [x] A plan for two instances shows exactly one security group and two instances — no NAT gateway, Elastic IP, IAM resource or load balancer
- [x] A type other than `t3.micro` or `t3.small`, a count outside 1–5, or a volume outside 8–16 fails validation
- [x] Instances get their instance profile, tags carrying group id and certname, and the certname follows `<group_id_first_8_hex>-<n>.infrapilot.local`
- [x] The bootstrap writes the profiles fact at the documented path, sets `server` from the private DNS name setting, and leaves the Puppet service disabled and stopped
- [x] The API key never appears in variables, user_data, outputs or state; where it is needed for the install it is read at boot from Parameter Store by the instance role
- [x] The tracked backend configuration contains no bucket name; bucket and region are supplied at init

---

# 08: Provision pipeline

**What to build:** A queued provision job runs Terraform through a saved plan and then Puppet on every instance, recording per-instance results — proven against recorded Terraform output and a mocked SSM, with no AWS resources created.

**Blocked by:** 05, 07.

**Status:** done — verified 2026-11-17 (pipeline tests with a faked Terraform and SSM; runner tests; live compose run failed cleanly at terraform init on the empty state bucket)

- [x] The Terraform runner uses a per-job working directory, initializes the backend with bucket and region supplied at init, writes a plan to a saved file, logs the plan text, and applies only that saved plan
- [x] The same runner supports the destroy plan/apply flow
- [x] Every pipeline action writes timestamped step records and log lines that the job view streams
- [x] Provision waits, within a bounded timeout, for instances to be running and SSM-reachable, then dispatches `puppet agent -t` to all instances in parallel
- [x] Each instance stores its exit code and output; a run is successful only at exit 0 or 2; the job succeeds only if Terraform succeeded and every run did
- [x] A failure in any step ends the job failed, names the failing step, and does not run later steps
- [x] The key is redacted if it appears in command output
- [x] Tests drive the pipeline with recorded terraform output and a mocked SSM and assert no AWS client call is made

---

# 09: Re-run Puppet

**What to build:** A failed group can be retried from the group view and every instance gets a fresh result, including the ones that were stopped or unreachable.

**Blocked by:** 08.

**Status:** done — verified 2026-11-17 (rerun pipeline tests, SSM exit-code/reason tests, 8 group-view RTL tests)

- [x] Re-run enqueues a rerun job and dispatches to every instance in the group, in parallel, with a bounded wait
- [x] Exit 0 and 2 record success with the exit code and output; any other exit, and a stopped or unreachable instance, record failure with the reason
- [x] Every instance gets a new result on each re-run; earlier results are retained, and the group view shows the latest
- [x] A failed re-run leaves the group `active` with failed results; no instance is removed
- [x] Re-run on a busy group returns 409 with the active job id
- [x] The group view exposes the action and links to the resulting job

---

# 10: Destroy

**What to build:** A group can be torn down only by someone who types its name, and afterwards it stays in history with its jobs and logs readable.

**Blocked by:** 08.

**Status:** done — verified 2026-11-17 (API and pipeline tests; the "gone from EC2" box needs ticket 13)

- [x] Destroy requires a body that exactly matches the group name; anything else is rejected without touching Terraform
- [x] Destroy plans, logs the plan, applies the saved plan, and moves the group through `destroying` to `destroyed`
- [ ] Instances and the security group are gone after a successful destroy; the S3 state object is left in place — state retention verified; actual disappearance is AWS-observable and belongs to 13
- [x] A failed destroy leaves the job failed and the group destroyable again
- [x] The destroyed group and all its jobs and logs remain visible in history
- [x] Destroy on a busy group returns 409 with the active job id

---

# 11: Refresh from EC2

**What to build:** After stopping or starting instances in the console, one click makes the group view show current states and public IPs without creating a job.

**Blocked by:** 04.

**Status:** done — verified 2026-11-17 (refresh API tests + group-view RTL test)

- [x] Refresh synchronously re-reads instance state and public IPs from EC2 and updates the stored rows
- [x] No job is created and nothing is written to the job log by a refresh
- [x] Refresh works while a job is running on the group
- [x] An instance that no longer exists shows a clear terminated/unknown state instead of erroring the page
- [x] The group view exposes the action and reflects the new data immediately

---

# 12: Cleanup and README

**What to build:** A newcomer can read one page and go from clone to a destroyed test group, and the repository contains no leftovers or hardcoded cloud identifiers.

**Blocked by:** 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11.

**Status:** done — verified 2026-11-17 (`README.md`, `docs/aws-setup.md`, placeholder scan)

- [x] Placeholder responses, stub endpoints and unused scaffolding from the skeleton are gone
- [x] README covers prerequisites, setup order (runbook first), how to run, starting and stopping the Puppet Server, the warning that instances must be stopped by hand, the manual certificate cleanup command, why Puppet runs only when triggered, and how to add a profile (class plus schema)
- [x] A search of tracked files finds no hardcoded region, account id, resource id or secret; every setting lives in `.env.example` — the one region value left is the documented default in `.env.example`, overridden per runbook
- [x] Every setting in `.env.example` is actually read by the code, and every setting the code reads is documented

---

# 13: Real-AWS verification

**What to build:** The full path proven once against real AWS on a two-instance t3.micro group, with every resource stopped or destroyed afterwards.

**Blocked by:** 12.

**Status:** ready-for-agent

- [ ] Puppet Server started by hand; a test node enrols successfully
- [ ] `terraform validate`, `puppet parser validate`, and the backend and frontend type and lint checks pass; pre-existing issues are reported separately rather than fixed silently
- [ ] Create with Nginx on a custom port: job succeeds, both instances serve on that port, both show success
- [ ] Create with Python, Java and Docker together: all installed on every instance, results succeeded
- [ ] t3.medium and six instances are rejected with 422 naming the field; a malformed inbound rule is rejected with 422
- [ ] A forced Terraform failure ends the job at the Terraform step; destroy removes the partial resources
- [ ] With the Puppet Server stopped, instances exist and runs show failed with the agent's error text; the group stays `active`
- [ ] Starting the server and re-running Puppet updates every result to success
- [ ] Editing a Puppet-managed file on an instance persists; Re-run Puppet restores it (checked immediately, no long wait)
- [ ] A second action during a running job returns 409 with a link to the active job
- [ ] Stop and start instances in the console, then Refresh: states and IPs update
- [ ] Restarting all containers preserves groups, jobs and logs, and S3 state is unchanged
- [ ] Destroy with the wrong typed name is rejected; with the right name it removes instances and the security group and leaves the group in history
- [ ] No AWS resource from the test is left running at the end, including the Puppet Server
- [ ] Everything not verified, and why, is written down

---

# 15: Replace Puppet with Ansible over SSH

**What to build:** The same product — create a group, converge the chosen profiles, watch per-instance results — with no Puppet Server, no agent, no certificates, no Parameter Store secret and no SSM. The api container runs `ansible-playbook` once per instance over SSH, and exit 0 is the only success.

**Blocked by:** 14.

**Status:** done — verified 2026-11-18 (68 backend tests, 24 frontend tests, ansible-lint at the production profile, a real nginx converge, 4 Terraform plan tests, static scans)

- [x] `ansible/site.yml` and four roles (`nginx`, `python`, `java`, `docker`) expose the same parameter names as the JSON Schema catalog
- [x] Roles pass `ansible-lint` at the `production` profile, and the nginx role is proven by a real converge in a disposable container that asserts the rendered listen port and server name
- [x] `AnsibleRunner` runs one playbook per instance, so each instance owns its exit code and output; exit 0 succeeds and everything else fails, including exit 2
- [x] An instance with no public IP fails with a reason instead of raising; an unreachable host records "host unreachable over SSH"
- [x] Readiness is an SSH retry loop with a bounded timeout, and its failure becomes a failed step
- [x] Terraform creates no IAM and no user_data, and `key_pair_name` is required
- [x] The create form seeds `22/tcp` and `80/tcp`, so a new group is reachable
- [x] Docs and `.env.example` no longer mention Puppet, SSM, Parameter Store or certificates

---

# 16: One container, one database file, one log column

**What to build:** The same behaviour with less plumbing: SQLite on a volume instead of a Postgres container, and a single `jobs.log` text column polled every two seconds instead of `job_steps` + `job_logs` + an SSE endpoint.

**Blocked by:** 15.

**Status:** done — verified 2026-11-18 (67 backend tests, 24 frontend tests, typecheck, two-service compose run)

- [x] Compose runs two services (api, web) with a `data` volume for the SQLite file
- [x] `job_steps` and `job_logs` are gone; a migration adds `jobs.log` and drops both tables
- [x] Pipelines write `terraform init: succeeded`, `terraform plan: succeeded` / `failed`, `wait for SSH: …`, `ansible: …` and per-instance results into the log
- [x] `GET /api/jobs/{id}` returns the log and no steps; the SSE endpoint and its `Last-Event-ID` replay are deleted
- [x] The job page polls every two seconds while the job is queued or running, renders the log in a `<pre>`, and stops on a terminal status
- [x] SQLite runs in WAL mode with a busy timeout, so the API and the runner thread can both write

---

# 17: Delete certname, fold results into instances, drop Alembic

**What to build:** Three pure deletions. `certname` goes (a Puppet leftover nothing reads), `run_results` becomes four columns on `instances` (only the latest result is ever shown), and Alembic is replaced by `create_all` at startup.

**Blocked by:** 16.

**Status:** done — verified 2026-11-21 (65 backend tests, 24 frontend tests, typecheck, 4 Terraform plan tests, live run on a fresh volume)

- [x] No `certname` anywhere: not in the model, the API payload, the Terraform locals/tags/outputs or the instance table
- [x] The job log names results by `instance <ordinal>` instead of a certname
- [x] `run_results` is gone; `instances` carries `last_status`, `last_exit_code`, `last_output`, `last_reason`, and `last_result` in the API keeps its shape
- [x] `alembic/`, `alembic.ini`, the migration test and the dependency are deleted; `Base.metadata.create_all` runs in the lifespan and in test setup
- [x] The entrypoint no longer migrates; the Dockerfile no longer copies Alembic
- [x] The README states that schema changes require `docker compose down -v`
- [x] `puppet/` is archived under `.scratch/infrapilot/retired/` (the earlier move had been blocked, so this was corrected)

---

# 18: Replace Next.js with Vite + React Router

**What to build:** The UI is a client-rendered SPA. Next provided routing and a production server for five static pages; Vite + `react-router-dom` provide the same with a static bundle.

**Blocked by:** 17.

**Status:** done — verified 2026-11-21 (24 frontend tests, typecheck, `vite build`, nginx image, live deep-link and CORS checks)

- [x] `app/`, `components/`, `lib/`, `next.config.ts`, `next-env.d.ts` and `vitest.config.ts` are gone; sources live in `src/`
- [x] `index.html` + `src/main.tsx` + `src/App.tsx` define the five routes and a not-found route
- [x] `Link to=`, `useNavigate` and `useParams` replace their Next equivalents; no `"use client"` directives
- [x] `lib/api.ts` reads `import.meta.env.VITE_API_URL`
- [x] Tests run under the same vitest/jsdom setup, wrapping pages in `MemoryRouter`; navigation tests keep the `push` spy via a partial `react-router-dom` mock
- [x] The web image is a two-stage build ending in `nginx:1.27-alpine` with `try_files … /index.html`, so deep links survive a refresh
- [x] Compose passes `VITE_API_URL` as a build arg, maps `3000:80`, and drops the runtime env block
- [x] Runtime dependencies report zero advisories (`npm audit --omit=dev`); dev-only vite/esbuild advisories remain
- [x] Stale copy fixed: "Re-run Ansible", and the empty state no longer mentions Puppet

---

# 14: Replace the broker with an in-process runner

**What to build:** Exactly the same behaviour — submit a job, watch it, see results — with one fewer moving part: no Redis, no Celery, no worker container. A single background thread inside the api consumes submissions and calls the pipelines directly, and any job left `queued` or `running` by a restart is closed out honestly instead of hanging forever.

**Blocked by:** 12.

**Status:** done — verified 2026-11-17 (7 runner/sweep tests, 66 backend tests total; live compose run on three services created a group and streamed its job)

- [x] Jobs are executed one at a time by a background thread in the api process, submitted through the same `enqueue` seam the endpoints already use
- [x] A task that raises does not kill the runner or block later jobs; its job is marked failed with the error and its group status follows the same rules as a normal failure
- [x] On startup, jobs left `queued` or `running` are marked failed with an "interrupted by restart" log line, and their groups return to a sensible status (`failed` for an interrupted provision, `active` for rerun and destroy)
- [x] A finished job is untouched by the startup sweep
- [x] Redis and Celery are gone from the code, `pyproject.toml` and `docker-compose.yml`; the worker service no longer exists
- [x] The whole suite still passes, and a live compose run still creates a group and streams its job
