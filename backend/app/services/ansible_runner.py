import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

SSH_COMMON_ARGS = (
    "-o StrictHostKeyChecking=no "
    "-o UserKnownHostsFile=/dev/null "
    "-o ConnectTimeout=10"
)


@dataclass(frozen=True)
class RunOutcome:
    status: str
    exit_code: int | None
    output: str
    reason: str | None


def redact(text: str, secrets) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text


class AnsibleRunner:
    """Converges one host per ansible-playbook run, so each instance owns its result."""

    def __init__(
        self,
        *,
        playbook_dir: str,
        private_key: str,
        user: str = "ubuntu",
        binary: str = "ansible-playbook",
        timeout: float = 600.0,
        poll_interval: float = 5.0,
        sleep=time.sleep,
        run=None,
    ):
        self.playbook_dir = Path(playbook_dir)
        self.private_key = private_key
        self.user = user
        self.binary = binary
        self.timeout = timeout
        self.poll_interval = poll_interval
        self.sleep = sleep
        self._run = run or self._subprocess

    def _subprocess(self, args):
        return subprocess.run(args, capture_output=True, text=True)

    def wait_ready(self, hosts) -> None:
        pending = [host for host in hosts if host]
        deadline = time.monotonic() + self.timeout
        while pending:
            still_down = []
            for host in pending:
                try:
                    result = self._run(self._ssh_probe(host))
                except (OSError, subprocess.SubprocessError):
                    still_down.append(host)
                    continue
                if result.returncode != 0:
                    still_down.append(host)
            pending = still_down
            if not pending:
                return
            if time.monotonic() >= deadline:
                raise TimeoutError(f"hosts never accepted SSH: {sorted(pending)}")
            self.sleep(self.poll_interval)

    def apply(self, hosts_by_instance, profiles: dict, secrets=()) -> dict[str, RunOutcome]:
        outcomes: dict[str, RunOutcome] = {}
        for instance_id, host in hosts_by_instance.items():
            if not host:
                outcomes[instance_id] = RunOutcome(
                    "failed", None, "", "no public IP to reach this instance over SSH"
                )
                continue

            result = self._run(self._playbook_argv(host, profiles))
            output = redact((result.stdout or "") + (result.stderr or ""), secrets)
            exit_code = result.returncode
            reason = None
            if exit_code != 0:
                reason = "host unreachable over SSH" if "UNREACHABLE" in output else None
            outcomes[instance_id] = RunOutcome(
                "succeeded" if exit_code == 0 else "failed",
                exit_code,
                output,
                reason,
            )
        return outcomes

    def _ssh_probe(self, host):
        return [
            "ssh",
            *SSH_COMMON_ARGS.split(),
            "-o",
            "BatchMode=yes",
            "-i",
            self.private_key,
            f"{self.user}@{host}",
            "true",
        ]

    def _playbook_argv(self, host, profiles):
        return [
            self.binary,
            "-i",
            f"{host},",
            str(self.playbook_dir / "site.yml").replace("\\", "/"),
            "--user",
            self.user,
            "--private-key",
            self.private_key,
            "--ssh-common-args",
            SSH_COMMON_ARGS,
            "--extra-vars",
            json.dumps({"profiles": profiles}),
        ]
