#!/usr/bin/env bash
# Runs on the AOI server as root, sent by .github/workflows/deploy.yml through
# SSM Run Command. Expects ENVIRONMENT, BACKEND_IMAGE and ROLLBACK (true/false).
# The repository and its workflow logs are public: only step names are printed,
# everything else goes to /var/log/aoi-deploy.log on the server.
set -euo pipefail
umask 077
export PATH="$PATH:/snap/bin" AWS_DEFAULT_REGION=ap-southeast-1
: "${ENVIRONMENT:?}" "${BACKEND_IMAGE:?}" "${ROLLBACK:?}"
cd /opt/aoi
exec 3>&1 >>/var/log/aoi-deploy.log 2>&1

step() { echo "$*" >&3; echo "== $(date '+%F %T') $*"; }
compose() { docker compose -f compose.yml -f compose.deploy.yml "$@"; }
registry=${BACKEND_IMAGE%%/*}
finish() {
  local code=$?
  docker logout "$registry" || true
  rm -f .env.new
  if [[ $code != 0 ]]; then step "FAILED. Details: /var/log/aoi-deploy.log on the server"; fi
}
trap finish EXIT

step "Write .env from Parameter Store"
mountpoint -q /data/aoi
aws ssm get-parameters-by-path --path "/aoi/$ENVIRONMENT/" --with-decryption --query 'Parameters[].[Name,Value]' --output text \
  | sed -E "s#^/aoi/$ENVIRONMENT/([^\t]+)\t(.*)\$#\1='\2'#" > .env.new
grep -q '^SECRET_KEY=' .env.new
echo "BACKEND_IMAGE='$BACKEND_IMAGE'" >> .env.new
mv .env.new .env

step "Pull images"
aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
compose pull

step "Start the database"
compose up -d --wait --wait-timeout 120 db

if [[ $ROLLBACK == true ]]; then
  step "Rollback: keep the database as it is"
else
  step "Back up the database"
  mkdir -p /data/aoi/backups
  backup=/data/aoi/backups/$(date -u +%Y%m%dT%H%M%SZ)-before-${BACKEND_IMAGE##*:}.dump
  compose exec -T db pg_dump -U postgres -Fc app > "$backup.part"
  mv "$backup.part" "$backup"
  find /data/aoi/backups -name '*-before-*.dump' | sort | head -n -5 | xargs -r rm --

  step "Apply migrations"
  compose run --rm backend bash scripts/prestart.sh
fi

step "Restart services"
compose up -d --no-build --remove-orphans --wait --wait-timeout 180
docker image prune -af
step "Done"
