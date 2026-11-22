import { useState, type ChangeEvent } from "react";

export type SchemaProperty = {
  type: string;
  enum?: string[];
  default?: unknown;
  minimum?: number;
  maximum?: number;
};

export type Profile = {
  name: string;
  schema: { type: string; properties: Record<string, SchemaProperty> };
};

export type ProfileSelection = Record<string, Record<string, unknown>>;

type Props = {
  profiles: Profile[];
  initialValue?: ProfileSelection;
  onChange: (next: ProfileSelection) => void;
};

function humanize(key: string): string {
  const words = key.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function defaultsFor(profile: Profile): Record<string, unknown> {
  const defaults: Record<string, unknown> = {};
  for (const [key, property] of Object.entries(profile.schema.properties)) {
    defaults[key] = property.default;
  }
  return defaults;
}

function coerce(property: SchemaProperty, raw: string): unknown {
  if (property.type === "integer" || property.type === "number") {
    return raw === "" ? null : Number(raw);
  }
  if (property.type === "array") {
    return raw === ""
      ? []
      : raw
          .split(",")
          .map((item) => item.trim())
          .filter((item) => item !== "");
  }
  return raw;
}

export default function ProfileForm({ profiles, initialValue = {}, onChange }: Props) {
  const [value, setValue] = useState<ProfileSelection>(initialValue);

  function emit(next: ProfileSelection) {
    setValue(next);
    onChange(next);
  }

  function toggle(profile: Profile, event: ChangeEvent<HTMLInputElement>) {
    const next = { ...value };
    if (event.target.checked) {
      next[profile.name] = value[profile.name] ?? defaultsFor(profile);
    } else {
      delete next[profile.name];
    }
    emit(next);
  }

  function setField(profile: Profile, key: string, property: SchemaProperty, raw: string) {
    emit({
      ...value,
      [profile.name]: {
        ...(value[profile.name] ?? defaultsFor(profile)),
        [key]: coerce(property, raw),
      },
    });
  }

  return (
    <div className="stack">
      {profiles.map((profile) => {
        const selected = profile.name in value;

        return (
          <fieldset key={profile.name}>
            <legend>
              <label className="checkline">
                <input
                  type="checkbox"
                  checked={selected}
                  onChange={(event) => toggle(profile, event)}
                />
                {profile.name}
              </label>
            </legend>

            {selected ? (
              <div className="form-grid">
                {profile.schema.properties.listen_port ? (
                  <p className="field__hint">
                    Default port {String(profile.schema.properties.listen_port.default)}. Its port
                    must be open in the rules above.
                  </p>
                ) : null}
                {Object.entries(profile.schema.properties).map(([key, property]) => {
                  const fieldId = `${profile.name}-${key}`;
                  const current = value[profile.name]?.[key];

                  return (
                    <div className="field" key={key}>
                      <label htmlFor={fieldId}>{humanize(key)}</label>
                      {property.enum ? (
                        <select
                          id={fieldId}
                          className="select"
                          value={String(current ?? "")}
                          onChange={(event) =>
                            setField(profile, key, property, event.target.value)
                          }
                        >
                          {property.enum.map((option) => (
                            <option key={option} value={option}>
                              {option}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          id={fieldId}
                          className="input"
                          type={property.type === "integer" ? "number" : "text"}
                          value={String(current ?? "")}
                          onChange={(event) =>
                            setField(profile, key, property, event.target.value)
                          }
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            ) : null}
          </fieldset>
        );
      })}
    </div>
  );
}
