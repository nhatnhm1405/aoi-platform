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
| Service | `services/` | Business rules and permission checks. Receives repositories through its constructor and raises `HTTPException` for rule violations. Never touches a `Session`. |
| Repository | `repositories/` | The only layer that uses the database `Session`: queries, `save`, `delete`. No business rules. |

Dependency injection is wired in `api/deps.py`: `get_db` provides the `Session`, which builds a repository, which builds a service. Routers declare the service they need (for example `user_service: UserServiceDep`). In tests, replace any of these with `app.dependency_overrides[...]`.

To add a feature, create a model, a schema, a repository and a service, add `get_*_repository` / `get_*_service` providers in `api/deps.py`, then write the router. Tests for a service live in `tests/services/`, tests for endpoints in `tests/api/routes/`.

The health check (`GET /api/v1/utils/health-check/`) runs `SELECT 1` through `SystemRepository` and returns `503` when PostgreSQL is unreachable.

### AI services

`services/ai/` is the only code that calls an AI provider (issue #10). Other services take an `AIService` (`AIServiceDep` in `api/deps.py`) for speech to text, text to speech, question suggestion and rephrasing, follow-up decisions and evaluation, and handle `AIUnavailableError` (provider failed after a limited retry) and `AIInvalidResponseError` (wrong structure). They never import the Gemini SDK.

`AI_PROVIDER` picks the implementation: `fake` (default) answers instantly and offline, and is what all tests use; `gemini` needs `GEMINI_API_KEY` in your local `.env`. The key stays in the backend and is never returned to the browser. Timeouts and retries are set per operation (`AI_STT_*`, `AI_QUESTION_*` for rephrasing and follow-ups, `AI_TTS_*`, and `AI_TIMEOUT_SECONDS` / `AI_MAX_RETRIES` for the rest). WAV audio without speech is never sent: `transcribe` returns an empty text, because the model invents words for silence; the model names and the single TTS voice are `GEMINI_*` settings in `core/config.py`. Each Gemini call logs its latency and token counts (never the prompt or answer).

#### VieNeu-TTS (spike, development only)

`AI_TTS_PROVIDER=vieneu` (with `AI_PROVIDER=gemini`) sends speech to a local [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) service instead of Gemini; speech to text and questions stay on Gemini. It needs an NVIDIA GPU and Docker. When the service fails or is off, the question is shown as text, with no switch back to Gemini.

`VIENEU_HOME` (default `D:/App/VieNeu`) must hold `gpu-venv/` (a Linux Python 3.12 venv with `vieneu[cuda]==3.8.5` and `transformers==4.57.6`) and `hf/` (the Hugging Face cache). `compose.vieneu.yml` checks these versions, downloads nothing, and puts the service on a network without internet:

```console
$ docker compose -f compose.vieneu.yml up -d --wait
$ docker network connect aoi-vieneu <backend container>
```

The service runs `scripts/vieneu_server.py` and takes about 85 s to start. The backend reaches it at `VIENEU_URL` (default `http://vieneu:8000`) and asks for `VIENEU_VOICE`.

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
