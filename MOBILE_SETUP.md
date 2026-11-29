# AETHER Android app

AETHER uses Capacitor to package the existing mobile-friendly interface as an Android app.

## Cloud build (no Android Studio required)

1. Deploy the AETHER backend to Render using the included `render.yaml`. Complete the required environment variables in Render, including the Gemini API key, and verify the public HTTPS site works in a phone browser.
2. Use the existing AETHER GitHub repository. It can be public only while it contains source code and no secrets or private user data.
3. The source files are already uploaded to the repository. Keep `.env`, database files, and local secrets out of GitHub; the root `.gitignore` excludes these.
4. No repository variable is needed; the workflow asks for the public HTTPS Render URL when you run it.
5. Open **Actions → Build AETHER Android APK → Run workflow**. The workflow installs Java and Android build tools in GitHub's cloud runner, builds the debug APK, and uploads it as an artifact.
6. Open the completed workflow run, download the `AETHER-android-debug` artifact, extract it, and install `app-debug.apk` on your Android phone.

The APK loads the hosted AETHER web app, so the backend must remain deployed and reachable. The API and database stay on the server. Never put Gemini API keys or database credentials in the Android app or GitHub repository.

## Local build (optional)

Android Studio is not needed for the GitHub Actions route. For a local build, install Android Studio (includes the Android SDK and a supported JDK), set `AETHER_WEB_URL` to the deployed HTTPS address, run `npm run android:sync`, then build the debug APK from the Android project.