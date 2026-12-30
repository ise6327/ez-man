provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project     = "ez-man"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
