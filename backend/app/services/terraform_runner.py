import json
import subprocess
from pathlib import Path


class TerraformRunner:
    def __init__(self, cwd: Path, *, binary: str = "terraform", run=None):
        self.cwd = Path(cwd)
        self.binary = binary
        self._run = run or self._subprocess

    def _subprocess(self, args):
        return subprocess.run(
            [self.binary, *args], cwd=self.cwd, capture_output=True, text=True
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
        variables_file = self.cwd / "infrapilot.tfvars.json"
        variables_file.write_text(json.dumps(variables), encoding="utf-8")
        return variables_file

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
