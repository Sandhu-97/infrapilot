variable "region" {
  type = string
}

variable "group_id" {
  type = string
}

variable "instance_count" {
  type = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 5
    error_message = "instance_count must be between 1 and 5."
  }
}

variable "instance_type" {
  type = string

  validation {
    condition     = contains(["t3.micro", "t3.small"], var.instance_type)
    error_message = "instance_type must be t3.micro or t3.small."
  }
}

variable "volume_gb" {
  type = number

  validation {
    condition     = var.volume_gb >= 8 && var.volume_gb <= 16
    error_message = "volume_gb must be between 8 and 16."
  }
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

variable "profiles" {
  type = any
}
