# Releasing Softslide to Google Play

Builds run on GitHub Actions (`.github/workflows/android.yml`):
- **Push to `main`** → debug APK (artifact `softslide-debug-apk`) to install on a phone for testing.
- **Push a tag `v*`** (e.g. `v1.0.0`), or **Actions → Build Android app → Run workflow** with *release*
  ticked → signed **AAB** (artifact `softslide-release-aab`) to upload to Play.

Every build runs the unit tests first and checks the native libraries for 16 KB page alignment.

## One-time setup: the upload key

Google Play signs the app for users ("Play App Signing"); you sign uploads with your own **upload key**.

Do this yourself in a PowerShell window; never paste the passwords into a chat or a file in this repo.

1. Create the keystore in a folder **outside** the project. `keytool` comes with Java; on the dev PC it's
   in `C:\Program Files\Microsoft\jdk-11.0.12.7-hotspot\bin` (on another machine, plain `keytool` if Java is
   on the PATH):
   ```powershell
   mkdir "$HOME\Documents\Softslide-keys"
   cd "$HOME\Documents\Softslide-keys"
   & "C:\Program Files\Microsoft\jdk-11.0.12.7-hotspot\bin\keytool.exe" -genkeypair -v -keystore softslide-upload.keystore -alias softslide -keyalg RSA -keysize 4096 -validity 10000
   ```
   It asks for a password twice (choose a strong one), then name/organization (fill in or press Enter)
   and `yes` to confirm. Java 9+ creates a PKCS12 keystore, where the key uses the same password.
2. **Back it up** now: the `.keystore` file plus its password, somewhere safe outside this PC (password
   manager or encrypted cloud storage). Never commit it (`.gitignore` blocks `*.keystore`/`*.jks`).
   If it's lost, Google can reset the upload key, but it takes days and a support request.
3. Copy it as text for GitHub:
   - PowerShell: `[Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\Documents\Softslide-keys\softslide-upload.keystore")) | Set-Clipboard`
   - Git Bash: `base64 -w0 softslide-upload.keystore`
4. In the repo: **Settings → Secrets and variables → Actions → New repository secret**, add:
   | Secret | Value |
   |---|---|
   | `KEYSTORE_BASE64` | the base64 text from step 3 |
   | `KEYSTORE_PASSWORD` | the keystore password |
   | `KEY_ALIAS` | `softslide` |
   | `KEY_PASSWORD` | the same password (PKCS12 keystores use one password) |
5. Test: **Actions → Build Android app → Run workflow**, pick the branch, tick **release**. The run should
   produce the `softslide-release-aab` artifact; a missing secret is reported clearly in the log.

## Each release

1. Bump `version` in `buildozer.spec` (e.g. `1.0` → `1.1`). Play rejects an upload whose version code it
   has seen before, and the version code is derived from this.
2. Commit, then tag and push: `git tag v1.1.0 && git push origin v1.1.0`.
3. When the workflow finishes, download `softslide-release-aab` from the run's page.
4. Play Console → Testing (or Production) → Create new release → upload the `.aab` → add release notes →
   review and roll out.

First upload only: Play Console asks you to enroll in Play App Signing; accept the default
(Google-generated app signing key).

## Softslide Plus (in-app purchase)
- The product (`softslide_plus`, €2.00) is created in Play Console once an AAB with the billing library has
  been uploaded to any track. Setup and test-purchase steps: `store/LISTING.md` → "Softslide Plus product".
- Purchases only work in builds installed from Google Play (a testing track), not in a sideloaded debug APK.
  On a sideloaded APK the Plus screen shows "Purchases aren't available right now".
- To try the purchase flow on a computer: `python main.py --debug` uses a simulated store.

## Before the very first upload
- [ ] A debug APK from CI installed and played on a real phone: sounds, vibration, Share on the Daily
      win panel, choosing a photo (try a portrait photo taken with the camera), back button behaviour.
- [ ] Play Console paperwork done: see `store/LISTING.md`.
