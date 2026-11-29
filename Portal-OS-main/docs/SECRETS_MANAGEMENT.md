# Production secrets management and deployment guide

## Secret sources

Production secret values must be injected at runtime by an approved secrets manager or orchestrator (for example, Vault, AWS Secrets Manager, Azure Key Vault, GCP Secret Manager, or Kubernetes Secrets backed by an external secret store). Do not bake secrets into container images, Docker Compose files, Kubernetes manifests, source code, CI logs, or committed `.env` files. `.env.production.example` is a variable-name template with empty secret values, not a file to deploy directly.

The application validates required variables when `Settings` is instantiated during startup. Missing or empty database, Redis, or JWT secrets fail validation and prevent the application from starting. Production validation also requires `DEBUG=false`, each of `DB_PASSWORD`, `REDIS_PASSWORD`, and `JWT_SECRET` to be at least 32 characters, and those values to be distinct. Secret fields are masked by Pydantic and application logging must not print configuration or credential values.

Required production settings:

- Database: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- Redis: `REDIS_HOST`, `REDIS_PORT`, `REDIS_DB`, `REDIS_PASSWORD`
- Token signing: `JWT_SECRET` (at least 32 characters)
- Runtime: `API_ENV=production`, `DEBUG=false`

Generate independent random secrets using an approved cryptographic generator or secret manager. Rotate credentials periodically and immediately after suspected exposure. Use least-privilege database users and secret-manager access policies. Prefer workload identity/short-lived credentials where supported.

## Deployment

For production, deploy using the production orchestrator configuration and inject the required names as environment variables from the secrets manager. Do not copy secret values into command-line arguments. The repository's Docker Compose configuration is for local development; it requires values in an ignored `.env` file and is not a production deployment architecture. The frontend receives only public configuration; never put backend secrets in `VITE_*` variables because those values are shipped to browsers.

After injecting settings, verify the workload starts and `/ready` reports PostgreSQL, Redis, and schema checks healthy. `/health` is liveness-only. Confirm that deployment logs contain no secret values.

## Repository secret audit and response

The current source search checked for known credential literals and found none of the previously used development credential strings in indexed code. Development example files now leave secret values blank. This search is not proof that all Git history or external forks are clean. Before release, run a full-history secret scanner (such as Gitleaks or TruffleHog) against the repository and CI artifacts, and review findings.

If a real credential was ever committed, treat it as compromised: revoke/rotate it first, inspect access logs, remove it from current files, then use an approved history-rewrite procedure if policy requires. Rewriting history does not replace credential rotation and can disrupt collaborators.

Keep `.env`, `.env.*` and deployment secret files out of version control; only the explicitly named example templates are allowlisted in `.gitignore`.
