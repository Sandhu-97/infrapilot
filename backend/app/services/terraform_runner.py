import json
import os
import subprocess
from pathlib import Path


class TerraformRunner:
    def __init__(
        self,
        cwd: Path,
        *,
        binary: str = "terraform",
        run=None,
        env: dict[str, str] | None = None,
        variables_file: Path | None = None,
    ):
        self.cwd = Path(cwd)
        self.binary = binary
        self.env = env or {}
        self.variables_file = (
            Path(variables_file) if variables_file else self.cwd / "infrapilot.tfvars.json"
        )
        self._run = run or self._subprocess

    def _subprocess(self, args):
        return subprocess.run(
            [self.binary, *args],
            cwd=self.cwd,
            capture_output=True,
            text=True,
            env={**os.environ, **self.env},
        )

    def init(self, *, state_path: str):
        return self._run(
            [
                "init",
                "-input=false",
                "-no-color",
                "-backend-config",
                f"path={state_path}",
            ]
        )

    def _variables_file(self, variables: dict) -> Path:
        self.variables_file.parent.mkdir(parents=True, exist_ok=True)
        self.variables_file.write_text(json.dumps(variables), encoding="utf-8")
        return self.variables_file

    def apply(self, *, variables: dict):
        return self._run(
            [
                "apply",
                "-input=false",
                "-no-color",
                "-auto-approve",
                f"-var-file={self._variables_file(variables)}",
            ]
        )

    def destroy(self, *, variables: dict):
        return self._run(
            [
                "apply",
                "-destroy",
                "-input=false",
                "-no-color",
                "-auto-approve",
                f"-var-file={self._variables_file(variables)}",
            ]
        )

    def output(self) -> dict:
        result = self._run(["output", "-json"])
        if result.returncode != 0:
            raise RuntimeError(result.stderr or "terraform output failed")
        raw = json.loads(result.stdout or "{}")
        return {
            key: value["value"] if isinstance(value, dict) and "value" in value else value
            for key, value in raw.items()
        }
