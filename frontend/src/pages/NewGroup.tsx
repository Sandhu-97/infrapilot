import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import ProfileForm, { type ProfileSelection } from "../components/ProfileForm";
import {
  ApiError,
  createGroup,
  getConfig,
  getProfiles,
  type Config,
  type InboundRule,
  type Profile,
} from "../lib/api";

const SSH_RULE: InboundRule = { port: 22, cidr: "0.0.0.0/0" };
const WEB_RULE: InboundRule = { port: 80, cidr: "0.0.0.0/0" };

export default function NewGroup() {
  const navigate = useNavigate();
  const [config, setConfig] = useState<Config | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [name, setName] = useState("");
  const [instanceType, setInstanceType] = useState("");
  const [instanceCount, setInstanceCount] = useState("1");
  const [volumeGb, setVolumeGb] = useState("8");
  const [rules, setRules] = useState<InboundRule[]>([SSH_RULE, WEB_RULE]);
  const [selection, setSelection] = useState<ProfileSelection>({});
  const [error, setError] = useState<{ field?: string; message: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    Promise.all([getConfig(), getProfiles()])
      .then(([nextConfig, nextProfiles]) => {
        setConfig(nextConfig);
        setProfiles(nextProfiles as Profile[]);
        setInstanceType(nextConfig.allowed_instance_types[0] ?? "");
        setVolumeGb(String(nextConfig.volume_gb.min));
        setInstanceCount(String(nextConfig.instance_count.min));
      })
      .catch(() => setError({ message: "Could not load the form. Is the API running?" }));
  }, []);

  function updateRule(index: number, patch: Partial<InboundRule>) {
    setRules((current) =>
      current.map((rule, ruleIndex) => (ruleIndex === index ? { ...rule, ...patch } : rule)),
    );
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createGroup({
        name,
        instance_type: instanceType,
        instance_count: Number(instanceCount),
        volume_gb: Number(volumeGb),
        inbound_rules: rules,
        profiles: selection,
      });
      navigate(`/groups/${created.id}`);
    } catch (caught) {
      const apiError = caught as ApiError;
      setError({ field: apiError.field, message: apiError.message });
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main>
      <h1>Create group</h1>
      <p>
        <Link to="/">Back to dashboard</Link>
      </p>

      <form onSubmit={submit}>
        <div>
          <label htmlFor="name">Group name</label>
          <input id="name" value={name} onChange={(event) => setName(event.target.value)} />
          {error?.field === "name" ? <p role="alert">{error.message}</p> : null}
        </div>

        {config ? (
          <>
            <p>Region {config.region} (fixed)</p>

            <div>
              <label htmlFor="instance-type">Instance type</label>
              <select
                id="instance-type"
                value={instanceType}
                onChange={(event) => setInstanceType(event.target.value)}
              >
                {config.allowed_instance_types.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="instance-count">Instance count</label>
              <input
                id="instance-count"
                type="number"
                min={config.instance_count.min}
                max={config.instance_count.max}
                value={instanceCount}
                onChange={(event) => setInstanceCount(event.target.value)}
              />
            </div>

            <div>
              <label htmlFor="volume">Volume (GB)</label>
              <input
                id="volume"
                type="number"
                min={config.volume_gb.min}
                max={config.volume_gb.max}
                value={volumeGb}
                onChange={(event) => setVolumeGb(event.target.value)}
              />
            </div>
          </>
        ) : null}

        <fieldset>
          <legend>Inbound rules</legend>
          {rules.map((rule, index) => (
            <div key={index}>
              <label htmlFor={`rule-port-${index}`}>Port</label>
              <input
                id={`rule-port-${index}`}
                type="number"
                value={rule.port}
                onChange={(event) => updateRule(index, { port: Number(event.target.value) })}
              />
              <label htmlFor={`rule-cidr-${index}`}>CIDR</label>
              <input
                id={`rule-cidr-${index}`}
                value={rule.cidr}
                onChange={(event) => updateRule(index, { cidr: event.target.value })}
              />
              <button
                type="button"
                onClick={() => setRules((current) => current.filter((_, i) => i !== index))}
              >
                Remove rule
              </button>
            </div>
          ))}
          <button type="button" onClick={() => setRules((current) => [...current, WEB_RULE])}>
            Add rule
          </button>
        </fieldset>

        <ProfileForm profiles={profiles} onChange={setSelection} />

        {error && error.field !== "name" ? <p role="alert">{error.message}</p> : null}

        <button type="submit" disabled={submitting}>
          Create group
        </button>
      </form>
    </main>
  );
}
