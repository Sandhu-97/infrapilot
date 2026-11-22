from types import SimpleNamespace

from app.services.terraform_runner import TerraformRunner


def make_runner(tmp_path):
    calls = []

    def run(args):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="{}", stderr="")

    return TerraformRunner(tmp_path, run=run), calls


def test_init_points_the_local_backend_at_the_state_file(tmp_path):
    runner, calls = make_runner(tmp_path)

    runner.init(state_path="/data/tfstate/groups/g1/terraform.tfstate")

    args = calls[-1]
    assert args[0] == "init"
    assert "path=/data/tfstate/groups/g1/terraform.tfstate" in args
    assert args.count("-backend-config") == 1


def test_apply_writes_variables_and_auto_approves(tmp_path):
    runner, calls = make_runner(tmp_path)

    runner.apply(variables={"group_id": "g1"})

    args = calls[-1]
    assert args[0] == "apply"
    assert "-auto-approve" in args
    assert "-destroy" not in args
    assert any(arg.startswith("-var-file=") for arg in args)
    assert (tmp_path / "infrapilot.tfvars.json").exists()


def test_destroy_applies_in_destroy_mode(tmp_path):
    runner, calls = make_runner(tmp_path)

    runner.destroy(variables={"group_id": "g1"})

    args = calls[-1]
    assert args[0] == "apply"
    assert "-destroy" in args
    assert "-auto-approve" in args


def test_output_parses_the_json(tmp_path):
    def run(args):
        return SimpleNamespace(returncode=0, stdout='{"instance_ids": ["i-1"]}', stderr="")

    runner = TerraformRunner(tmp_path, run=run)

    assert runner.output() == {"instance_ids": ["i-1"]}


def test_output_unwraps_the_value_envelope_terraform_actually_returns(tmp_path):
    def run(args):
        return SimpleNamespace(
            returncode=0,
            stdout=(
                '{"instance_ids": {"sensitive": false, "type": ["tuple", ["string"]],'
                ' "value": ["i-1", "i-2"]}}'
            ),
            stderr="",
        )

    runner = TerraformRunner(tmp_path, run=run)

    assert runner.output() == {"instance_ids": ["i-1", "i-2"]}


def test_apply_writes_variables_to_the_configured_file(tmp_path):
    runner = TerraformRunner(
        tmp_path,
        run=lambda args: SimpleNamespace(returncode=0, stdout="{}", stderr=""),
        variables_file=tmp_path / "state" / "vars.json",
    )

    runner.apply(variables={"group_id": "g1"})

    assert (tmp_path / "state" / "vars.json").exists()


def test_extra_environment_reaches_the_terraform_process(tmp_path, monkeypatch):
    seen = {}

    def fake_run(args, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("app.services.terraform_runner.subprocess.run", fake_run)

    TerraformRunner(tmp_path, env={"TF_DATA_DIR": "/data/g1/tfdata"}).init(state_path="/s")

    assert seen["env"]["TF_DATA_DIR"] == "/data/g1/tfdata"
    assert "PATH" in seen["env"]
