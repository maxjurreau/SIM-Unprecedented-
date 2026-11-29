# Portal-OS

Portal-OS combines a FastAPI backend, PostgreSQL, Redis, and a React frontend.

## Local development

From the repository root, copy the local template, set non-empty development-only values for `DB_PASSWORD`, `REDIS_PASSWORD`, and `JWT_SECRET`, then start Compose:

```bash
cp .env.example .env
# Generate unique local values; do not commit .env
docker compose up --build
```

The API is available at `http://localhost:8000`. `/health` is liveness-only; `/ready` checks PostgreSQL, Redis, and schema readiness.

## Production secrets

Production credentials must come from a runtime secrets manager or orchestrator injection, never from source control, images, or frontend `VITE_*` variables. The application fails startup if required secrets are absent; production startup additionally rejects debug mode, placeholder/short secrets, and reuse of the same secret across database, Redis, and JWT. See [production secrets and deployment guidance](docs/SECRETS_MANAGEMENT.md) and `.env.production.example` for variable names (the example intentionally contains no secret values).

Before release, run a full-history secret scan. The current source audit found no matches for the known legacy development credential literals, but code search does not certify that historical commits, forks, or CI artifacts are clean. Rotate any suspected exposed credential immediately.

## Migrations and schema validation

Alembic configuration and revisions are in `core-engine/alembic.ini` and `core-engine/alembic/`. Apply migrations before deployment:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

See the [backend README](core-engine/README.md) for rollback procedure and migration test details.
