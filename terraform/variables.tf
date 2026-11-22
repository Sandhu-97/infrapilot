variable "region" {
  type = string
}

variable "group_id" {
  type = string
}

variable "group_name" {
  type = string
}

variable "instance_count" {
  type = number
}

variable "instance_type" {
  type = string
}

variable "volume_gb" {
  type = number
}

variable "inbound_rules" {
  type = list(object({
    port = number
    cidr = string
  }))
}

variable "vpc_id" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "key_pair_name" {
  type = string
}
