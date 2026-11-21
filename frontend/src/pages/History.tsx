import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getJobs, type JobSummary } from "../lib/api";

export default function History() {
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getJobs()
      .then(setJobs)
      .catch(() => setFailed(true));
  }, []);

  return (
    <main>
      <p>
        <Link to="/">Back to dashboard</Link>
      </p>
      <h1>History</h1>

      {failed ? <p role="alert">Could not load the job history.</p> : null}

      {jobs !== null ? (
        jobs.length === 0 ? (
          <p>No jobs yet.</p>
        ) : (
          <ul>
            {jobs.map((job) => (
              <li key={job.id}>
                <Link to={`/jobs/${job.id}`}>
                  {job.type} {job.id}
                </Link>{" "}
                — {job.status}
              </li>
            ))}
          </ul>
        )
      ) : null}
    </main>
  );
}
