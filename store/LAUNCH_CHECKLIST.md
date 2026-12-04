# Softslide launch checklist

Status on 2026-12-01: the Android build works in CI (tests, debug APK, 16 KB page-size check all pass).
Everything below is what's left before Softslide is live on Google Play, in order.
Details live in [RELEASE.md](RELEASE.md) (building and signing) and [LISTING.md](LISTING.md) (Play Console).

## 1. Test the app on a real phone
Download `softslide-debug-apk` from the latest successful run in GitHub Actions, unzip it and install the
APK (allow "install unknown apps" for your browser or file manager). None of the Android-only features has
run on a device yet, so check:
- [ ] The loading screen has one even plum background (no white flash, no visible edges) and fades into the game
- [ ] The game starts, the daily treat appears, tiles slide by tap and by swipe
- [ ] Sounds play; the Sound toggle in Modes turns them off
- [ ] Vibration on slides and wins; the Haptics toggle turns it off
- [ ] Daily Puzzle: solve it, tap **Share**, and the share sheet opens with the result text and store link
- [ ] Gallery → **Your photo**: pick a photo (try one taken in portrait with the camera, it must not be
      sideways), the puzzle shows it, and **Change** picks another
- [ ] Buy a picture in the Gallery, solve it, and get "added to your gallery" with +30 coins
- [ ] Picture mode: Preview shows the picture for 3 seconds, and holding the board shows it until you let go
- [ ] Level up: the win panel shows thumbnails of what's new, and tapping one opens it
- [ ] Drag a tile toward the gap: only that tile and the ones between it and the gap move
- [ ] Swipe left/right in the Store and the Gallery: pages turn, and nothing gets bought by accident
- [ ] Back button: closes menus; on the board, the first press shows "Press back again to exit", the second exits
- [ ] Modes → **Exit game**: the app goes to the background, and opening it again continues the same board
- [ ] Leave the app and come back: progress is kept; closing and reopening keeps coins and unlocks
- [ ] Looks right on your screen size (nothing cut off), and the game feels smooth
- [ ] The **Plus** pill and Plus screen open (buying only works once installed from a Play testing track)
- [ ] Gallery → Your photo → **Edit**: the style previews appear (after buying Plus on the testing track,
      each style should change the photo; if the photo stays unchanged, the phone's GPU rejected the shader)

Anything broken: note what you did and what happened, and fix it before continuing.

## 2. Put the code on `main`
- [ ] Merge `develop` into `main` (GitHub Pages and the automatic build both use `main`)

## 3. Privacy policy online
- [ ] Repo **Settings → Pages**: deploy from branch `main`, folder `/docs`
- [ ] Check <https://akrc84.github.io/SoftSlide/privacy.html> opens

## 4. Signing key (one time) — see [RELEASE.md](RELEASE.md)
- [ ] Create the upload keystore with `keytool`
- [ ] Back it up outside the repo, together with its passwords
- [ ] Add the four GitHub secrets: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`

## 5. First release build
- [ ] Tag and push `v1.0.0` (or run the workflow by hand with *release* ticked)
- [ ] Check the run passes, including the 16 KB check on the AAB, and download `softslide-release-aab`

## 6. Play Console — see [LISTING.md](LISTING.md)
- [ ] Developer account (one-time fee) and identity verification, if you don't have them yet
- [ ] Search Play to make sure the name "Softslide" isn't taken
- [ ] Create the app; fill in the store listing (texts, icon, feature graphic, screenshots, contact email)
- [ ] App content: privacy policy URL, ads (none), app access, target audience 18+, content rating, data safety
      (declare Purchase history and Diagnostics for the billing library, see LISTING.md; check the CI step
      "List app permissions" shows only VIBRATE, BILLING, INTERNET and ACCESS_NETWORK_STATE)
- [ ] Enroll in Play App Signing on the first upload (accept the default)
- [ ] Set up a payments (merchant) profile, then create and activate the `softslide_plus` product at €2.00
      (LISTING.md → "Softslide Plus product")
- [ ] Add your testers as license testers so they can test-buy Plus without paying

## 7. Closed test (new personal accounts)
- [ ] Upload the AAB to a closed testing track
- [ ] Get at least 12 testers opted in and keep them for 14 days in a row; ask them to really play
- [ ] Test-buy Plus on a phone installed from the testing track: the sheet shows the price, buying unlocks
      everything, reinstalling restores it, a "slow test card" shows "Payment pending" and unlocks later,
      and refunding a test order in Order management takes Plus away on the next start
- [ ] Fix anything they report (bump `version` in `buildozer.spec` for each new upload)

## 8. Production
- [ ] Apply for production access, answering the questions about the test
- [ ] Create the production release with the AAB and release notes, then roll out

## Later / housekeeping
- [ ] Switch `p4a.branch`/`p4a.commit` in `buildozer.spec` back to a python-for-android release once one newer
      than 2026-08-24 is published (see the comment there); check the build still passes
- [ ] Update the GitHub Actions to versions that run on Node.js 24 (CI warns that Node.js 20 is deprecated;
      the pinned v4 actions still work for now)
- [ ] Delete the stray empty `SoftSlide/` folder and the local `deploy.log`
- [ ] Update `README.md` with the new features (sound, Daily share, own photo, Gallery)
