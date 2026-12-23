#!/usr/bin/env bash
# Run once: monthly budget with email alerts, VPC, subnet, Security Groups. Free.
source "$(dirname "$0")/common.sh"
: "${AOI_ALERT_EMAIL:?Set AOI_ALERT_EMAIL to the address for budget alerts}"
[[ $(aws ec2 describe-vpcs --filters Name=tag:Name,Values=aoi-vpc --query 'length(Vpcs)' --output text) == 0 ]] || { echo "aoi-vpc already exists" >&2; exit 1; }

# IncludeCredit=false: count costs paid by AWS credits too, or the budget shows 0.
notifications=""
for amount in 50 80 100; do
  notifications+="${notifications:+,}{\"Notification\":{\"NotificationType\":\"ACTUAL\",\"ComparisonOperator\":\"GREATER_THAN\",\"Threshold\":$amount,\"ThresholdType\":\"ABSOLUTE_VALUE\"},\"Subscribers\":[{\"SubscriptionType\":\"EMAIL\",\"Address\":\"$AOI_ALERT_EMAIL\"}]}"
done
aws budgets create-budget --region us-east-1 --account-id "$ACCOUNT" \
  --budget '{"BudgetName":"aoi-monthly","BudgetLimit":{"Amount":"100","Unit":"USD"},"TimeUnit":"MONTHLY","BudgetType":"COST","CostTypes":{"IncludeCredit":false,"IncludeRefund":false}}' \
  --notifications-with-subscribers "[$notifications]"
echo "budget aoi-monthly"

vpc=$(aws ec2 create-vpc --cidr-block 10.20.0.0/16 --tag-specifications "$(tags vpc aoi-vpc)" --query Vpc.VpcId --output text)
aws ec2 wait vpc-available --vpc-ids "$vpc"
aws ec2 modify-vpc-attribute --vpc-id "$vpc" --enable-dns-hostnames
subnet=$(aws ec2 create-subnet --vpc-id "$vpc" --cidr-block 10.20.1.0/24 --availability-zone ap-southeast-1a --tag-specifications "$(tags subnet aoi-public-a)" --query Subnet.SubnetId --output text)
gateway=$(aws ec2 create-internet-gateway --tag-specifications "$(tags internet-gateway aoi-igw)" --query InternetGateway.InternetGatewayId --output text)
aws ec2 attach-internet-gateway --internet-gateway-id "$gateway" --vpc-id "$vpc"
routes=$(aws ec2 create-route-table --vpc-id "$vpc" --tag-specifications "$(tags route-table aoi-public-rt)" --query RouteTable.RouteTableId --output text)
aws ec2 create-route --route-table-id "$routes" --destination-cidr-block 0.0.0.0/0 --gateway-id "$gateway" >/dev/null
aws ec2 associate-route-table --route-table-id "$routes" --subnet-id "$subnet" >/dev/null
echo "network $vpc"

for environment in staging production; do
  set_environment "$environment"
  group=$(aws ec2 create-security-group --group-name "$NAME-sg" --description "AOI $ENVIRONMENT: HTTP and HTTPS only" --vpc-id "$vpc" --tag-specifications "$(tags security-group "$NAME-sg" "$ENVIRONMENT")" --query GroupId --output text)
  aws ec2 authorize-security-group-ingress --group-id "$group" --ip-permissions \
    'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTP}],Ipv6Ranges=[{CidrIpv6=::/0,Description=HTTP}]' \
    'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTPS}],Ipv6Ranges=[{CidrIpv6=::/0,Description=HTTPS}]' >/dev/null
  echo "security group $NAME-sg"
done
