# AOI - Deployment on AWS

AOI runs on AWS in two environments, each on its own EC2 instance with Docker Compose. The design was approved in issue #101 (draft `docs/aoi-aws-deploy/AOI-deployment-aws.md` in the docs repo).

| Environment | Instance | `DOMAIN` | Log group |
|---|---|---|---|
| production | `t3.medium`, runs 24/7 | `aoiplatform.io.vn` | `/aoi/production` |
| staging | `t3.small`, stopped when idle | `staging.aoiplatform.io.vn` | `/aoi/staging` |

Each instance runs three containers from `compose.yml` + `compose.deploy.yml`:

* `proxy`: Traefik, the only container with open ports (80 and 443). It gets the Let's Encrypt certificate with the TLS challenge and redirects HTTP to HTTPS.
* `backend`: FastAPI, serving the API, the live answer WebSocket and the built React frontend on the same domain.
* `db`: PostgreSQL 18.

Adminer, Mailpit and Playwright exist only in `compose.override.yml`, which is for local development. Always pass both files explicitly, so the override file is never loaded on a server.

The AWS resources (VPC, Security Group, EC2, EBS, Elastic IP, IAM roles, Parameter Store, ECR, log groups, Budgets) are created in #105, and the automated deploy workflow comes in #106. Until then, deploy by hand as below.

## Before the first deploy

On the instance (connect with SSM Session Manager; there is no SSH):

1. Docker Engine and the Compose plugin are installed.
2. The data EBS volume is mounted at `/data/aoi` (the `AOI_DATA_DIR` default) and listed in `/etc/fstab`. Create its folders once:

   ```bash
   sudo mkdir -p /data/aoi/postgres /data/aoi/cvs /data/aoi/certificates
   ```

   PostgreSQL data, uploaded CVs and the TLS certificates live there, so replacing the instance or its root volume keeps them.
3. The instance role can write to the log group (`logs:CreateLogStream`, `logs:PutLogEvents`) and read its own parameters (`ssm:GetParametersByPath` on `/aoi/<environment>/`, with `kms:Decrypt` for SecureString). The log group exists: the `awslogs` driver does not create it.
4. At Cloudflare, an `A` record points `DOMAIN` to the instance's Elastic IP, in **DNS only** mode (grey cloud). The TLS challenge needs a direct connection to Traefik.

## Environment file

The server keeps an `.env` file next to the compose files, readable only by root. Its variables are listed in the commented production section of [`.env.example`](./.env.example). Real values live in SSM Parameter Store under `/aoi/<environment>/` and are never committed.

Write the file from Parameter Store (production shown; use `staging` for staging):

```bash
aws ssm get-parameters-by-path --path /aoi/production/ --with-decryption \
  --query 'Parameters[].[Name,Value]' --output text \
  | sed -E 's#^/aoi/production/([^\t]+)\t#\1=#' | sudo tee .env > /dev/null
sudo chmod 600 .env
```

Things to check in `.env`:

* `FASTAPI_ENV` is not set, so development-only routes such as `/dev/ai` stay off.
* `SMTP_HOST` and `EMAILS_FROM_EMAIL` are empty: v1.0.0 sends no email, HR shares the candidate link.
* `AI_PROVIDER=gemini` with `GEMINI_API_KEY`, and `AI_TTS_PROVIDER=gemini` (Gemini TTS on the free tier; questions are shown as text when its daily quota runs out).

## First deploy

From a checkout of the release to deploy (until #106 provides images in ECR, they are built on the instance):

```bash
git clone https://github.com/nhatnhm1405/aoi-platform.git /opt/aoi
cd /opt/aoi
git checkout <release tag or main>
# write .env here, as above
docker compose -f compose.yml -f compose.deploy.yml build
docker compose -f compose.yml -f compose.deploy.yml run --rm backend bash scripts/prestart.sh
docker compose -f compose.yml -f compose.deploy.yml up -d
```

`scripts/prestart.sh` applies the database migrations (`alembic upgrade head`) and creates the first HR admin from `FIRST_SUPERUSER` and `FIRST_SUPERUSER_PASSWORD` if it does not exist yet.

Check:

```bash
docker compose -f compose.yml -f compose.deploy.yml ps
curl -fsS https://<DOMAIN>/api/v1/utils/health-check/
```

Then open `https://<DOMAIN>` and sign in as the HR admin. The first HTTPS request can take a few seconds while Traefik gets the certificate.

## Update

Restarting the backend cuts interviews in progress, so update when no interview is running.

```bash
cd /opt/aoi
git fetch --tags
git checkout <new release tag>
docker compose -f compose.yml -f compose.deploy.yml build
docker compose -f compose.yml -f compose.deploy.yml exec -T db pg_dump -U postgres -Fc app | sudo tee /data/aoi/before-update.dump > /dev/null
docker compose -f compose.yml -f compose.deploy.yml run --rm backend bash scripts/prestart.sh
docker compose -f compose.yml -f compose.deploy.yml up -d
```

Take the `pg_dump` before `prestart.sh` whenever the release adds a migration (new files in `backend/app/alembic/versions/`).

## Rollback

* **No new migration in the release:** check out the previous tag, then `build` and `up -d` as above.
* **The release added migrations:** while the new code is still checked out, downgrade to the previous release's head, then switch the code:

  ```bash
  docker compose -f compose.yml -f compose.deploy.yml run --rm backend alembic downgrade <previous head revision>
  git checkout <previous release tag>
  docker compose -f compose.yml -f compose.deploy.yml build
  docker compose -f compose.yml -f compose.deploy.yml up -d
  ```

* **Data is damaged:** stop the backend, restore the dump taken before the update with `pg_restore --clean`, then start the previous release. Daily EBS snapshots and nightly `pg_dump` copies in S3 (#108) cover older points in time.

## Logs

Container logs go to CloudWatch Logs, one stream per container, in the environment's log group. `docker compose logs` still works on the instance.

* Traefik writes its access log as JSON without the request path, because candidate links carry the session token in `/join/<token>`.
* The backend logs request paths with that token replaced by `<hidden>`.

## Text to speech for a demo

Gemini TTS on the free tier is the default. For a demo with VieNeu-TTS on the owner's laptop through Cloudflare Tunnel (#116), set in `.env`:

```bash
AI_TTS_PROVIDER=vieneu
VIENEU_URL=https://tts.aoiplatform.io.vn
```

then run `docker compose -f compose.yml -f compose.deploy.yml up -d backend`. Switch back to `AI_TTS_PROVIDER=gemini` after the demo.

## Staging

Staging uses the same steps with its own `.env` (`DOMAIN=staging.aoiplatform.io.vn`, `AWS_LOG_GROUP=/aoi/staging`, its own secrets). Stop the instance when it is not in use; its data stays on the data EBS volume.
