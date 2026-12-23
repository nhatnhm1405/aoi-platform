#!/usr/bin/env bash
# Run once: lets .github/workflows/deploy.yml deploy without stored AWS keys. Free.
source "$(dirname "$0")/common.sh"
issuer=token.actions.githubusercontent.com
# The repository uses GitHub's immutable subject format, with the owner and
# repository IDs. Read it again if the repository is recreated or transferred:
#   gh api repos/nhatnhm1405/aoi-platform/actions/oidc/customization/sub
subject=repo:nhatnhm1405@187357833/aoi-platform@1451060806

if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "arn:aws:iam::$ACCOUNT:oidc-provider/$issuer" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider --url "https://$issuer" --client-id-list sts.amazonaws.com --tags Key=project,Value=aoi >/dev/null
  echo "OIDC provider"
fi
# Images are tagged with their commit; a tag can never be overwritten.
aws ecr put-image-tag-mutability --repository-name aoi-backend --image-tag-mutability IMMUTABLE >/dev/null

for environment in staging production; do
  branch=${environment/production/main}
  role=aoi-github-deploy-$environment
  trust=$(cat <<JSON
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Federated":"arn:aws:iam::$ACCOUNT:oidc-provider/$issuer"},"Action":"sts:AssumeRoleWithWebIdentity","Condition":{"StringEquals":{"$issuer:aud":"sts.amazonaws.com","$issuer:sub":"$subject:ref:refs/heads/$branch"}}}]}
JSON
)
  policy=$(cat <<JSON
{"Version":"2012-10-17","Statement":[
{"Sid":"EcrLogin","Effect":"Allow","Action":"ecr:GetAuthorizationToken","Resource":"*"},
{"Sid":"EcrPush","Effect":"Allow","Action":["ecr:BatchCheckLayerAvailability","ecr:BatchGetImage","ecr:CompleteLayerUpload","ecr:InitiateLayerUpload","ecr:PutImage","ecr:UploadLayerPart"],"Resource":"arn:aws:ecr:$AWS_REGION:$ACCOUNT:repository/aoi-backend"},
{"Sid":"RunShellScript","Effect":"Allow","Action":"ssm:SendCommand","Resource":"arn:aws:ssm:$AWS_REGION::document/AWS-RunShellScript"},
{"Sid":"OnOwnServers","Effect":"Allow","Action":"ssm:SendCommand","Resource":"arn:aws:ec2:$AWS_REGION:$ACCOUNT:instance/*","Condition":{"StringEquals":{"ssm:resourceTag/aoi:env":"$environment"}}},
{"Sid":"ReadResults","Effect":"Allow","Action":["ssm:DescribeInstanceInformation","ssm:ListCommandInvocations"],"Resource":"*"}
]}
JSON
)
  aws iam create-role --role-name "$role" --description "GitHub Actions deploy to AOI $environment" --assume-role-policy-document "$trust" --tags Key=project,Value=aoi "Key=aoi:env,Value=$environment" >/dev/null
  aws iam put-role-policy --role-name "$role" --policy-name "deploy-$environment" --policy-document "$policy"
  echo "role $role"
done
