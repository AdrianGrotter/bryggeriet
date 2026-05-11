# bryggeriet-api

FastAPI backend for Bryggeriet (brewing management app).

## Local development

Dependencies are managed with [uv](https://docs.astral.sh/uv/). Python 3.13 is required.

```bash
# Install dependencies (including dev extras)
uv sync --extra dev

# Run the API on http://localhost:8000 with auto-reload
uv run uvicorn bryggeriet_api.main:app --reload --port 8000
```

The local uvicorn target is `bryggeriet_api.main:app`. Health check:
`GET http://localhost:8000/healthz`.

## Database migrations

Alembic reads `BRYGGERIET_DATABASE_URL` from the environment (or falls back to
the dev default in `settings.py`).

```bash
# Apply migrations
uv run alembic upgrade head

# Create a new migration
uv run alembic revision -m "describe change"
```

## Tests

```bash
uv run pytest
```

## Layout

```
apps/api/
├── api/index.py          # Vercel Python serverless entrypoint (re-exports app)
├── bryggeriet_api/       # Application package (flat — no src/ layer)
│   ├── auth/             # Argon2id, sessions, cookies, FastAPI deps
│   ├── brews/            # Brew lifecycle router + transition table
│   ├── models/           # SQLAlchemy 2.0 typed models
│   ├── recipes/          # Recipe CRUD router
│   ├── schemas/          # Pydantic v2 request/response models
│   ├── db.py             # Async engine, session, Base
│   ├── main.py           # FastAPI app + router includes
│   └── settings.py       # Pydantic Settings (env-prefix `BRYGGERIET_`)
├── alembic/              # Migration scripts
├── tests/                # Pytest suite (mostly integration, DB-gated)
├── pyproject.toml        # uv-managed deps (source of truth for local dev)
├── requirements.txt      # Mirror of [project.dependencies] for Vercel
└── vercel.json           # Vercel function config (runtime python3.13)
```

## Vercel deployment

The serverless entrypoint is `apps/api/api/index.py`, which re-exports the
FastAPI `app` from `bryggeriet_api.main`. Vercel discovers `api/*.py` files
automatically; routing is wired by `apps/api/vercel.json`.

Vercel's Python build pipeline installs dependencies from `requirements.txt`.
Keep this file in lockstep with the `[project.dependencies]` array in
`pyproject.toml`. Local development uses pyproject + `uv sync`; production
uses requirements.txt + Vercel's bundled pip.

## Configuration

All settings are sourced from environment variables prefixed `BRYGGERIET_`.
See `.env.example` for the supported keys.
