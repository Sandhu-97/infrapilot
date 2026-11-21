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

    def init(self, *, bucket: str, region: str, key: str):
        return self._run(
            [
                "init",
                "-input=false",
                "-no-color",
                "-backend-config",
                f"bucket={bucket}",
                "-backend-config",
                f"region={region}",
                "-backend-config",
                f"key={key}",
            ]
        )

    def plan(self, *, plan_file: Path, variables: dict):
        variables_file = self.cwd / "infrapilot.tfvars.json"
        variables_file.write_text(json.dumps(variables), encoding="utf-8")
        return self._run(
            [
                "plan",
                "-input=false",
                "-no-color",
                f"-var-file={variables_file}",
                "-out",
                str(plan_file),
            ]
        )

    def apply(self, plan_file: Path):
        return self._run(["apply", "-input=false", "-no-color", str(plan_file)])

    def destroy_plan(self, *, plan_file: Path, variables: dict):
        variables_file = self.cwd / "infrapilot.tfvars.json"
        variables_file.write_text(json.dumps(variables), encoding="utf-8")
        return self._run(
            [
                "plan",
                "-destroy",
                "-input=false",
                "-no-color",
                f"-var-file={variables_file}",
                "-out",
                str(plan_file),
            ]
        )

    def output(self) -> dict:
        result = self._run(["output", "-json"])
        if result.returncode != 0:
            raise RuntimeError(result.stderr or "terraform output failed")
        return json.loads(result.stdout or "{}")
