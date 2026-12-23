#!/bin/bash
# First boot of an AOI server: data volume, swap, Docker, AWS CLI.
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive
# The data volume is the only disk that is not the root disk. Format it only when blank.
ROOT=$(lsblk -no PKNAME "$(findmnt -no SOURCE /)" | head -1)
DEV=""
for i in $(seq 60); do
  DEV=$(lsblk -dnpo NAME,TYPE | awk -v r="/dev/$ROOT" '$2=="disk" && $1!=r {print $1; exit}')
  [ -n "$DEV" ] && break; sleep 2
done
[ -n "$DEV" ]
[ -n "$(blkid -o value -s TYPE "$DEV" || true)" ] || mkfs.ext4 -L aoi-data "$DEV"
mkdir -p /data/aoi
echo "UUID=$(blkid -o value -s UUID "$DEV") /data/aoi ext4 defaults,nofail 0 2" >> /etc/fstab
mount /data/aoi
mkdir -p /data/aoi/postgres /data/aoi/cvs /data/aoi/certificates
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
snap install aws-cli --classic
touch /var/lib/aoi-setup-done
