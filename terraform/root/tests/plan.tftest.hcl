mock_provider "aws" {
  mock_data "aws_ami" {
    defaults = {
      id = "ami-0123456789abcdef0"
    }
  }
}

variables {
  region         = "eu-central-1"
  group_id       = "11111111-2222-3333-4444-555555555555"
  instance_count = 2
  instance_type  = "t3.micro"
  volume_gb      = 8
  vpc_id         = "vpc-0aaaaaaaaaaaaaaa1"
  subnet_id      = "subnet-0bbbbbbbbbbbbbb2"
  key_pair_name  = "infrapilot-lab"
  inbound_rules  = [{ port = 22, cidr = "0.0.0.0/0" }, { port = 80, cidr = "0.0.0.0/0" }]
}

run "renders_one_group_with_two_tagged_instances" {
  command = plan

  assert {
    condition     = length(module.group.instance_ids) == 2
    error_message = "expected exactly two instances"
  }
}
