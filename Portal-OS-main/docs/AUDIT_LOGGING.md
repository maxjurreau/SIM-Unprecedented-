# Immutable audit logging

The API audit middleware records metadata for `POST`, `PUT`, `PATCH`, and `DELETE` requests in the append-only `audit_logs` table. It captures the authenticated identity only when an upstream authentication layer sets `request.state.user_id` (or `request.state.user.id`); otherwise `user_id` is `NULL`. It records the client socket IP, method, path, response status, entity type, inferred or route-provided entity id, and database timestamp. It intentionally does not store request or response bodies, which may contain credentials or personal information.

Apply the migration before starting the application:

```bash
docker compose exec backend alembic upgrade head
```

The migration installs database triggers rejecting `UPDATE` and `DELETE` on `audit_logs` for PostgreSQL and SQLite. The table is append-only at the database layer, not merely through API conventions. Restrict database credentials to the minimum required privileges; operators with superuser privileges can still alter database triggers or storage.

Audit persistence runs after the response is generated. On persistence failure, the middleware rolls back and emits a structured error log while preserving the original response. For strict atomic auditing of business mutations, application write handlers should insert the audit row in the same transaction as the business change; generic HTTP middleware cannot make an already-committed downstream operation atomic with its own separate database transaction.

Audit query APIs should be exposed only after authentication and authorization are enabled, and must enforce least-privilege access and pagination.
