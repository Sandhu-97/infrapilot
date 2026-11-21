output "instance_ids" {
  value = module.group.instance_ids
}

output "private_ips" {
  value = module.group.private_ips
}

output "public_ips" {
  value = module.group.public_ips
}

output "security_group_id" {
  value = module.group.security_group_id
}
