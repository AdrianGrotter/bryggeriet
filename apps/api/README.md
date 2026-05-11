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

## Vercel deployment

The serverless entrypoint is `apps/api/api/index.py`, which re-exports the
FastAPI `app` from `bryggeriet_api.main`. Vercel discovers `api/*.py` files
automatically; routing is wired by `vercel.json` at the repo root.

## Configuration

All settings are sourced from environment variables prefixed `BRYGGERIET_`.
See `.env.example` for the supported keys.
