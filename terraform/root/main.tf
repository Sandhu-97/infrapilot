provider "aws" {
  region = var.region
}

module "group" {
  source = "../modules/group"

  region                = var.region
  group_id              = var.group_id
  instance_count        = var.instance_count
  instance_type         = var.instance_type
  volume_gb             = var.volume_gb
  inbound_rules         = var.inbound_rules
  vpc_id                = var.vpc_id
  subnet_id             = var.subnet_id
  key_pair_name         = var.key_pair_name
  profiles              = var.profiles
}
