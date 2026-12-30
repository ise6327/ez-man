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

variable "image_tag" {
  description = "Tag of the API image in ECR (the git commit it was built from)"
  type        = string
}

variable "llm_model" {
  description = "Gemini model that answers questions"
  type        = string
}

variable "embed_model" {
  description = "Gemini embedding model; must be the one the manuals were ingested with"
  type        = string
}

variable "alert_email" {
  description = "Where to send alarm emails; empty means the alarm only shows in CloudWatch"
  type        = string
  default     = ""
}
