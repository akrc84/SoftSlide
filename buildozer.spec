[app]
title = Softslide
package.name = slidepuzzle
# Change this to a domain you own before publishing (final app id: <domain>.<name>).
package.domain = org.example
version = 1.0

source.dir = .
source.include_exts = py,png,wav
source.exclude_dirs = bin, .buildozer, .github, .vscode, __pycache__, tools, tests

requirements = python3,kivy

icon.filename = %(source.dir)s/assets/icon.png
presplash.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #2a1633

orientation = portrait
fullscreen = 0

android.archs = arm64-v8a, armeabi-v7a
android.minapi = 24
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
