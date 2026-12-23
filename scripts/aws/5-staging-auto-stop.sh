#!/usr/bin/env bash
# Stops the staging server every day at 22:00 Vietnam time (EventBridge Scheduler).
source "$(dirname "$0")/common.sh"
role=aoi-staging-stop-role
instance=$(aws ec2 describe-instances --filters Name=tag:Name,Values=aoi-staging Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[0].Instances[0].InstanceId' --output text)
[[ $instance == i-* ]] || { echo "aoi-staging does not exist" >&2; exit 1; }

aws iam create-role --role-name "$role" --description "Lets EventBridge Scheduler stop the AOI staging server" --tags Key=project,Value=aoi Key=aoi:env,Value=staging \
  --assume-role-policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Principal\":{\"Service\":\"scheduler.amazonaws.com\"},\"Action\":\"sts:AssumeRole\",\"Condition\":{\"StringEquals\":{\"aws:SourceAccount\":\"$ACCOUNT\"}}}]}" >/dev/null
aws iam put-role-policy --role-name "$role" --policy-name stop-staging \
  --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"ec2:StopInstances\",\"Resource\":\"arn:aws:ec2:$AWS_REGION:$ACCOUNT:instance/$instance\"}]}"

target="{\"Arn\":\"arn:aws:scheduler:::aws-sdk:ec2:stopInstances\",\"RoleArn\":\"arn:aws:iam::$ACCOUNT:role/$role\",\"Input\":\"{\\\"InstanceIds\\\":[\\\"$instance\\\"]}\",\"RetryPolicy\":{\"MaximumRetryAttempts\":3,\"MaximumEventAgeInSeconds\":3600}}"
# A new role takes a few seconds before the scheduler can use it.
for _ in 1 2 3 4 5 6; do
  sleep 5
  if aws scheduler create-schedule --name aoi-staging-stop-22h --description "Stop AOI staging at 22:00 Vietnam time" \
    --schedule-expression 'cron(0 22 * * ? *)' --schedule-expression-timezone Asia/Ho_Chi_Minh \
    --flexible-time-window Mode=OFF --target "$target" >/dev/null; then
    echo "schedule aoi-staging-stop-22h"
    exit
  fi
done
echo "The schedule was not created" >&2
exit 1
