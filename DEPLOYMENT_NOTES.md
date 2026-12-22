# AETHER deployment prep

This project has a Docker entrypoint for a cloud host that supports Docker deployments. Account signup/login and server-side sessions are implemented, and chat/history/memory queries use a profile derived from an HttpOnly session or guest cookie. **Do not deploy publicly or share it with friends until the account-isolation test below passes against a disposable PostgreSQL database and the remaining production checks are completed.**


## Required before public deployment
- Run `aether_auth_isolation_test.py` against a disposable PostgreSQL database and verify two accounts cannot read each other's chats or memories. CI (`aether-checks.yml`) runs this plus the unit suite on every push and pull request.
- **Still missing:** password reset/recovery and account deletion. Add both before public launch.
- Rate limiting and CSRF origin checks are implemented but process-local (`_RATE_HITS` in `main.py`): with multiple workers or replicas, move the hit table to shared storage (Redis or the database).
- Review data retention and model-provider disclosures; use a managed PostgreSQL instance and backups.
- Keep `DATABASE_URL` and `GEMINI_API_KEY` in the host's secret/environment settings only. Never commit `.env` (copy `.env.example` to get started locally).
- HTTPS is required in production: keep `AETHER_COOKIE_SECURE=1` (Render sets this) so cookies get the Secure flag. Point `healthCheckPath` at `/readyz`, which verifies the database.
- Test with two throwaway accounts and verify complete data isolation before sharing.

## Container
A cloud host can build from the included Dockerfile. Set environment variables `DATABASE_URL`, `GEMINI_API_KEY`, and optional `AETHER_MODEL`. The app uses `PORT` supplied by the host. The image runs as a non-root user and ships a Docker `HEALTHCHECK` against `/healthz`.