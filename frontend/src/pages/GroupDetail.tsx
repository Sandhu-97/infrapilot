import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import StatusPill from "../components/StatusPill";
import {
  ApiError,
  destroyGroup,
  getGroup,
  refreshGroup,
  rerunGroup,
  type GroupDetail as GroupDetailType,
} from "../lib/api";
import { formatWhen } from "../lib/format";

export default function GroupDetail() {
  const { id = "" } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [group, setGroup] = useState<GroupDetailType | null>(null);
  const [failed, setFailed] = useState(false);
  const [error, setError] = useState<{ message: string; jobId?: string } | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [typedName, setTypedName] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getGroup(id)
      .then(setGroup)
      .catch(() => setFailed(true));
  }, [id]);

  async function act(action: () => Promise<{ job_id: string }>) {
    setBusy(true);
    setError(null);
    try {
      const { job_id } = await action();
      navigate(`/jobs/${job_id}`);
    } catch (caught) {
      const apiError = caught as ApiError;
      setError({ message: apiError.message, jobId: apiError.jobId });
    } finally {
      setBusy(false);
    }
  }

  async function onRefresh() {
    setBusy(true);
    setError(null);
    try {
      setGroup(await refreshGroup(id));
    } catch (caught) {
      setError({ message: (caught as ApiError).message });
    } finally {
      setBusy(false);
    }
  }

  if (failed) {
    return (
      <div className="page">
        <div className="alert" role="alert">
          Could not load this group.
        </div>
        <p>
          <Link className="backlink" to="/">
            ← Back to dashboard
          </Link>
        </p>
      </div>
    );
  }

  if (group === null) {
    return (
      <div className="page">
        <p className="muted">Loading group…</p>
        <div className="panel stack" aria-hidden="true">
          <div className="skeleton skeleton--wide" />
          <div className="skeleton" />
          <div className="skeleton skeleton--wide" />
        </div>
      </div>
    );
  }

  const profiles = Object.keys(group.profiles);

  return (
    <div className="page">
      <div>
        <Link className="backlink" to="/">
          ← Back to dashboard
        </Link>
      </div>

      <header className="page-head">
        <div className="page-head__title">
          <p className="eyebrow">Group</p>
          <div className="row">
            <h1>{group.name}</h1>
            <StatusPill status={group.status} />
          </div>
          <p className="muted">
            {group.instance_count} {group.instance_count === 1 ? "instance" : "instances"} in{" "}
            {group.instance_type}
            {group.latest_job_id ? (
              <>
                {" · "}
                <Link to={`/jobs/${group.latest_job_id}`}>Job</Link>
              </>
            ) : null}
          </p>
        </div>
        <div className="page-head__actions">
          <button type="button" className="btn btn--secondary" onClick={onRefresh} disabled={busy}>
            Refresh
          </button>
          <button
            type="button"
            className="btn btn--secondary"
            onClick={() => act(() => rerunGroup(id))}
            disabled={busy}
          >
            Re-run Ansible
          </button>
          <button
            type="button"
            className="btn btn--danger"
            onClick={() => setConfirming(true)}
            disabled={busy}
          >
            Destroy
          </button>
        </div>
      </header>

      {error ? (
        <div className="alert" role="alert">
          <span>{error.message}</span>
          {error.jobId ? <Link to={`/jobs/${error.jobId}`}>active job</Link> : null}
        </div>
      ) : null}

      <dl className="meta">
        <div className="meta__item">
          <dt className="meta__label">Instance type</dt>
          <dd className="meta__value mono">{group.instance_type}</dd>
        </div>
        <div className="meta__item">
          <dt className="meta__label">Volume</dt>
          <dd className="meta__value">{group.volume_gb} GB gp3</dd>
        </div>
        <div className="meta__item">
          <dt className="meta__label">Open ports</dt>
          <dd className="meta__value mono">
            {group.inbound_rules.map((rule) => rule.port).join(", ") || "none"}
          </dd>
        </div>
        <div className="meta__item">
          <dt className="meta__label">Profiles</dt>
          <dd className="meta__value">{profiles.length ? profiles.join(", ") : "none"}</dd>
        </div>
        <div className="meta__item">
          <dt className="meta__label">Created</dt>
          <dd className="meta__value">{formatWhen(group.created_at)}</dd>
        </div>
      </dl>

      <section className="section">
        <div className="section__head">
          <h2>Instances</h2>
          <p className="faint">Last configured result is kept per server</p>
        </div>
        <div className="table-wrap">
          <table className="table table--stack">
            <thead>
              <tr>
                <th scope="col">Instance</th>
                <th scope="col">State</th>
                <th scope="col">Public IP</th>
                <th scope="col">Last run</th>
              </tr>
            </thead>
            <tbody>
              {group.instances.map((instance) => (
                <tr key={instance.id}>
                  <td data-label="Instance" className="num">
                    {instance.ordinal}
                  </td>
                  <td data-label="State">
                    <StatusPill status={instance.state} />
                  </td>
                  <td data-label="Public IP" className="cell-mono">
                    {instance.public_ip ?? "—"}
                  </td>
                  <td data-label="Last run">
                    {instance.last_result ? (
                      <div className="stack">
                        <div className="row">
                          <StatusPill status={instance.last_result.status} />
                          {instance.last_result.exit_code !== null ? (
                            <span className="faint mono">
                              exit {instance.last_result.exit_code}
                            </span>
                          ) : null}
                        </div>
                        {instance.last_result.reason ? (
                          <p className="field__error">{instance.last_result.reason}</p>
                        ) : null}
                        {instance.last_result.output ? (
                          <details>
                            <summary>Output</summary>
                            <pre className="log log--inline">{instance.last_result.output}</pre>
                          </details>
                        ) : null}
                      </div>
                    ) : (
                      <span className="faint">not run</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {confirming ? (
        <section className="danger" aria-label="Destroy group">
          <p className="danger__title">Destroy group</p>
          <p className="muted">
            This plans and applies a destroy for every instance and the security group. Type{" "}
            <span className="mono">{group.name}</span> to confirm.
          </p>
          <div className="field">
            <label htmlFor="confirm-name">Type the group name to confirm</label>
            <input
              id="confirm-name"
              className="input"
              value={typedName}
              onChange={(event) => setTypedName(event.target.value)}
            />
          </div>
          <div className="form-actions">
            <button
              type="button"
              className="btn btn--danger-solid"
              disabled={busy}
              onClick={() => act(() => destroyGroup(id, typedName))}
            >
              Destroy group
            </button>
            <button type="button" className="btn btn--ghost" onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </div>
        </section>
      ) : null}
    </div>
  );
}
