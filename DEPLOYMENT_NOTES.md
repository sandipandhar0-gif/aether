# AETHER deployment prep

This project has a Docker entrypoint for a cloud host that supports Docker deployments. **Do not deploy publicly yet.** The current API has no real account authentication; browser profile IDs are not a security boundary and users could potentially access another profile's data by guessing or changing request headers.


## Required before public deployment
- Implement and test server-side signup/login and secure session/token handling.
- Replace client-supplied profile IDs with the authenticated user's database ID in every chat, memory, history, and chat-list query.
- Add password reset or recovery, rate limiting, input/output limits, secure cookie settings, and account deletion.
- Review data retention and model-provider disclosures; use a managed PostgreSQL instance and backups.
- Keep `DATABASE_URL` and `GEMINI_API_KEY` in the host's secret/environment settings only. Never commit `.env`.
- Configure HTTPS and restrict allowed origins as appropriate.
- Test with two throwaway accounts and verify complete data isolation before sharing.

## Container
A cloud host can build from the included Dockerfile. Set environment variables `DATABASE_URL`, `GEMINI_API_KEY`, and optional `AETHER_MODEL`. The app uses `PORT` supplied by the host.