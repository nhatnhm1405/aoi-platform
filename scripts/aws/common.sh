# Shared settings, sourced by the other scripts in this folder.
set -euo pipefail
export AWS_PAGER="" AWS_REGION=ap-southeast-1 MSYS_NO_PATHCONV=1
cd "$(dirname "${BASH_SOURCE[0]}")"

# The AWS CLI prints CRLF on Windows.
aws() { command aws "$@" | tr -d '\r'; }

# Refuse to run on another AWS account that the CLI happens to be signed in to.
: "${AOI_AWS_ACCOUNT:?Set AOI_AWS_ACCOUNT to the 12-digit ID of the AOI account}"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
[[ $ACCOUNT == "$AOI_AWS_ACCOUNT" ]] || { echo "Signed in to another AWS account, stopping." >&2; exit 1; }

# Sets ENVIRONMENT (staging, production) and NAME, the prefix of resource names.
set_environment() {
  case "${1:-}" in
    staging) ENVIRONMENT=staging NAME=aoi-staging ;;
    production) ENVIRONMENT=production NAME=aoi-prod ;;
    *) echo "Usage: $0 staging|production" >&2; exit 1 ;;
  esac
}

# tags <resource type> <name> [environment]: value for --tag-specifications
tags() { echo "ResourceType=$1,Tags=[{Key=Name,Value=$2},{Key=project,Value=aoi}${3:+,{Key=aoi:env,Value=$3\}}]"; }
