# AOI - Runbook

What to do when running AOI on AWS. Setup, deploy and rollback are in [deployment.md](./deployment.md).

Commands run on the server: EC2 console > select the instance > **Connect** > **Session Manager**, then:

```bash
sudo -i
cd /opt/aoi
alias dc='docker compose -f compose.yml -f compose.deploy.yml'
```

Restarting the backend cuts interviews in progress. Do it when no interview is running.

## Start and stop

* EC2 console > select the instance > **Instance state** > **Start** or **Stop**. The app starts by itself.
* Staging stops every day at 22:00 Vietnam time.
* Check: `https://<domain>/api/v1/utils/health-check/` returns 200. It returns 503 when the database is unreachable.

## View logs

* CloudWatch > **Log groups** > `/aoi/<environment>`, one stream per container.
* On the server: `dc ps`, then `dc logs --tail 100 backend`.
* Deploy log: `/var/log/aoi-deploy.log`.

## Change a secret

Edit the value in Parameter Store under `/aoi/<environment>/`, then run the Deploy workflow. Never put values in the repository, an issue or a chat.

| Secret | Notes |
|---|---|
| `GEMINI_API_KEY` | Create the new key first, delete the old one after the deploy works |
| `SECRET_KEY` | Everyone must sign in again. Candidate links keep working |
| `POSTGRES_PASSWORD` | Not tested yet. Change it in the database first: `dc exec db psql -U postgres -d app`, then `\password postgres`. Then edit the parameter and deploy at once |
| `FIRST_SUPERUSER_PASSWORD` | Used only to create the first account. Later, change the password in the app |

## Evaluation is stuck or failed

* **Failed:** open the session and select **Retry evaluation**.
* **Processing:** the backend tries again every minute, so wait a few minutes. If it does not move, run `dc restart backend`. On startup, unfinished evaluations become failed, then select **Retry evaluation**.
* The reason is in the backend log: search for `Evaluation`.

## Gemini is down or out of quota

Interviews continue with less:

| Part | What happens |
|---|---|
| Question audio | The question is shown as text |
| Voice answers | The candidate types the answer |
| Follow-up questions | Skipped, the next question is asked |
| Evaluation | Becomes failed, retry it later |
| Question suggestions | Unavailable, HR writes the questions |

Search the backend log for `Gemini` to see the error. For an invalid key, change `GEMINI_API_KEY`. For a quota error, wait for the reset.

## VieNeu is down

Questions are shown as text and the interview continues. To return to Gemini speech, set `AI_TTS_PROVIDER=gemini` in `/opt/aoi/.env`, then run `dc up -d backend`.

## Backups

| Backup | When | Kept |
|---|---|---|
| EBS snapshot of the staging data disk | Sunday 23:00 Vietnam time | 2 |
| Database dump in `/data/aoi/backups` | Before each deploy, not on rollback | 5 |

The snapshot holds the database, the CVs and the certificates. Data Lifecycle Manager picks the disk by its tag `aoi:backup=staging`. The dumps are on the same disk, so they do not help if that disk is lost.

## Restore from a snapshot

Steps 1 to 5 and 7 were tested on staging on 2026-12-29. Step 6 has not been tested.

1. EC2 > **Snapshots** > select one > **Create volume from snapshot**: `gp3`, `ap-southeast-1a`, tag `Name=restore-test`.
2. Attach the volume to the server as `/dev/sdg`.
3. Find the new disk with `lsblk` (the 10G one without `/data/aoi`, usually `nvme2n1`) and mount it:

   ```bash
   mkdir -p /mnt/restore && mount /dev/nvme2n1 /mnt/restore
   ```

4. Start a temporary database from it and check the data:

   ```bash
   docker run -d --name restore-test --network none -v /mnt/restore/postgres:/var/lib/postgresql $(docker inspect -f '{{.Image}}' aoi-db-1)
   docker exec restore-test psql -U postgres -d app -c "select (select count(*) from users) users, (select count(*) from candidates) candidates, (select count(*) from interview_sessions) sessions"
   ls -l /mnt/restore/cvs
   ```

5. Remove the temporary database: `docker stop restore-test && docker rm restore-test`.
6. Only to replace the live data. Everything after the snapshot is lost, and the old data is kept in the `.old` folders:

   ```bash
   dc stop backend db
   mv /data/aoi/postgres /data/aoi/postgres.old
   mv /data/aoi/cvs /data/aoi/cvs.old
   cp -a /mnt/restore/postgres /mnt/restore/cvs /data/aoi/
   dc up -d --force-recreate db backend
   ```

7. Run `umount /mnt/restore`, then detach and delete the `restore-test` volume. Do this **before the server stops**: the copy has the same disk ID as the real one, so the server could mount the wrong disk at the next start.
