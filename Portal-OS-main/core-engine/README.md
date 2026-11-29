# Portal-OS

Multi-layer enterprise platform with a FastAPI backend, React frontend, PostgreSQL, and Redis.

## Quick Start

### Prerequisites
- Docker and Docker Compose 2.0+
- Python 3.10+ (for local backend development)
- Node.js 18+ (for local frontend development)

### Docker Compose development

The backend and PostgreSQL use the same `DB_*` environment values. This avoids separate database credentials drifting between the database container and application. The backend validates required database, Redis, and JWT settings at startup and exits with a validation error if any are missing or invalid.

```bash
# From the repository root
cp .env.example .env
# Edit .env and replace the local-only example credentials before deployment
docker compose up --build
```

The `.env` file is ignored by Git. `.env.example` contains development-only values; do not use them in staging or production. Supply production credentials using your deployment secret manager or environment, set `API_ENV=production`, set `DEBUG=false`, and provide a unique `JWT_SECRET` of at least 32 characters.

Services:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432 (configured by `DB_PORT`)
- Redis: localhost:6379 (configured by `REDIS_PORT`)

### Environment variables

Required by the backend:

| Variable | Purpose | Compose development value |
|---|---|---|
| `DB_HOST` | PostgreSQL hostname (`postgres` inside Compose) | `postgres` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_NAME` | Database name | `portal_os_db` |
| `DB_USER` | Database user | `portal_user` |
| `DB_PASSWORD` | Database password | Set in ignored `.env` |
| `REDIS_HOST` | Redis hostname (`redis` inside Compose) | `redis` |
| `REDIS_PORT` | Redis port | `6379` |
| `REDIS_DB` | Redis logical database index | `0` |
| `JWT_SECRET` | JWT signing secret (minimum 32 characters) | Set in ignored `.env` |

Compose uses `DB_USER`, `DB_PASSWORD`, and `DB_NAME` for both PostgreSQL initialization and the backend. `DB_HOST` and `DB_PORT` configure the backend connection and published database port. Redis and JWT settings are likewise passed from the environment. Other supported options and local example values are listed in `.env.example`.

For a backend process running directly on the host rather than in Compose, set `DB_HOST=localhost` and `REDIS_HOST=localhost`; the Compose service hostnames are only resolvable inside the Compose network.

### Running tests

```bash
docker compose exec backend pytest
docker compose exec frontend npm test
docker compose exec backend black . && docker compose exec backend flake8
docker compose exec frontend npm run lint
```

## Documentation

- [Project overview](README.md)
- [Unified architecture specification](docs/MASTER.md)
- [Phase 1: Foundation](docs/PHASE_1_PLANNING.md)
- [Phase 2: Core platform](docs/PHASE_2_DEVELOPMENT.md)
- [Phase 3: Advanced features](docs/PHASE_3_ADVANCED_FEATURES.md)
- [Phase 4: Deployment and testing](docs/PHASE_4_DEPLOYMENT_TESTING.md)

## Current implementation

The current backend provides health and readiness endpoints, environment-based settings, and PostgreSQL/Redis connectivity checks. The frontend is a React/Vite application with routing and a Zustand auth store. The phase documents describe the broader planned platform scope.

## License

Proprietary — All rights reserved to Portal-OS development team.
