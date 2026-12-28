# AETHER

## Deploy AETHER to the cloud

[Open the AETHER Render Blueprint](https://dashboard.render.com/blueprint/new?repo=https://github.com/sandipandhar0-gif/aether)

Render will ask you to connect your GitHub account and review the web service and PostgreSQL database before creating them. Set `GROQ_API_KEY` in Render's secret environment-variable prompt; never paste it into GitHub or chat.

**Important about free hosting:** Render's free web service sleeps after 15 minutes of inactivity, and a free PostgreSQL database expires after 30 days. The database may be deleted after its grace period, taking AETHER's saved chats and memories with it. Treat free hosting as a temporary test only; use a paid database for long-term memory, with a parent/guardian handling any billing decision.

AETHER is a FastAPI + PostgreSQL AI chat app with a Capacitor Android wrapper.

## Important security notes

- Never commit `.env`, API keys, database dumps, passwords, signing keys, or local.properties.
- This repository is public. Never commit secrets or private user data.
- The Groq API key belongs only in the backend host's environment variables. Do not put it in the Android app or GitHub Actions.
- Each guest browser profile has its own guest identity. Signed-in accounts have separate profiles.

## Deploy the backend first

1. Create a Render account and choose **New + → Blueprint**.
2. Connect this repository and select the `render.yaml` blueprint.
3. Create the PostgreSQL database when prompted.
4. In the Render service environment, set `GROQ_API_KEY` to your Groq API key (from [console.groq.com](https://console.groq.com)). Keep it secret.
5. Optional but recommended: get a free key at [tavily.com](https://www.tavily.com) (1,000 searches/month) and set `TAVILY_API_KEY` in the same environment. Web search then runs on Tavily's own quota while Groq only writes the answer — so search never burns Groq quota. Without the key, web search is disabled. Two more optional groups: `OPENROUTER_API_KEY` (fallback when Groq is rate-limited or down) and `CF_ACCOUNT_ID` / `CF_API_TOKEN` (Cloudflare Workers AI image generation).
6. Wait for the service to deploy, then open its HTTPS URL and confirm the AETHER page loads.

The Android build uses that same public HTTPS URL to load the hosted AETHER app and API. A local LAN address such as 192.168.x.x will not work for friends outside your Wi-Fi.

## Build the Android APK without Android Studio

1. Keep this repository free of secrets and push the project files to GitHub. The Android project is generated during the workflow.
2. In GitHub, open **Actions → Build AETHER Android APK → Run workflow**.
3. Enter the public Render HTTPS URL, for example `https://your-service.onrender.com`.
4. Wait for the workflow to finish successfully.
5. Open the workflow run, scroll to **Artifacts**, and download `AETHER-android-debug`. Extract the ZIP to get `app-debug.apk`.

This workflow creates a debug APK for testing and personal sharing. It is not a Play Store release or a signed production release.

## Local development

- Backend: `python -m uvicorn main:app --host 0.0.0.0 --port 8000`
- Web dependencies: `npm ci`
- Android sync: `npm run android:sync`

The backend needs `DATABASE_URL` and `GROQ_API_KEY` in a local `.env` file for local use — copy `.env.example` and fill in the values.

### Tests

- Unit tests (no database needed): `python -m unittest discover -s tests -v`
- Account-isolation integration test (needs a live PostgreSQL and `httpx`): `python aether_auth_isolation_test.py`
- Browser JS syntax: `node --check static/app.js` (CI also checks `talk.js`, `app-mode.js`, `sw.js`)

### Health endpoints

- `GET /healthz` — liveness: the process is serving (used by the Docker `HEALTHCHECK`).
- `GET /readyz` — readiness: the database is reachable (Render `healthCheckPath`).