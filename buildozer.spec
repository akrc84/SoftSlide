[app]
title = Softslide
package.name = softslide
# Change this to a domain you own before publishing (final app id: <domain>.<name>).
package.domain = io.github.akrc84
version = 1.0

source.dir = .
source.include_exts = py,png,wav
source.exclude_dirs = bin, .buildozer, .github, .vscode, __pycache__, tools, tests, docs, store, SoftSlide

requirements = python3,kivy

icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #2a1633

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

# Pin python-for-android to a release tag so builds are reproducible (the default is the moving master branch).
# This also fixes the Kivy and Python versions, which come from that release's recipes.
p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 1
