#!/usr/bin/env bash
# Creates the EC2 instance, its two encrypted disks and an Elastic IP. COSTS MONEY.
# Add --dry-run to let AWS check the request without creating anything.
source "$(dirname "$0")/common.sh"
set_environment "${1:-}"
case "$ENVIRONMENT" in
  staging) type=t3.small root_gb=20 data_gb=10 ;;
  production) type=t3.medium root_gb=30 data_gb=20 ;;
esac

if [[ ${2:-} != --dry-run ]]; then
  existing=$(aws ec2 describe-instances --filters "Name=tag:Name,Values=$NAME" Name=instance-state-name,Values=pending,running,stopping,stopped --query 'length(Reservations)' --output text)
  [[ $existing == 0 ]] || { echo "$NAME already exists" >&2; exit 1; }
fi
image=$(aws ssm get-parameters --names /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query 'Parameters[0].Value' --output text)
subnet=$(aws ec2 describe-subnets --filters Name=tag:Name,Values=aoi-public-a --query 'Subnets[0].SubnetId' --output text)
group=$(aws ec2 describe-security-groups --filters "Name=group-name,Values=$NAME-sg" --query 'SecurityGroups[0].GroupId' --output text)

# CpuCredits=standard: no extra charge for long CPU load.
# Hop limit 1: containers cannot reach the instance role's credentials.
# The data disk (/dev/sdf) is kept when the instance is terminated.
instance=$(aws ec2 run-instances ${2:+"$2"} --image-id "$image" --instance-type "$type" \
  --subnet-id "$subnet" --security-group-ids "$group" --associate-public-ip-address \
  --iam-instance-profile "Name=$NAME-ec2-role" --credit-specification CpuCredits=standard \
  --metadata-options HttpTokens=required,HttpPutResponseHopLimit=1,HttpEndpoint=enabled \
  --block-device-mappings \
    "DeviceName=/dev/sda1,Ebs={VolumeSize=$root_gb,VolumeType=gp3,Encrypted=true,DeleteOnTermination=true}" \
    "DeviceName=/dev/sdf,Ebs={VolumeSize=$data_gb,VolumeType=gp3,Encrypted=true,DeleteOnTermination=false}" \
  --user-data file://user-data.sh \
  --tag-specifications "$(tags instance "$NAME" "$ENVIRONMENT")" "$(tags volume "$NAME" "$ENVIRONMENT")" \
  --query 'Instances[0].InstanceId' --output text)
echo "instance $instance"
aws ec2 wait instance-running --instance-ids "$instance"

address=$(aws ec2 allocate-address --domain vpc --tag-specifications "$(tags elastic-ip "$NAME-eip" "$ENVIRONMENT")" --query AllocationId --output text)
aws ec2 associate-address --instance-id "$instance" --allocation-id "$address" >/dev/null
echo "Elastic IP $(aws ec2 describe-addresses --allocation-ids "$address" --query 'Addresses[0].PublicIp' --output text)"
