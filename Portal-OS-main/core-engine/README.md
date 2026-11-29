# Portal-OS

Multi-layer enterprise platform with a FastAPI backend, React frontend, PostgreSQL, and Redis.

## Quick Start

### Prerequisites
- Docker and Docker Compose 2.0+
- Python 3.10+ (for local backend development)
- Node.js 18+ (for local frontend development)

### Docker Compose development

From the repository root, initialize the local environment and start services:

```bash
cp .env.example .env
# Edit .env and replace local-only sample secrets
docker compose up --build
```

Run database migrations once PostgreSQL is healthy and before treating the backend as ready:

```bash
docker compose exec backend alembic upgrade head
```

The `.env` file is ignored by Git. Never use example credentials in deployed environments. The backend checks PostgreSQL, Redis, and the Alembic schema version through `/ready`; it returns HTTP 503 until all checks pass. `/health` is a liveness-only endpoint.

## Database migrations

Alembic configuration and revisions live in `core-engine/alembic.ini` and `core-engine/alembic/`. The baseline revision is `0001_baseline`. It establishes Alembic's `alembic_version` tracking table; there are no application ORM tables in the current baseline. Future schema changes should be added as new, reviewed revisions.

Useful commands (run from `Portal-OS-main`):

```bash
# Apply all pending migrations
docker compose exec backend alembic upgrade head

# Show current database revision
docker compose exec backend alembic current

# Show migration history
docker compose exec backend alembic history

# Generate a revision after adding ORM metadata
docker compose exec backend alembic revision --autogenerate -m "describe schema change"
```

### Rollback procedure

1. Pause writes or put the service into maintenance mode. Take and verify a database backup before any production rollback.
2. Inspect the target revision and confirm the migration's `downgrade()` is safe for the data involved.
3. Roll back one revision, or specify an approved target revision:

   ```bash
   docker compose exec backend alembic downgrade -1
   # Or: docker compose exec backend alembic downgrade <revision_id>
   ```

4. Confirm the result with `alembic current`, check `/ready`, and run smoke tests.
5. If rollback loses or damages data, restore from the verified backup according to the deployment's recovery process. Downgrades are not a substitute for backups; destructive data migrations may not be reversible.

The readiness check compares all recorded Alembic versions with the repository's migration heads. Deploy new revisions and apply them before rolling out application code that requires the new schema.

## Running tests

```bash
docker compose exec backend pytest
```

Migration integration tests use a temporary SQLite database and exercise baseline upgrade and downgrade without needing a running PostgreSQL service.

## Documentation

- [Unified architecture specification](docs/MASTER.md)
- [Phase 1: Foundation](docs/PHASE_1_PLANNING.md)
- [Phase 2: Core platform](docs/PHASE_2_DEVELOPMENT.md)
- [Phase 3: Advanced features](docs/PHASE_3_ADVANCED_FEATURES.md)
- [Phase 4: Deployment and testing](docs/PHASE_4_DEPLOYMENT_TESTING.md)
