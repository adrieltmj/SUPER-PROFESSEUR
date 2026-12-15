# Android candidate build repair

Run 49506632127, job 152411244848, failed before Gradle assembly: `sdkmanager: command not found` (127). Explicit Android SDK setup via android-actions/setup-android@v4; provision platform-tools, Android API 35 and build-tools 34.0.0, check required files before Gradle. Java setup updated to v5 following runner warning. Re-run the gated candidate pipeline; no release publication or signing beyond debug APK. The Android candidate still requires a separate trusted local backend. No device test or standalone model is claimed.
