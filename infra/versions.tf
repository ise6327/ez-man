terraform {
  required_version = ">= 1.15"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.23"
    }
  }

  # The bucket name contains the AWS account ID, so it is passed in instead of committed:
  #   terraform init -backend-config="bucket=<state_bucket output of infra/bootstrap>"
  backend "s3" {
    key          = "ez-man/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true # lock file in S3; replaces the deprecated DynamoDB lock table
  }
}
