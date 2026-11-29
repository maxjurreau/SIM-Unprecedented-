# Portal-OS: Multi-Layer Enterprise Platform

Portal-OS combines a FastAPI backend, PostgreSQL, Redis, and a React frontend.

## Local development

From the repository root:

```bash
cp .env.example .env
# Replace local-only sample secrets in .env
docker compose up --build
# Apply the baseline migration
docker compose exec backend alembic upgrade head
```

The API is available at `http://localhost:8000`; Swagger UI is at `/docs`. `/health` is a liveness check. `/ready` checks PostgreSQL connectivity, Redis functionality, and whether the database revision matches the current Alembic migration head. It returns HTTP 503 while any check is unhealthy, including when migrations have not yet been applied.

## Migrations and schema validation

Migration configuration and revisions are in `core-engine/alembic.ini` and `core-engine/alembic/`. The initial baseline revision is `0001_baseline`; because the application currently has no ORM tables, this baseline establishes Alembic version tracking. Add subsequent revisions for application schema changes and deploy migrations before code that depends on them.

Run commands from the repository root:

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
docker compose exec backend alembic history
```

### Rollback procedure

Before rolling back a deployed database, pause writes, take and verify a backup, inspect the target revision, and confirm its downgrade is safe. Then run one of:

```bash
docker compose exec backend alembic downgrade -1
# Or use an approved target revision:
docker compose exec backend alembic downgrade <revision_id>
```

Afterward, verify the revision with `alembic current`, check `/ready`, and run smoke tests. Restore from the verified backup if data was lost or corrupted. A downgrade may not reverse destructive data changes, so do not treat it as a backup strategy.

## Tests

```bash
docker compose exec backend pytest
```

The migration tests use SQLite temporary files and verify baseline version tracking and rollback.
