import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getConfig, getGroups, type Config, type GroupSummary } from "../lib/api";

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
      <main>
        <h1>InfraPilot</h1>
        <p>Could not load the dashboard. Is the API running?</p>
      </main>
    );
  }

  return (
    <main>
      <h1>InfraPilot</h1>
      {config ? <p>Region {config.region}</p> : <p>Loading…</p>}

      <nav>
        <Link to="/groups/new">Create group</Link> <Link to="/history">History</Link>
      </nav>

      {groups === null ? (
        <p>Loading…</p>
      ) : groups.length === 0 ? (
        <section>
          <h2>No groups yet</h2>
          <p>Create a group to provision instances with Terraform and configure them with Ansible.</p>
        </section>
      ) : (
        <section>
          <h2>Groups</h2>
          <ul>
            {groups.map((group) => (
              <li key={group.id}>
                <Link to={`/groups/${group.id}`}>{group.name}</Link> — {group.status}
                {" — "}
                {group.instance_count} {group.instance_count === 1 ? "instance" : "instances"}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
