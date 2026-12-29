# Authentication and account administration

Phase 2.2 provides administrator-controlled local accounts with `admin`, `teacher` and `student` roles. Provision the first administrator from an interactive terminal. Administrators provision subsequent accounts and deliver temporary passwords over an approved private channel. Public registration, email delivery, external identity and MFA are outside this milestone.

## Browser and API contract

All paths start with `/api/v1`. Protected requests use `Authorization: Bearer <access token>`. Keep the access token only in browser memory. Cookie-based login, refresh and logout require the exact configured `Origin` and the header `X-CSRF-Protection: 1`. They are intended for a same-origin client. Send credentials with those requests and serialize refresh across tabs. A replayed rotation invalidates the session, even if the replay came from a concurrent client or a retry after a lost response.

| Method and path | Input and result |
| --- | --- |
| `POST /auth/login` | `email` and `password`. Returns 200 with `access_token`, `token_type`, `expires_in`, and `must_change_password`. Sets the refresh cookie. |
| `POST /auth/refresh` | Uses the refresh cookie and rotates it. Returns the same response shape as login. Invalid, expired, and replayed tokens return 401. |
| `POST /auth/logout` | Revokes the cookie's session and clears the cookie. Returns 204, including for an absent or already revoked cookie. |
| `GET /auth/me` | Returns the caller's account projection. A temporary-password account can use this route. |
| `POST /auth/change-password` | `current_password` and `new_password`. Returns 204, revokes all sessions and clears the cookie. Log in again with the new password. |
| `POST /admin/users` | `full_name`, `email`, `role`, and `temporary_password`. Returns 201 with the new account. |
| `GET /admin/users` | Lists accounts. Optional `q` matches a case-insensitive literal substring of the name or email (maximum 120 characters) before pagination. Optional `limit` is 1–100, with a default of 50. Optional `offset` starts at zero. |
| `GET/PATCH /admin/users/{user_id}` | Reads or updates an account. PATCH accepts `full_name`, `email`, `role`, and `is_active`. |
| `POST /admin/users/{user_id}/reset-password` | Takes `temporary_password`, revokes existing sessions and returns 204. |

The administrator routes require an active, fully authenticated admin. A temporary password blocks normal protected operations with `403 password_change_required`. Account responses include ID, name, email, role, active and password-change flags, and timestamps. Generic login failures return `401 authentication_failed`, regardless of account existence or status. Throttled login attempts return 429. Duplicate normalized emails and attempted removal of the last active admin return 409. Errors use the existing `{"error":{"code":"…","message":"…"}}` envelope.

Classroom relationships constrain account changes. Deactivation preserves records. Role changes that would invalidate live ownership or active enrolment return 409. See the [classroom lifecycle rules](CLASSROOMS.md).

## Security and storage

- Validate emails without external delivery checks, use ASCII mailboxes and IDNA domain normalization, and lower-case the full address. PostgreSQL enforces normalized unique addresses, allowed roles, and referential integrity.
- Require 8–128 characters when setting a new or temporary password, including account creation, administrator resets and mandatory password changes. A length violation returns `422 invalid_password_length` without echoing the password. Existing sign-in credentials remain valid. Passwords use Argon2id hashes. Use generated secrets in the ignored environment. JWTs use a pinned HS256 algorithm with issuer, audience, issuance time, expiry, user ID and session ID validation. They last up to 15 minutes. Every protected request rechecks session validity, current account status and relevant role in PostgreSQL. [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [PyJWT API](https://pyjwt.readthedocs.io/en/stable/api.html).
- Refresh sessions expire after at most seven days. Store only SHA-256 digests of the high-entropy opaque refresh tokens. Keep spent token digests until the associated session can be retired so replay revokes the active family. A password change, password reset, account deactivation, role change or email change revokes all sessions for that user. [Refresh rotation and replay handling](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2).
- Use host-only `HttpOnly`, `SameSite=Strict` refresh cookies scoped to `/api/v1/auth`. HTTPS uses a `Secure` cookie with the `__Secure-` prefix. The insecure option is restricted to explicitly configured loopback HTTP origins for development. The origin and custom header checks protect the cookie endpoints. [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- Login limits are shared across app instances on the same database and signing key. Apply five-minute buckets of 8 attempts per normalized email and 30 per peer address. Run local Uvicorn with `--no-proxy-headers`; a deployed proxy must supply a trustworthy peer address. The audit table stores fixed action names, IDs and timestamps. It excludes credential values and payloads.
- The API requires dedicated runtime credentials. Keep migration credentials separate from the runtime role. The provisioned local runtime role can manage account and session records and insert audit events. It cannot create schema objects or read audit records. Keep the database on loopback and use the migration identity for schema changes.

Account creation and administrator password reset do expensive password verification and hashing outside the exclusive advisory lock. The write transaction reacquires the lock and rechecks the actor and session. Reset also rechecks the target password hash, returning 409 if it changed during preparation. Classroom writes retain shared advisory lock then classroom row lock order.

Retention and periodic cleanup for audit events, expired sessions, spent token digests and login counters are deployment work. Configure HTTPS, trusted proxy limits and signing-key rotation before exposing the API. Staff MFA and external email delivery remain deferred.
