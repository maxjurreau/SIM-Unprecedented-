# Portal-OS backend

FastAPI backend with PostgreSQL, Redis, and Alembic migrations.

## Local development

From the repository root, create a local environment file and fill the blank development secret values with unique local-only values:

```bash
cp .env.example .env
docker compose up --build
docker compose exec backend alembic upgrade head
```

Do not commit `.env`. Required database and Redis credentials plus `JWT_SECRET` are validated at startup. `/health` is liveness-only; `/ready` checks database, Redis, and migration state.

## Production secrets

Production secret management and deployment procedure is documented in [SECRETS_MANAGEMENT.md](../docs/SECRETS_MANAGEMENT.md). Use `.env.production.example` only as a list of variable names; inject actual values from a secrets manager or deployment orchestrator. Never place secrets in images, source, Kubernetes ConfigMaps, CI logs, or frontend `VITE_*` variables. Production requires `DEBUG=false`, distinct high-entropy DB/Redis/JWT secrets, and a JWT secret of at least 32 characters. Missing required settings prevent startup.

The local Docker Compose stack is for development, not production. Perform a full-history secret scan before production release; known legacy credential literals were searched in current indexed source, but this does not establish that historical commits or forks are clean. Revoke and rotate credentials before attempting any history cleanup.

## Migrations

Migration configuration and revisions are in `core-engine/alembic.ini` and `core-engine/alembic/`. Apply and inspect migrations with:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
docker compose exec backend alembic history
```

Before rollback, pause writes, take and verify a backup, inspect the target revision, then use `alembic downgrade -1` or an approved revision. Check `/ready` and run smoke tests afterward. See [rollback guidance](README.md#rollback-procedure) and [secrets/deployment guidance](../docs/SECRETS_MANAGEMENT.md).

## Tests

```bash
docker compose exec backend pytest
```
