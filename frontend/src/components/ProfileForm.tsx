import { useState } from "react";

import { type ProfileSelection } from "../lib/api";

const PROFILES = ["nginx", "java", "docker", "git", "node", "redis", "postgresql"];

type Props = {
  onChange: (next: ProfileSelection) => void;
};

export default function ProfileForm({ onChange }: Props) {
  const [selection, setSelection] = useState<ProfileSelection>({});

  function emit(next: ProfileSelection) {
    setSelection(next);
    onChange(next);
  }

  function toggle(name: string, checked: boolean) {
    const next = { ...selection };
    if (checked) {
      next[name] = name === "java" ? { version: "21" } : {};
    } else {
      delete next[name];
    }
    emit(next);
  }

  return (
    <div className="stack">
      {PROFILES.map((name) => (
        <fieldset key={name}>
          <legend className="sr-only">{name}</legend>
          <label className="checkline">
            <input
              type="checkbox"
              checked={name in selection}
              onChange={(event) => toggle(name, event.target.checked)}
            />
            {name}
          </label>

          {name === "java" && name in selection ? (
            <div className="form-grid">
              <div className="field">
                <label htmlFor="java-version">Version</label>
                <select
                  id="java-version"
                  className="select"
                  value={String(selection.java.version ?? "21")}
                  onChange={(event) =>
                    emit({ ...selection, java: { version: event.target.value } })
                  }
                >
                  <option value="17">17</option>
                  <option value="21">21</option>
                </select>
              </div>
            </div>
          ) : null}
        </fieldset>
      ))}
    </div>
  );
}
