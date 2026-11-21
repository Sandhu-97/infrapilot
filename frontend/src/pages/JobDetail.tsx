import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getJob, type JobDetail as JobDetailType } from "../lib/api";

const FINAL = ["succeeded", "failed"];

export default function JobDetail({ pollMs = 2000 }: { pollMs?: number }) {
  const { id = "" } = useParams<{ id: string }>();
  const [job, setJob] = useState<JobDetailType | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function load() {
      try {
        const next = await getJob(id);
        if (cancelled) {
          return;
        }
        setJob(next);
        if (!FINAL.includes(next.status)) {
          timer = setTimeout(load, pollMs);
        }
      } catch {
        if (!cancelled) {
          setFailed(true);
        }
      }
    }

    load();

    return () => {
      cancelled = true;
      if (timer) {
        clearTimeout(timer);
      }
    };
  }, [id, pollMs]);

  if (failed) {
    return (
      <main>
        <p role="alert">Could not load this job.</p>
        <Link to="/history">Back to history</Link>
      </main>
    );
  }

  return (
    <main>
      <p>
        <Link to="/history">Back to history</Link>{" "}
        {job ? <Link to={`/groups/${job.group_id}`}>Group</Link> : null}
      </p>
      <h1>Job {id}</h1>
      {job ? <p>Job status {job.status}</p> : <p>Loading…</p>}

      <h2>Log</h2>
      <pre>{job?.log || "Waiting for output…"}</pre>
    </main>
  );
}
