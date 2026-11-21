output "instance_ids" {
  value = aws_instance.this[*].id
}

output "private_ips" {
  value = aws_instance.this[*].private_ip
}

output "public_ips" {
  value = aws_instance.this[*].public_ip
}

output "security_group_ids" {
  value = [aws_security_group.this.id]
}

output "security_group_id" {
  value = aws_security_group.this.id
}
