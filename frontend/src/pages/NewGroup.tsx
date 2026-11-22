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
    <div className="page">
      <div>
        <Link className="backlink" to="/">
          ← Back to dashboard
        </Link>
      </div>

      <header className="page-head">
        <div className="page-head__title">
          <p className="eyebrow">Provision</p>
          <h1>Create group</h1>
          <p className="muted">
            Servers are created by Terraform, then configured by Ansible over SSH.
          </p>
        </div>
      </header>

      <form className="form" onSubmit={submit}>
        <section className="section">
          <div className="section__head">
            <h2>Group</h2>
          </div>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="name">Group name</label>
              <input
                id="name"
                className="input"
                value={name}
                aria-invalid={error?.field === "name" ? true : undefined}
                onChange={(event) => setName(event.target.value)}
              />
              <p className="field__hint">Required and unique. You retype it to destroy.</p>
              {error?.field === "name" ? (
                <p className="field__error" role="alert">
                  {error.message}
                </p>
              ) : null}
            </div>

            {config ? (
              <>
                <div className="field">
                  <label htmlFor="instance-type">Instance type</label>
                  <select
                    id="instance-type"
                    className="select"
                    value={instanceType}
                    onChange={(event) => setInstanceType(event.target.value)}
                  >
                    {config.allowed_instance_types.map((type) => (
                      <option key={type} value={type}>
                        {type}
                      </option>
                    ))}
                  </select>
                  <p className="field__hint">Region {config.region}, fixed</p>
                </div>

                <div className="field">
                  <label htmlFor="instance-count">Instance count</label>
                  <input
                    id="instance-count"
                    className="input"
                    type="number"
                    min={config.instance_count.min}
                    max={config.instance_count.max}
                    value={instanceCount}
                    onChange={(event) => setInstanceCount(event.target.value)}
                  />
                  <p className="field__hint">
                    {config.instance_count.min}–{config.instance_count.max} identical servers
                  </p>
                </div>

                <div className="field">
                  <label htmlFor="volume">Volume (GB)</label>
                  <input
                    id="volume"
                    className="input"
                    type="number"
                    min={config.volume_gb.min}
                    max={config.volume_gb.max}
                    value={volumeGb}
                    onChange={(event) => setVolumeGb(event.target.value)}
                  />
                  <p className="field__hint">
                    gp3 root volume, {config.volume_gb.min}–{config.volume_gb.max} GB
                  </p>
                </div>
              </>
            ) : null}
          </div>
        </section>

        <section className="section">
          <div className="section__head">
            <h2>Inbound rules</h2>
            <p className="faint">
              Port 22 is how Ansible reaches the server. Any profile that listens needs its port
              open.
            </p>
          </div>
          <div className="stack">
            {rules.map((rule, index) => (
              <div className="rule-row" key={index}>
                <div className="field">
                  <label htmlFor={`rule-port-${index}`}>Port</label>
                  <input
                    id={`rule-port-${index}`}
                    className="input"
                    type="number"
                    value={rule.port}
                    onChange={(event) => updateRule(index, { port: Number(event.target.value) })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`rule-cidr-${index}`}>CIDR</label>
                  <input
                    id={`rule-cidr-${index}`}
                    className="input"
                    value={rule.cidr}
                    onChange={(event) => updateRule(index, { cidr: event.target.value })}
                  />
                </div>
                <button
                  type="button"
                  className="btn btn--ghost btn--small"
                  onClick={() => setRules((current) => current.filter((_, i) => i !== index))}
                >
                  Remove rule
                </button>
              </div>
            ))}
          </div>
          <div>
            <button
              type="button"
              className="btn btn--secondary btn--small"
              onClick={() => setRules((current) => [...current, WEB_RULE])}
            >
              Add rule
            </button>
          </div>
        </section>

        <section className="section">
          <div className="section__head">
            <h2>Profiles</h2>
            <p className="faint">Each selected profile runs as an Ansible role on every server.</p>
          </div>
          <ProfileForm profiles={profiles} onChange={setSelection} />
        </section>

        {error && error.field !== "name" ? (
          <div className="alert" role="alert">
            {error.message}
          </div>
        ) : null}

        <div className="form-actions">
          <button type="submit" className="btn btn--primary" disabled={submitting}>
            Create group
          </button>
          <Link className="btn btn--ghost" to="/">
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
