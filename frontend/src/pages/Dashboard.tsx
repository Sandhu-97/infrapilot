import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import StatusPill from "../components/StatusPill";
import { getConfig, getGroups, type Config, type GroupSummary } from "../lib/api";
import { formatWhen } from "../lib/format";

export default function Dashboard() {
  const [config, setConfig] = useState<Config | null>(null);
  const [groups, setGroups] = useState<GroupSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    Promise.all([getConfig(), getGroups()])
      .then(([nextConfig, nextGroups]) => {
        setConfig(nextConfig);
        setGroups(nextGroups);
      })
      .catch(() => setFailed(true));
  }, []);

  if (failed) {
    return (
      <div className="page">
        <div className="alert" role="alert">
          Could not load the dashboard. Is the API running?
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <header className="page-head">
        <div className="page-head__title">
          <p className="eyebrow">Control room</p>
          <h1>Groups</h1>
          <p className="muted">
            {config ? `Region ${config.region}, fixed at creation` : "Reading configuration…"}
          </p>
        </div>
        <div className="page-head__actions">
          <Link className="btn btn--primary" to="/groups/new">
            Create group
          </Link>
        </div>
      </header>

      {groups === null ? (
        <div className="table-wrap">
          <div className="panel stack" aria-hidden="true">
            <div className="skeleton skeleton--wide" />
            <div className="skeleton" />
            <div className="skeleton skeleton--wide" />
          </div>
        </div>
      ) : groups.length === 0 ? (
        <section className="empty">
          <p className="eyebrow">Nothing provisioned</p>
          <h2>No groups yet</h2>
          <p className="muted">
            A group is one to five identical servers, created by Terraform and configured by
            Ansible. Start with a single instance.
          </p>
          <Link className="btn btn--secondary" to="/groups/new">
            Start a group
          </Link>
        </section>
      ) : (
        <div className="table-wrap">
          <table className="table table--stack">
            <thead>
              <tr>
                <th scope="col">Group</th>
                <th scope="col">Status</th>
                <th scope="col">Instances</th>
                <th scope="col">Created</th>
              </tr>
            </thead>
            <tbody>
              {groups.map((group) => (
                <tr key={group.id}>
                  <td data-label="Group">
                    <Link className="cell-strong" to={`/groups/${group.id}`}>
                      {group.name}
                    </Link>
                  </td>
                  <td data-label="Status">
                    <StatusPill status={group.status} />
                  </td>
                  <td data-label="Instances" className="num">
                    {group.instance_count}{" "}
                    {group.instance_count === 1 ? "instance" : "instances"}
                  </td>
                  <td data-label="Created" className="cell-mono">
                    {formatWhen(group.created_at)}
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
