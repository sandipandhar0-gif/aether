# AETHER

AETHER is a FastAPI + PostgreSQL AI chat app with a Capacitor Android wrapper.

## Important security notes

- Never commit `.env`, API keys, database dumps, passwords, signing keys, or local.properties.
- This repository is public. Never commit secrets or private user data.
- The Gemini API key belongs only in the backend host's environment variables. Do not put it in the Android app or GitHub Actions.
- Each guest browser profile has its own guest identity. Signed-in accounts have separate profiles.

## Deploy the backend first

1. Create a Render account and choose **New + → Blueprint**.
2. Connect this repository and select the `render.yaml` blueprint.
3. Create the PostgreSQL database when prompted.
4. In the Render service environment, set `GEMINI_API_KEY` to your Gemini API key. Keep it secret.
5. Wait for the service to deploy, then open its HTTPS URL and confirm the AETHER page loads.

The Android build uses that same public HTTPS URL to load the hosted AETHER app and API. A local LAN address such as 192.168.x.x will not work for friends outside your Wi-Fi.

## Build the Android APK without Android Studio

1. Push this project to a private GitHub repository. Include `package-lock.json`, `android/`, `static/`, `main.py`, `requirements.txt`, `Dockerfile`, and `render.yaml`.
2. In GitHub, open **Actions → Build AETHER Android APK → Run workflow**.
3. Enter the public Render HTTPS URL, for example `https://your-service.onrender.com`.
4. Wait for the workflow to finish successfully.
5. Open the workflow run, scroll to **Artifacts**, and download `AETHER-android-debug`. Extract the ZIP to get `app-debug.apk`.

This workflow creates a debug APK for testing and personal sharing. It is not a Play Store release or a signed production release.

## Local development

- Backend: `python -m uvicorn main:app --host 0.0.0.0 --port 8000`
- Web dependencies: `npm ci`
- Android sync: `npm run android:sync`

The backend needs `DATABASE_URL` and `GEMINI_API_KEY` in a local `.env` file for local use.