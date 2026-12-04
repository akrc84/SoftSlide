[app]
title = Softslide
package.name = softslide
# Change this to a domain you own before publishing (final app id: <domain>.<name>).
package.domain = io.github.akrc84
version = 1.0

source.dir = .
source.include_exts = py,png,wav,ttf
source.exclude_dirs = bin, .buildozer, .github, .vscode, __pycache__, tools, tests, docs, store, SoftSlide, build-logs, archive
# The picture art source; the game loads the PNGs rendered from it (tools/make_pictures.py).
source.exclude_patterns = pictures.py

requirements = python3,kivy

icon.filename = %(source.dir)s/assets/icon.png
# Loading screen (tools/make_presplash.py); the color must match the art's background.
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #2a1633
# Same background for the Android 12+ start screen.
android.add_resources = res/values-v31:values-v31

orientation = portrait
fullscreen = 0

android.archs = arm64-v8a, armeabi-v7a
android.minapi = 24
# Google Play requires new apps and updates to target Android 16 (API 36).
android.api = 36
# NDK r28+ builds native libraries aligned for 16 KB memory pages (a Play requirement for API 35+);
# CI checks the result with tools/check_16kb.sh.
android.ndk = 28c
# Play needs an Android App Bundle for releases; debug builds stay installable APKs.
android.release_artifact = aab
android.debug_artifact = apk
android.accept_sdk_license = True
android.allow_backup = True
# Short vibrations for slides and wins (a normal permission: no prompt).
android.permissions = VIBRATE
# Google Play Billing for Softslide Plus (billing.py). Play requires Billing Library 8+;
# the library adds the com.android.vending.BILLING permission itself.
# The two Kotlin entries fix "Duplicate class kotlin..." at Gradle's checkDebugDuplicateClasses: the billing
# library's AndroidX deps bring kotlin-stdlib 1.8.22 while another dep brings kotlin-stdlib-jdk7/jdk8 1.6.21,
# whose classes moved into kotlin-stdlib in 1.8. At 1.8.22 those two are empty shells, so pinning them
# removes the duplicates. Raise all three together if a newer library needs a newer Kotlin.
android.gradle_dependencies = com.android.billingclient:billing:9.1.0, org.jetbrains.kotlin:kotlin-stdlib-jdk7:1.8.22, org.jetbrains.kotlin:kotlin-stdlib-jdk8:1.8.22
android.enable_androidx = True

# python-for-android is pinned to one develop commit so builds are reproducible (this also fixes the
# Kivy and Python versions, which come from its recipes). The latest release, v2026.05.09, can't build
# this app: it fails installing Kivy's pure-Python dependencies (charset-normalizer Android wheels, pip
# 26.3), see https://github.com/kivy/python-for-android/issues/3411. The fix (PR #3366) is only on
# develop. Move back to a release tag once one newer than 2026-08-24 is published.
p4a.branch = develop
p4a.commit = 9562d1b4f306d0af1e76991c711114010dea4152

[buildozer]
log_level = 2
warn_on_root = 1
