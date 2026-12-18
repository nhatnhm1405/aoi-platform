# FastAPI Project - Backend

## Requirements

* [Docker](https://www.docker.com/).
* [uv](https://docs.astral.sh/uv/) for Python package and environment management.

## Local Development

Run the backend locally and connect it to PostgreSQL in Docker Compose.

From the project root, start PostgreSQL and Mailpit:

```console
$ docker compose up -d db mailpit
```

Then, from `./backend/`, install the dependencies, prepare the database, and start the development server:

```console
$ uv sync
$ uv run bash scripts/prestart.sh
$ uv run fastapi dev
```

The API is available at `http://localhost:8000`, with automatic interactive docs at `http://localhost:8000/docs`.

## General Workflow

Run backend commands from `./backend/` with `uv run`. Make sure your editor uses the Python interpreter at `.venv/bin/python` in the project root.

## Layer convention

Backend code under `./backend/app/` is split into five layers. A request goes down the list; each layer only calls the one below it.

| Layer | Folder | Responsibility |
| --- | --- | --- |
| Router | `api/routes/` | Declare endpoints, read the request, call one service method, return the result. No queries, no business rules. |
| Schema | `schemas/` | Request and response bodies (`*Create`, `*Update`, `*Public`) and shared `*Base` classes. Never imports from `models/`. |
| Model | `models/` | SQLModel classes with `table=True`, one file per table, matching DB v0.2 (`__tablename__` is explicit). Audit columns come from `AuditMixin` / `AuditRequiredCreatorMixin` in `models/base.py`; enums live in `models/enums.py`. Import every table in `models/__init__.py` so Alembic sees it. |
| Service | `services/` | Business rules and permission checks. Receives repositories through its constructor and raises `AppError` (an `HTTPException`) for rule violations. Never touches a `Session`. |
| Repository | `repositories/` | The only layer that uses the database `Session`: queries, `save`, `delete`. No business rules. |

Dependency injection is wired in `api/deps.py`: `get_db` provides the `Session`, which builds a repository, which builds a service. Routers declare the service they need (for example `user_service: UserServiceDep`). In tests, replace any of these with `app.dependency_overrides[...]`.

Admin and HR sign in with `POST /auth/login`; `GET /auth/me` returns the signed-in user and role. Every failed sign-in gets the same `401 INVALID_CREDENTIALS`. The token carries `role`, but it is not trusted: access follows the role in the database.

Access control lives in `api/deps.py`. `CurrentUser` is the signed-in Admin or HR; it is read from the database on every request, so a deactivated account (`deleted_at` set) gets `401`. `require_role(...)` lets only the listed roles in and answers `403 FORBIDDEN_ROLE` to the others. Roles do not include each other, so an endpoint both may read uses `require_role(UserRole.admin, UserRole.hr)`. A new endpoint without sign-in must be added to the public list in `tests/api/test_permissions.py`.

New errors use `AppError` from `core/errors.py`, which returns `{"detail": {"code", "message"}}` as in the API spec.

To add a feature, create a model, a schema, a repository and a service, add `get_*_repository` / `get_*_service` providers in `api/deps.py`, then write the router. Tests for a service live in `tests/services/`, tests for endpoints in `tests/api/routes/`.

The health check (`GET /api/v1/utils/health-check/`) runs `SELECT 1` through `SystemRepository` and returns `503` when PostgreSQL is unreachable.

### AI services

`services/ai/` is the only code that calls an AI provider (issue #10). Other services take an `AIService` (`AIServiceDep` in `api/deps.py`) for speech to text, text to speech, question suggestion and rephrasing, follow-up decisions and evaluation, and handle `AIUnavailableError` (provider failed after a limited retry) and `AIInvalidResponseError` (wrong structure). They never import the Gemini SDK.

`AI_PROVIDER` picks the implementation: `fake` (default) answers instantly and offline, and is what all tests use; `gemini` needs `GEMINI_API_KEY` in your local `.env`. The key stays in the backend and is never returned to the browser. Timeouts and retries are set per operation (`AI_STT_*`, `AI_QUESTION_*` for rephrasing and follow-ups, `AI_TTS_*`, and `AI_TIMEOUT_SECONDS` / `AI_MAX_RETRIES` for the rest). WAV audio without speech is never sent: `transcribe` returns an empty text, because the model invents words for silence; the model names and the single TTS voice are `GEMINI_*` settings in `core/config.py`. Each Gemini call logs its latency and token counts (never the prompt or answer).

#### VieNeu-TTS

With `AI_PROVIDER=gemini`, questions are read aloud by a [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) service on our own machine (issue #55); speech to text, questions and evaluation stay on Gemini. It needs an NVIDIA GPU with about 2 GB of free memory, and Docker. When the service fails or is off, the question is shown as text: there is no switch back to Gemini, and a service that cannot be reached is not tried again. To let Gemini speak instead, set `AI_TTS_PROVIDER=gemini` and restart the backend.

`compose.vieneu.yml` adds the service to the normal stack. Without that file everything else starts as before:

```console
$ docker compose -f compose.yml -f compose.override.yml -f compose.vieneu.yml up -d --wait
```

The service runs `scripts/vieneu_server.py`, takes about 85 s to start, and is on a network without internet. The backend reaches it at `VIENEU_URL` (default `http://vieneu:8000`) and asks for the voice `VIENEU_VOICE`.

`VIENEU_HOME` (default `D:/App/VieNeu`) must hold `gpu-venv/` (7.4 GB, the Python packages) and `hf/` (1.1 GB, the models). Nothing is downloaded at start, and the service refuses to start when a package differs from `scripts/vieneu_requirements.txt` or a model from the revisions in `compose.vieneu.yml`. The easiest way to set up another machine is to copy both folders. To rebuild them instead (not tried yet: versions are pinned, file hashes are not), with the image named in `compose.vieneu.yml`:

```console
$ docker run --rm -it -v "$VIENEU_HOME/gpu-venv:/venv" -v "$VIENEU_HOME/hf:/hf" -v ./scripts/vieneu_requirements.txt:/requirements.txt:ro -e HF_HOME=/hf <image> bash
# python -m venv /venv && /venv/bin/pip install -r /requirements.txt
# get() { /venv/bin/hf download "$1/$2" --revision "$3" && mkdir -p "/hf/hub/models--$1--$2/refs" && printf %s "$3" > "/hf/hub/models--$1--$2/refs/main"; }
# get pnnbao-ump VieNeu-TTS-v3-Turbo 61b85e3d937fbbacb387714180e8182823512523
# get OpenMOSS-Team MOSS-Audio-Tokenizer-Nano 6aa02b01e445cc585582cf0ba480bc3ea6c8dd68
# get OpenMOSS-Team MOSS-Audio-Tokenizer-Nano-ONNX ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae
```

## VS Code

There are already configurations in place to run the backend through the VS Code debugger, so that you can use breakpoints, pause and explore variables, etc.

The setup is also already configured so you can run the tests through the VS Code Python tests tab.

## Full Stack with Docker Compose

To run the backend and built frontend in Docker Compose:

```console
$ docker compose run --rm backend bash scripts/prestart.sh
$ docker compose watch
```

The application is available at `http://localhost:8000`.

### Docker Compose Override

The `compose.override.yml` file contains local settings for published ports, source synchronization, automatic image rebuilds, and backend reloads. Docker Compose applies it automatically when you run `docker compose` without an explicit file list.

To open a shell in the backend container:

```console
$ docker compose exec backend bash
```

## Backend Tests

To test the backend from the `backend` directory, run:

```console
$ uv run bash scripts/test.sh
```

The tests run with Pytest. Modify existing tests or add new ones in `./backend/tests/`.

If you use GitHub Actions, the tests will run automatically.

### Test a Running Stack

If your stack is already up and you just want to run the tests, you can use:

```bash
docker compose exec backend bash scripts/tests-start.sh
```

The `/app/backend/scripts/tests-start.sh` script calls `pytest`. If you need to pass extra arguments to `pytest`, you can pass them to that command and they will be forwarded.

For example, to stop on first error:

```bash
docker compose exec backend bash scripts/tests-start.sh -x
```

### Test Coverage

When the tests run, they generate `htmlcov/index.html`. Open it in your browser to inspect the test coverage.

## Migrations

Make sure you create a revision of your models and upgrade the database with that revision every time you change them. From the `backend` directory, use `uv` to run Alembic against the PostgreSQL container:

* Alembic is already configured to import your SQLModel models from `./backend/app/models.py`.

* After changing a model (for example, adding a column), create a revision:

```console
$ uv run alembic revision --autogenerate -m "Add column last_name to User model"
```

* Commit to the git repository the files generated in the alembic directory.

* After creating the revision, run the migration in the database (this is what will actually change the database):

```console
$ uv run alembic upgrade head
```

If you don't want to use migrations at all, uncomment the lines in the file at `./backend/app/core/db.py` that end in:

```python
SQLModel.metadata.create_all(engine)
```

and comment the line in the file `scripts/prestart.sh` that contains:

```console
$ alembic upgrade head
```

If you don't want to start with the default models and want to remove them / modify them, from the beginning, without having any previous revision, you can remove the revision files (`.py` Python files) under `./backend/app/alembic/versions/`. And then create a first migration as described above.

## Email Templates

The email templates are written with [React Email](https://react.email) in `./packages/react-email/`. The `emails` directory holds one component per email and the `ui` directory holds the shared components (layout, heading, button, link, callout).

The rendered HTML in `./backend/app/email-templates/` is generated from those components. It is what the application sends and should not be edited by hand.

To preview the emails while editing them, start the dev server from the root of the project:

```console
$ bun run email:dev
```

Values coming from the backend are declared as Jinja placeholders in the component props, for example `username = "{{ username }}"`. The context for each email is built in `generate_*_email()` in `./backend/app/utils.py`, so a new placeholder needs to be added there too.

Once you are done, regenerate the templates used by the application:

```console
$ bun run email:export
```


### Interview flow (#24)

Candidate endpoints use `X-Session-Token`: `POST /api/v1/candidate/session/start`
creates the first turn, and `GET /api/v1/candidate/session/current-turn` returns
the pending turn without resetting the clock. Both return `Cache-Control: no-store`.
Repeated Start returns `SESSION_ALREADY_STARTED`; unavailable sessions return
`SESSION_NOT_AVAILABLE`. Start revalidates the questions and criterion weights
under the same lock order as session configuration.

`InterviewFlowService.record_answer(token, turn_id, text, mode)` is the internal
entry point for the answer transports in #25. It stores the normalized transcript
and the next turn atomically, rejects duplicate/stale turns, and serializes with
Start and expiry checks. `INTERVIEW_MAX_FOLLOW_UPS` defaults to 2 (0 disables
follow-ups). AI question failures skip follow-ups and use the next base question
verbatim. No audio is stored. The turn's `audio_url` reserves the #25 TTS endpoint;
that endpoint and the HTTP answer transports are not implemented by #24.

The deadline is `started_at + duration_minutes`, independent of the entry window.
The pending answer is accepted through `ANSWER_GRACE_SECONDS` after that deadline
(default 30); no new turn is opened at or after the deadline. Candidate/HR reads
and the periodic sweep persist overdue completion. Completion is safe to repeat
and uses `ends_at` as `completed_at` for timeouts. There is no schema migration.
AI evaluation dispatch/results are owned by #27; #24 creates no evaluation rows.

### Voice and text answers (#25)

Under `/api/v1/candidate/turns/{turn_id}`, `GET /audio` synthesizes the stored
question text on demand and returns binary audio. It requires the session token
in `X-Session-Token`, including when fetching audio for playback; the frontend
fetches a Blob rather than putting a token in the audio URL. TTS failures return
`502 TTS_UNAVAILABLE`; the question text remains available.

`POST /answer/text` accepts `{text}` with 1–5000 characters after trimming.
`POST /answer/voice` accepts one multipart file named `audio`: WAV, WebM/Opus or
Ogg/Opus, at most 10 MiB. The candidate UI converts recordings to 16 kHz mono
WAV and caps recording at five minutes. The multipart parser rejects oversized
files before they can spool to disk; audio is only used in memory, never stored.
Bad uploads return `400 INVALID_FILE`. STT failures return `502 STT_UNAVAILABLE`;
empty transcripts return `422 STT_EMPTY`. Both leave the turn unanswered so the
candidate can use text. Only the transcript, answer mode and timestamps persist.

Both transports serialize with the session lock through answer submission and
next-turn creation. Voice validates the pending turn and grace deadline before
STT, retaining the lock through transcription so a concurrent sweep or duplicate
answer cannot invalidate the accepted submission. STT latency never opens a new
turn after `ends_at`. This holds the candidate/session locks for the bounded STT
call as well as the existing LLM call. Candidate responses, including validation
and provider errors, use `Cache-Control: no-store`.

The candidate flow offers text-only entry when a microphone cannot be used.
During an interview, text remains available; sending disables additional
submissions until the request finishes. Switching to text releases recordings
and media tracks; changing turns or unmounting also releases playback Blob URLs. Re-recording,
streaming, full reconnect UI and evaluation dispatch are outside this feature.


### Live voice answers with Gemini Live (#111)

Voice answers are transcribed live: the candidate sees the words while
speaking, and the final text of Gemini Live is the answer. The WAV upload of
`POST /answer/voice` stays as the fallback.

1. While recording, the browser streams 16 kHz mono 16-bit PCM over the
   WebSocket `/api/v1/candidate/turns/{turn_id}/answer/live`. The first frame
   is `{"token": ...}` (never in the URL). The server checks the turn like an
   answer, opens Gemini Live (`services/ai/gemini_live.py`, model
   `GEMINI_LIVE_MODEL`, IT terms as custom vocabulary), answers
   `{"type": "ready"}`, then `{"type": "partial", "text": ...}` with the whole
   answer heard so far. On the text frame `eof` it sends
   `{"type": "final", "text": ..., "signature": ...}` and closes. Errors come
   as `{"type": "error", "code": ...}`: the turn check codes, `STT_UNAVAILABLE`,
   `IDLE_TIMEOUT`, `FRAME_TOO_LARGE`, `BAD_MESSAGE`.
2. Nothing is stored by the WebSocket, and it holds no database connection
   while the candidate speaks. The candidate may record again.
3. `POST /answer/live` with `{text, signature}` stores the answer as `voice`.
   The signature is an HMAC of turn, text and expiry with `SECRET_KEY`
   (15 minutes), so the text cannot be changed in the browser and no server
   state is needed. A changed or expired one returns `422 TRANSCRIPT_INVALID`.

The frontend sends the WAV through `POST /answer/voice` instead when Gemini
Live could not connect, failed, heard nothing, or the transcript expired.
The backend keeps the Gemini key and talks the v1beta Live protocol directly
(the installed `google-genai` has no interim transcriptions). Audio is never
stored. Settings: `GEMINI_LIVE_MODEL`, `AI_LIVE_CONNECT_TIMEOUT_SECONDS`,
`AI_LIVE_FINAL_TIMEOUT_SECONDS`. A reverse proxy in front of the backend must
pass WebSocket upgrades.


### Background evaluation (#27)

Completion enqueues one `evaluations` row in the same transaction as the final
transcript/status update. Sessions without answered turns have no evaluation.
Request jobs run with FastAPI `BackgroundTasks`, including completion followed by
an HTTP error such as `SESSION_ENDED`. A separate lifespan loop scans pending
jobs every `SESSION_SWEEP_INTERVAL_SECONDS`; it also handles timeout completions
and committed jobs whose request dispatch was interrupted. Expiry scanning runs
independently so AI latency does not delay session deadlines.

Workers use their own SQLModel session and a PostgreSQL connection-scoped advisory
lock per session. No row lock or database transaction spans the AI call, but one
DB connection stays checked out until it finishes. Startup recovery uses the same
lock, marks abandoned `processing` evaluations `failed`, and skips active workers
in other processes. Workers verify the status and `updated_at` generation before
writing so stale tasks cannot overwrite a retry. A process restart can fail a
queued job that has not acquired its worker lock yet; HR can retry it.

AI input includes ordered turns (including unanswered turns), active session
criteria/weights, and the position's current JD. The backend validates every
criterion score and computes the weighted total with `Decimal` (two decimal
places, half up). Score replacement and completed status commit atomically.
Failures preserve interview turns, clear partial results and store no provider
error details; logs contain only the session ID and exception type.

`POST /api/v1/sessions/{id}/evaluation/retry` is HR-only and returns
`202 {"status":"processing"}` for failed evaluations. Other evaluation states
return `409 EVALUATION_NOT_RETRYABLE`; missing/deleted sessions return 404.
Retry preserves the transcript, session state and HR decision, records the HR
actor, and replaces old scores. Result/transcript read endpoints and UI belong
to #28. There is no new migration, dependency, queue service or automatic replay
of historical completed sessions that have no evaluation row.
