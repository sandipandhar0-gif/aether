# AETHER deployment prep

This project has a Docker entrypoint for a cloud host that supports Docker deployments. Account signup/login and server-side sessions are implemented, and chat/history/memory queries use a profile derived from an HttpOnly session or guest cookie. **Do not deploy publicly or share it with friends until the account-isolation test below passes against a disposable PostgreSQL database and the remaining production checks are completed.**


## Required before public deployment
- Run `aether_auth_isolation_test.py` against a disposable PostgreSQL database and verify two accounts cannot read each other's chats or memories.
- Review cookie settings, CSRF protections, login/register rate limiting (currently process-local), password recovery, input/output limits, and account deletion.
- Add password reset or recovery, rate limiting, input/output limits, secure cookie settings, and account deletion.
- Review data retention and model-provider disclosures; use a managed PostgreSQL instance and backups.
- Keep `DATABASE_URL` and `GEMINI_API_KEY` in the host's secret/environment settings only. Never commit `.env`.
- Configure HTTPS and restrict allowed origins as appropriate.
- Test with two throwaway accounts and verify complete data isolation before sharing.

## Container
A cloud host can build from the included Dockerfile. Set environment variables `DATABASE_URL`, `GEMINI_API_KEY`, and optional `AETHER_MODEL`. The app uses `PORT` supplied by the host.