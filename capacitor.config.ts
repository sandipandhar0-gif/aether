import type { CapacitorConfig } from '@capacitor/cli';

const liveWebUrl = process.env.AETHER_WEB_URL;

const config: CapacitorConfig = {
  appId: 'com.aether.ai',
  appName: 'AETHER',
  webDir: 'static',
  bundledWebRuntime: false,
  android: {
    allowMixedContent: false
  },
  // Set AETHER_WEB_URL to the deployed HTTPS AETHER address before building.
  // This lets interface updates reach everyone without rebuilding the APK.
  ...(liveWebUrl ? { server: { url: liveWebUrl, cleartext: false } } : {})
};

export default config;