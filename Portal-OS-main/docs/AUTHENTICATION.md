# Authentication and identity

The API exposes `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/verify`, and `/auth/logout`.

- Registration normalizes email addresses, requires passwords of 12–72 UTF-8 bytes, and stores bcrypt hashes (12 rounds), never plaintext.
- Access credentials are signed JWTs. `JWT_EXPIRATION_HOURS` controls their lifetime.
- Refresh credentials are high-entropy opaque tokens. Only SHA-256 digests are stored in `auth_sessions`; every refresh rotates and revokes the prior credential. `JWT_REFRESH_EXPIRATION_DAYS` controls expiry.
- Logout requires a valid access token. Supply `{"refresh_token": "..."}` to revoke one session, or omit the body to revoke all of the current user's sessions. Existing access tokens remain valid until expiry.
- Run `alembic upgrade head` before deploying this revision. The migration adds `users` and `auth_sessions`.

All endpoints accept and return JSON. Registration/login/refresh responses use `access_token`, `refresh_token`, `token_type`, `expires_in`, and a public `user` profile. Do not log or persist the raw refresh token in clients other than the intended credential storage.

Backend tests run from `core-engine/` with `pytest`.
