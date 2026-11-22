import json
import subprocess
import tempfile
import time
from pathlib import Path

SSH_COMMON_ARGS = (
    "-o StrictHostKeyChecking=no "
    "-o UserKnownHostsFile=/dev/null "
    "-o ConnectTimeout=10"
)


def redact(text: str, secrets) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text


class AnsibleRunner:
    """Runs the playbook once against the group's instances."""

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

    def apply(self, hosts_by_instance, profiles: dict, secrets=()):
        missing_hosts = [
            str(instance_id or "unknown")
            for instance_id, host in hosts_by_instance.items()
            if not instance_id or not host
        ]
        if not hosts_by_instance:
            return subprocess.CompletedProcess([], 1, "", "no instances to configure")
        if missing_hosts:
            return subprocess.CompletedProcess(
                [],
                1,
                "",
                f"missing instance ID or public IP for: {', '.join(missing_hosts)}",
            )

        with tempfile.TemporaryDirectory(prefix="infrapilot-ansible-") as temp_dir:
            inventory = Path(temp_dir) / "inventory.ini"
            inventory.write_text(
                "[instances]\n"
                + "".join(
                    f"{instance_id} ansible_host={host}\n"
                    for instance_id, host in hosts_by_instance.items()
                ),
                encoding="utf-8",
            )
            args = self._playbook_argv(inventory, profiles)
            result = self._run(args)

        return subprocess.CompletedProcess(
            args,
            result.returncode,
            redact(result.stdout or "", secrets),
            redact(result.stderr or "", secrets),
        )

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

    def _playbook_argv(self, inventory: Path, profiles):
        return [
            self.binary,
            "-i",
            str(inventory),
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
