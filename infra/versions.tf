terraform {
  required_version = ">= 1.6"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }

  # Configure a remote backend (S3 + DynamoDB lock) before using this in a team.
  # backend "s3" {
  #   bucket         = "your-tf-state-bucket"
  #   key            = "nba-mcp-server/terraform.tfstate"
  #   region         = "us-east-1"
  #   dynamodb_table = "terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "nba-mcp-server"
      ManagedBy = "terraform"
    }
  }
}
