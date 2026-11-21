from types import SimpleNamespace

from app.services.terraform_runner import TerraformRunner


def make_runner(tmp_path):
    calls = []

    def run(args):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="{}", stderr="")

    return TerraformRunner(tmp_path, run=run), calls


def test_init_passes_bucket_region_and_state_key_at_init_time(tmp_path):
    runner, calls = make_runner(tmp_path)

    runner.init(bucket="infrapilot-state", region="eu-central-1", key="groups/g1/terraform.tfstate")

    args = calls[-1]
    assert args[0] == "init"
    assert "bucket=infrapilot-state" in args
    assert "region=eu-central-1" in args
    assert "key=groups/g1/terraform.tfstate" in args
    assert args.count("-backend-config") == 3


def test_plan_writes_variables_to_a_file_and_saves_the_plan(tmp_path):
    runner, calls = make_runner(tmp_path)
    plan_file = tmp_path / "apply.tfplan"

    runner.plan(plan_file=plan_file, variables={"group_id": "g1"})

    args = calls[-1]
    assert args[0] == "plan"
    assert "-out" in args
    assert args[args.index("-out") + 1] == str(plan_file)
    assert (tmp_path / "infrapilot.tfvars.json").exists()


def test_destroy_plans_to_a_saved_file(tmp_path):
    runner, calls = make_runner(tmp_path)
    plan_file = tmp_path / "destroy.tfplan"

    runner.destroy_plan(plan_file=plan_file, variables={"group_id": "g1"})

    args = calls[-1]
    assert args[0] == "plan"
    assert "-destroy" in args
    assert args[args.index("-out") + 1] == str(plan_file)


def test_output_parses_the_json(tmp_path):
    def run(args):
        return SimpleNamespace(returncode=0, stdout='{"instance_ids": ["i-1"]}', stderr="")

    runner = TerraformRunner(tmp_path, run=run)

    assert runner.output() == {"instance_ids": ["i-1"]}
