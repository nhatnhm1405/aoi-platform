# AOI - Deployment on AWS

AOI runs on AWS in two environments, each on its own EC2 instance with Docker Compose. The design was approved in issue #101 (draft `docs/aoi-aws-deploy/AOI-deployment-aws.md` in the docs repo).

| Environment | Instance | `DOMAIN` | Log group |
|---|---|---|---|
| production | `t3.small`, runs 24/7 | `aoiplatform.io.vn` | `/aoi/production` |
| staging | `t3.small`, stopped when idle | `staging.aoiplatform.io.vn` | `/aoi/staging` |

Each instance runs three containers from `compose.yml` + `compose.deploy.yml`:

* `proxy`: Traefik, the only container with open ports (80 and 443). It gets the Let's Encrypt certificate with the TLS challenge and redirects HTTP to HTTPS.
* `backend`: FastAPI, serving the API, the live answer WebSocket and the built React frontend on the same domain.
* `db`: PostgreSQL 18.

Adminer, Mailpit and Playwright exist only in `compose.override.yml`, which is for local development. Always pass both files explicitly, so the override file is never loaded on a server.

The automated deploy workflow comes in #106. Until then, deploy by hand as below.

## Create the AWS infrastructure

The scripts in [`scripts/aws`](./scripts/aws) create everything in region `ap-southeast-1`. Staging was created on 2026-12-23 with the same commands, before they were tidied into these scripts; production does not exist yet.

### Account

Done once in the AWS console:

1. Root user: MFA on, no access keys, and **IAM user and role access to Billing information** activated under **Account**.
2. IAM group `aoi-admins` with the `AdministratorAccess` policy, and one IAM user in it with console access and MFA. Do not create access keys.
3. The account stays on the **Free plan**: nothing is charged to the card, but AWS closes the account on 2027-03-14 or when the credits run out, whichever comes first. Before that, take a final backup, or upgrade to the Paid plan to keep AOI running. The Free plan offers `t3.small` but not `t3.medium`.

On your computer, with AWS CLI v2 (Git Bash on Windows), sign in with that IAM user and name the account. The scripts stop if the CLI is signed in to any other account:

```bash
aws login
export AOI_AWS_ACCOUNT=<12-digit account ID>
```

### Scripts

Run them in this order. Steps 2 to 4 run once per environment, with `staging` or `production`.

| Step | Command | Creates |
|---|---|---|
| 1 | `AOI_ALERT_EMAIL=<email> scripts/aws/1-budget-network.sh` | Budget `aoi-monthly` (email at 50, 80 and 100 USD, before credits), VPC, public subnet, Security Groups that open only 80 and 443 |
| 2 | `scripts/aws/2-role-logs-registry.sh staging` | Log group (14 days), instance role, ECR repository `aoi-backend` (10 newest images) |
| 3 | `pwsh scripts/aws/3-set-secrets.ps1 -Environment staging` | The variables under `/aoi/staging/` in Parameter Store. Asks for the HR admin email and the Gemini key, generates the passwords |
| 4 | `scripts/aws/4-server.sh staging` | **Costs money.** EC2 instance, encrypted root and data disks, Elastic IP |
| 5 | `scripts/aws/5-staging-auto-stop.sh` | Stops staging every day at 22:00 Vietnam time |

* The scripts do not resume. If one stops halfway, check the console before running it again. Step 3 is the exception: it skips names that already exist.
* On first boot, `user-data.sh` mounts the data disk at `/data/aoi`, adds 2 GB of swap and installs Docker and the AWS CLI. It is finished when `/var/lib/aoi-setup-done` exists.
* After step 4, add an `A` record at Cloudflare for the environment's domain with the Elastic IP that the script prints, in **DNS only** mode (grey cloud).
* The instance role reads only its own `/aoi/<environment>/` parameters. Do not attach `AmazonSSMManagedInstanceCore`: it can read all of them.

### Connect to a server

There is no SSH. In the EC2 console, select the instance, then **Connect** > **Session Manager**.

### Costs

On-demand prices in Singapore, checked on 2026-12-23, before tax:

| USD per month | Staging (180 hours) | Production (24/7) |
|---|---|---|
| EC2 `t3.small` (0.0264 per hour) | 4.8 | 19.3 |
| EBS gp3 (0.096 per GB) | 2.9 | 4.8 |
| Public IPv4 (0.005 per hour) | 3.7 | 3.7 |
| Snapshots, logs, images (estimate) | about 1 | about 3 |
| **Total** | **about 12** | **about 31** |

A stopped instance still pays for its disks and its IP, about 6.5 USD per month for staging.

Whether 2 GB of RAM is enough for interviews is measured on staging in #107. To change the size later, stop the instance, change its type and start it again; the disks and the IP stay. `t3.medium` (4 GB) costs about 19 USD more per month and needs the Paid plan.

### Not created yet

* Production (steps 2 to 4 and its `A` record).
* EBS snapshots with Data Lifecycle Manager: production daily (keep 7), staging weekly (keep 2).
* The `StatusCheckFailed_System` alarm with the recover action, for production.

## Before the first deploy

The scripts above set all of this up. Check it on the instance:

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
aws ssm get-parameters-by-path --region ap-southeast-1 --path /aoi/production/ --with-decryption \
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

Staging uses the same steps with its own `.env` (`DOMAIN=staging.aoiplatform.io.vn`, `AWS_LOG_GROUP=/aoi/staging`, its own secrets). It stops by itself at 22:00 Vietnam time; its data stays on the data EBS volume and its IP does not change. Start it before testing and stop it when done:

```bash
STAGING=$(aws ec2 describe-instances --region ap-southeast-1 --filters Name=tag:Name,Values=aoi-staging Name=instance-state-name,Values=running,stopped --query 'Reservations[0].Instances[0].InstanceId' --output text)
aws ec2 start-instances --region ap-southeast-1 --instance-ids "$STAGING"
aws ec2 stop-instances --region ap-southeast-1 --instance-ids "$STAGING"
```
