# Security policy — Guide Scolaire Comores

## Reporting a vulnerability

Do not publish exploitable vulnerabilities, credentials, personal data, or reset links in public issues. Contact the repository maintainer privately and include the affected component, impact, reproduction steps, and a proposed mitigation. Rotate any credential that may have been exposed.

## Required production configuration

Set `ENVIRONMENT=production`, `DEBUG=false`, a randomly generated `SECRET_KEY` with at least 32 characters, an HTTPS `FRONTEND_URL`, HTTPS-only exact `ALLOWED_ORIGINS`, and valid SMTP credentials. Never commit `.env` files or production credentials. Keep TLS termination enabled at the reverse proxy and forward traffic to the application only over a trusted private network.

## Deployment controls

- Use PostgreSQL with a dedicated least-privilege database account; do not expose the database port publicly.
- Run database migrations as a controlled deployment step. Do not rely on `Base.metadata.create_all()` for production schema evolution.
- Put uploads and generated media in private, persistent storage with backups, quotas, malware scanning, and retention rules. The current `/uploads` static mount serves files publicly; do not upload private student records there.
- Use a shared Redis-backed rate limiter when running multiple workers or instances. The built-in limiter is process-local and is only a basic safety layer.
- Configure a reverse proxy with request-body limits, TLS, trusted-host validation, access-log redaction for tokens, and connection/time limits.
- Restrict admin/teacher account provisioning to a trusted administrative workflow. Public registration creates student accounts only.
- Configure encrypted, tested database backups and a documented restore procedure.
- Monitor authentication failures, 429 responses, server errors, dependency alerts, and storage usage without logging passwords, access tokens, refresh tokens, or reset links.
- `meteorjson` is a temporary security-maintained replacement for `orjson`; plan a durable JSON-library strategy before its stated maintenance window ends on 31 May 2027.

## Known security boundaries

The current access and refresh JWTs are stateless. Refresh-token rotation does not yet provide server-side revocation or reuse detection. Query-string media tokens remain for clients that cannot attach Authorization headers; URLs must be redacted from proxy and analytics logs. Static uploaded files are public. A distributed rate limiter, token/session revocation, private media authorization, malware scanning, and production infrastructure controls must be completed before handling sensitive student documents at scale.

## Verification

Run backend tests, Flutter analysis, dependency audits, and a deployment smoke test before merging or releasing. Test registration role assignment, login, refresh, logout, password reset, avatar upload/delete, book upload/download, cross-user resource access, and rate-limit behavior.
