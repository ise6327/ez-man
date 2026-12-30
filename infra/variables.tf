variable "region" {
  description = "AWS region; Singapore, close to the user and to the Neon database"
  type        = string
  default     = "ap-southeast-1"
}

variable "environment" {
  description = "Environment name, used in resource names and tags"
  type        = string
  default     = "dev"
}
