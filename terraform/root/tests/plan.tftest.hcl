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
  profiles = {
    nginx = { listen_port = 80, server_name = "lab.local" }
  }
}

run "renders_one_group_with_two_tagged_instances" {
  command = plan

  assert {
    condition     = length(module.group.instance_ids) == 2
    error_message = "expected exactly two instances"
  }

  assert {
    condition     = length(module.group.security_group_ids) == 1
    error_message = "expected exactly one security group"
  }
}

run "rejects_an_unsupported_instance_type" {
  command = plan

  variables {
    instance_type = "t3.medium"
  }

  expect_failures = [var.instance_type]
}

run "rejects_more_than_five_instances" {
  command = plan

  variables {
    instance_count = 6
  }

  expect_failures = [var.instance_count]
}

run "rejects_an_oversized_volume" {
  command = plan

  variables {
    volume_gb = 17
  }

  expect_failures = [var.volume_gb]
}
