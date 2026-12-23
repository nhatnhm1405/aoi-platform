#!/usr/bin/env bash
# Per environment: log group, instance role; the shared ECR repository on the first run.
source "$(dirname "$0")/common.sh"
set_environment "${1:-}"
role=$NAME-ec2-role

# Written by hand instead of AmazonSSMManagedInstanceCore: that managed policy can
# read every parameter, so staging could read the production secrets.
parameters="arn:aws:ssm:$AWS_REGION:$ACCOUNT:parameter/aoi/$ENVIRONMENT"
policy=$(cat <<JSON
{"Version":"2012-10-17","Statement":[
{"Sid":"SessionManagerAgent","Effect":"Allow","Action":["ssm:UpdateInstanceInformation","ssm:ListAssociations","ssm:ListInstanceAssociations","ssm:DescribeAssociation","ssm:GetDocument","ssm:DescribeDocument","ssm:GetManifest","ssm:PutInventory","ssm:PutComplianceItems","ssm:PutConfigurePackageResult","ssm:UpdateAssociationStatus","ssm:UpdateInstanceAssociationStatus","ssmmessages:CreateControlChannel","ssmmessages:CreateDataChannel","ssmmessages:OpenControlChannel","ssmmessages:OpenDataChannel","ec2messages:AcknowledgeMessage","ec2messages:DeleteMessage","ec2messages:FailMessage","ec2messages:GetEndpoint","ec2messages:GetMessages","ec2messages:SendReply"],"Resource":"*"},
{"Sid":"OwnParameters","Effect":"Allow","Action":["ssm:GetParameter","ssm:GetParameters","ssm:GetParametersByPath"],"Resource":["$parameters","$parameters/*"]},
{"Sid":"DecryptOwnParameters","Effect":"Allow","Action":"kms:Decrypt","Resource":"*","Condition":{"StringEquals":{"kms:ViaService":"ssm.$AWS_REGION.amazonaws.com"},"StringLike":{"kms:EncryptionContext:PARAMETER_ARN":"$parameters/*"}}},
{"Sid":"EcrLogin","Effect":"Allow","Action":"ecr:GetAuthorizationToken","Resource":"*"},
{"Sid":"EcrPull","Effect":"Allow","Action":["ecr:BatchCheckLayerAvailability","ecr:BatchGetImage","ecr:GetDownloadUrlForLayer"],"Resource":"arn:aws:ecr:$AWS_REGION:$ACCOUNT:repository/aoi-backend"},
{"Sid":"OwnLogs","Effect":"Allow","Action":["logs:CreateLogStream","logs:DescribeLogStreams","logs:PutLogEvents"],"Resource":"arn:aws:logs:$AWS_REGION:$ACCOUNT:log-group:/aoi/$ENVIRONMENT:*"}
]}
JSON
)
if [[ ${2:-} == --print-policy ]]; then echo "$policy"; exit; fi

aws logs create-log-group --log-group-name "/aoi/$ENVIRONMENT" --tags "project=aoi,aoi:env=$ENVIRONMENT"
aws logs put-retention-policy --log-group-name "/aoi/$ENVIRONMENT" --retention-in-days 14
echo "log group /aoi/$ENVIRONMENT"

if ! aws ecr describe-repositories --repository-names aoi-backend >/dev/null 2>&1; then
  aws ecr create-repository --repository-name aoi-backend --image-scanning-configuration scanOnPush=true --tags Key=project,Value=aoi >/dev/null
  aws ecr put-lifecycle-policy --repository-name aoi-backend --lifecycle-policy-text '{"rules":[{"rulePriority":1,"description":"Keep the 10 newest images","selection":{"tagStatus":"any","countType":"imageCountMoreThan","countNumber":10},"action":{"type":"expire"}}]}' >/dev/null
  echo "ECR repository aoi-backend"
fi

aws iam create-role --role-name "$role" --description "EC2 instance role for AOI $ENVIRONMENT" --tags Key=project,Value=aoi "Key=aoi:env,Value=$ENVIRONMENT" \
  --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
aws iam put-role-policy --role-name "$role" --policy-name "aoi-$ENVIRONMENT-instance" --policy-document "$policy"
aws iam create-instance-profile --instance-profile-name "$role" --tags Key=project,Value=aoi "Key=aoi:env,Value=$ENVIRONMENT" >/dev/null
aws iam add-role-to-instance-profile --instance-profile-name "$role" --role-name "$role"
echo "role $role"
