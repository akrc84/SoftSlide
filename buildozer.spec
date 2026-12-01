[app]
title = Softslide
package.name = slidepuzzle
# Change this to a domain you own before publishing (final app id: <domain>.<name>).
package.domain = org.example
version = 1.0

source.dir = .
source.include_exts = py,png
source.exclude_dirs = bin, .buildozer, .github, .vscode, __pycache__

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

[buildozer]
log_level = 2
warn_on_root = 1
