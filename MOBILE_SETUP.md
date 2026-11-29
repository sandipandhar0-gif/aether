# AETHER Android app

AETHER uses Capacitor to package the existing mobile-friendly interface as an Android app.

## Cloud build (no Android Studio required)

1. Deploy the AETHER backend to Render using the included `render.yaml`. Complete the required environment variables in Render, including the Gemini API key, and verify the public HTTPS site works in a phone browser.
2. Create a **private** GitHub repository for AETHER.
3. Upload the project source to that repository. Keep `.env`, database files, and local secrets out of GitHub; the root `.gitignore` excludes these.
4. In the GitHub repository, open **Settings → Secrets and variables → Actions → Variables** and add:
   - Name: `AETHER_WEB_URL`
   - Value: the public HTTPS Render URL for AETHER (for example, `https://your-service.onrender.com`)
5. Open **Actions → Build AETHER Android APK → Run workflow**. The workflow installs Java and Android build tools in GitHub's cloud runner, builds the debug APK, and uploads it as an artifact.
6. Open the completed workflow run, download the `AETHER-Android-debug` artifact, extract it, and install `app-debug.apk` on your Android phone.

The APK loads the hosted AETHER web app, so the backend must remain deployed and reachable. The API and database stay on the server. Never put Gemini API keys or database credentials in the Android app or GitHub repository.

## Local build (optional)

Android Studio is not needed for the GitHub Actions route. For a local build, install Android Studio (includes the Android SDK and a supported JDK), set `AETHER_WEB_URL` to the deployed HTTPS address, run `npm run android:sync`, then build the debug APK from the Android project.