import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import {
  ApiError,
  destroyGroup,
  getGroup,
  refreshGroup,
  rerunGroup,
  type GroupDetail as GroupDetailType,
} from "../lib/api";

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
      <main>
        <p role="alert">Could not load this group.</p>
        <Link to="/">Back to dashboard</Link>
      </main>
    );
  }

  if (group === null) {
    return (
      <main>
        <p>Loading…</p>
      </main>
    );
  }

  return (
    <main>
      <p>
        <Link to="/">Back to dashboard</Link>
      </p>
      <h1>{group.name}</h1>
      <p>Status {group.status}</p>
      {group.latest_job_id ? <Link to={`/jobs/${group.latest_job_id}`}>Job</Link> : null}

      {error ? (
        <p role="alert">
          {error.message}{" "}
          {error.jobId ? <Link to={`/jobs/${error.jobId}`}>active job</Link> : null}
        </p>
      ) : null}

      <p>
        <button type="button" onClick={onRefresh} disabled={busy}>
          Refresh
        </button>{" "}
        <button type="button" onClick={() => act(() => rerunGroup(id))} disabled={busy}>
          Re-run Ansible
        </button>{" "}
        <button type="button" onClick={() => setConfirming(true)} disabled={busy}>
          Destroy
        </button>
      </p>

      {confirming ? (
        <section>
          <label htmlFor="confirm-name">Type the group name to confirm</label>
          <input
            id="confirm-name"
            value={typedName}
            onChange={(event) => setTypedName(event.target.value)}
          />
          <button type="button" disabled={busy} onClick={() => act(() => destroyGroup(id, typedName))}>
            Destroy group
          </button>
        </section>
      ) : null}

      <table>
        <thead>
          <tr>
            <th>Instance</th>
            <th>State</th>
            <th>Public IP</th>
            <th>Last run</th>
          </tr>
        </thead>
        <tbody>
          {group.instances.map((instance) => (
            <tr key={instance.id}>
              <td>{instance.ordinal}</td>
              <td>{instance.state}</td>
              <td>{instance.public_ip ?? "—"}</td>
              <td>
                {instance.last_result ? (
                  <>
                    <span>{instance.last_result.status}</span>
                    {instance.last_result.exit_code !== null ? (
                      <> exit {instance.last_result.exit_code}</>
                    ) : null}
                    {instance.last_result.reason ? (
                      <p>{instance.last_result.reason}</p>
                    ) : null}
                    {instance.last_result.output ? <pre>{instance.last_result.output}</pre> : null}
                  </>
                ) : (
                  "not run"
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
