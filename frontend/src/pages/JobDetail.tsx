import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import StatusPill from "../components/StatusPill";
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
      <div className="page">
        <div className="alert" role="alert">
          Could not load this job.
        </div>
        <p>
          <Link className="backlink" to="/history">
            ← Back to history
          </Link>
        </p>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="row between">
        <Link className="backlink" to="/history">
          ← Back to history
        </Link>
        {job ? <Link to={`/groups/${job.group_id}`}>Group</Link> : null}
      </div>

      <header className="page-head">
        <div className="page-head__title">
          <p className="eyebrow">Run log</p>
          <div className="row">
            <h1>Job {id}</h1>
            {job ? <StatusPill status={job.status} /> : null}
          </div>
          <p className="muted">
            {job ? `Type ${job.type}` : "Loading job…"}
            {job && !FINAL.includes(job.status) ? " · updating every two seconds" : ""}
          </p>
        </div>
      </header>

      <section className="section">
        <div className="section__head">
          <h2>Log</h2>
          <p className="faint">Newest lines appear at the bottom</p>
        </div>
        <pre className="log">{job?.log || "Waiting for output…"}</pre>
      </section>
    </div>
  );
}
