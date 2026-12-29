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

Deploys are started by hand with the GitHub Actions workflow [`deploy.yml`](./.github/workflows/deploy.yml), see [Deploy](#deploy).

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
| 6 | `scripts/aws/6-github-deploy.sh` | Roles `aoi-github-deploy-staging` and `aoi-github-deploy-production` for the deploy workflow (GitHub OIDC, no stored keys); image tags in ECR become immutable |

* The scripts do not resume. If one stops halfway, check the console before running it again. Step 3 is the exception: it skips names that already exist.
* On first boot, `user-data.sh` mounts the data disk at `/data/aoi`, adds 2 GB of swap and installs Docker and the AWS CLI. It is finished when `/var/lib/aoi-setup-done` exists.
* After step 4, add an `A` record at Cloudflare for the environment's domain with the Elastic IP that the script prints, in **DNS only** mode (grey cloud).
* After step 6, store the account ID as a GitHub Actions secret, so it is masked in the public workflow logs: `gh secret set AWS_ACCOUNT_ID --body "$AOI_AWS_ACCOUNT"`.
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
* Daily EBS snapshots of the production data disk with Data Lifecycle Manager (keep 7). Staging already has weekly ones (keep 2).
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

Each deploy writes `/opt/aoi/.env` again from Parameter Store (`/aoi/<environment>/`), readable only by root. To change a value, edit the parameter, then deploy: edits made in the file are lost at the next deploy. The variables are listed in the commented production section of [`.env.example`](./.env.example). Real values are never committed.

* `FASTAPI_ENV` is not set, so development-only routes such as `/dev/ai` stay off.
* `SMTP_HOST` and `EMAILS_FROM_EMAIL` are not set: v1.0.0 sends no email, HR shares the candidate link.
* `AI_PROVIDER=gemini` with `GEMINI_API_KEY`, and `AI_TTS_PROVIDER=gemini` (Gemini TTS on the free tier; questions are shown as text when its daily quota runs out).

## Deploy

Restarting the backend cuts interviews in progress, so deploy when no interview is running.

1. Merge the code into the environment's branch by pull request: `develop` into `staging`, then `staging` into `main`. Staging deploys only from `staging`, production only from `main`.
2. Start the server if it is stopped, and wait about a minute (see [Staging](#staging)).
3. On GitHub, open **Actions** > **Deploy** > **Run workflow**, choose the branch and the environment, and leave **rollback_commit** empty.

The workflow builds the image and pushes it to ECR with the commit as its tag, then runs [`scripts/deploy/server.sh`](./scripts/deploy/server.sh) on the server through SSM. That script writes `.env`, pulls the images, saves a database backup in `/data/aoi/backups` (the 5 newest are kept), runs `scripts/prestart.sh` and restarts the services. The workflow fails unless the health check returns 200.

`scripts/prestart.sh` applies the database migrations (`alembic upgrade head`) and creates the first HR admin from `FIRST_SUPERUSER` and `FIRST_SUPERUSER_PASSWORD` if it does not exist yet. If a migration fails, the previous version keeps running.

The workflow logs are public, so they show only the step names. Details are on the server in `/var/log/aoi-deploy.log`.

## Rollback

* **No new migration in the release:** run the workflow again with **rollback_commit** set to the commit of an earlier deploy (shown in the summary of its run). It starts that image again, without a build and without touching the database. ECR keeps the 10 newest images.
* **The release added migrations** (new files in `backend/app/alembic/versions/`): first downgrade the database to the earlier release's head revision, on the server while the new version is still installed, then run the workflow with **rollback_commit**:

  ```bash
  cd /opt/aoi
  sudo docker compose -f compose.yml -f compose.deploy.yml run --rm backend alembic downgrade <earlier head revision>
  ```

* **Data is damaged:** stop the backend, restore the dump taken before the deploy with `pg_restore --clean`, then roll back. EBS snapshots cover older points in time, see [runbook.md](./runbook.md).

## Logs

Container logs go to CloudWatch Logs, one stream per container, in the environment's log group. `docker compose logs` still works on the instance.

* Traefik writes its access log as JSON without the request path, because candidate links carry the session token in `/join/<token>`.
* The backend logs request paths with that token replaced by `<hidden>`.

## Text to speech for a demo

Gemini TTS on the free tier is the default. For a demo with VieNeu-TTS on the owner's laptop through Cloudflare Tunnel (#116), set in `/opt/aoi/.env` on the server:

```bash
AI_TTS_PROVIDER=vieneu
VIENEU_URL=https://tts.aoiplatform.io.vn
```

then run `sudo docker compose -f compose.yml -f compose.deploy.yml up -d backend` in `/opt/aoi`. The next deploy switches back to Gemini.

## Staging

Staging has its own parameters under `/aoi/staging/` and its own secrets. It stops by itself at 22:00 Vietnam time; its data stays on the data EBS volume and its IP does not change. Start it before testing and stop it when done:

```bash
STAGING=$(aws ec2 describe-instances --region ap-southeast-1 --filters Name=tag:Name,Values=aoi-staging Name=instance-state-name,Values=running,stopped --query 'Reservations[0].Instances[0].InstanceId' --output text)
aws ec2 start-instances --region ap-southeast-1 --instance-ids "$STAGING"
aws ec2 stop-instances --region ap-southeast-1 --instance-ids "$STAGING"
```
