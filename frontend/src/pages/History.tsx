import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import StatusPill from "../components/StatusPill";
import { getJobs, type JobSummary } from "../lib/api";
import { formatWhen } from "../lib/format";

export default function History() {
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getJobs()
      .then(setJobs)
      .catch(() => setFailed(true));
  }, []);

  return (
    <div className="page">
      <div>
        <Link className="backlink" to="/">
          ← Back to dashboard
        </Link>
      </div>

      <header className="page-head">
        <div className="page-head__title">
          <p className="eyebrow">Audit</p>
          <h1>History</h1>
          <p className="muted">Every action, newest first.</p>
        </div>
      </header>

      {failed ? (
        <div className="alert" role="alert">
          Could not load the job history.
        </div>
      ) : null}

      {jobs === null ? (
        <div className="table-wrap">
          <div className="panel stack" aria-hidden="true">
            <div className="skeleton skeleton--wide" />
            <div className="skeleton" />
          </div>
        </div>
      ) : jobs.length === 0 ? (
        <section className="empty">
          <h2>No jobs yet</h2>
          <p className="muted">Provisioning and destroying a group both appear here.</p>
        </section>
      ) : (
        <div className="table-wrap">
          <table className="table table--stack">
            <thead>
              <tr>
                <th scope="col">Action</th>
                <th scope="col">Status</th>
                <th scope="col">Started</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td data-label="Action">
                    <Link to={`/jobs/${job.id}`}>
                      {job.type} {job.id}
                    </Link>
                  </td>
                  <td data-label="Status">
                    <StatusPill status={job.status} />
                  </td>
                  <td data-label="Started" className="cell-mono">
                    {formatWhen(job.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
