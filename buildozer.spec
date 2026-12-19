[app]
title = Trump Venture Calculator
package.name = trumpventurecalculator
package.domain = org.openai.sandbox

source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.exclude_dirs = venv,.venv,bin,.buildozer,.git,__pycache__,tests
source.exclude_patterns = test_*.py,*.md

version = 0.2
requirements = python3,kivy

icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.jpg
android.presplash_color = #17191d

orientation = portrait
fullscreen = 0

# --- Android / modern-device settings -------------------------------------
android.api = 35
android.minapi = 24
android.ndk = 28c
android.archs = arm64-v8a
android.accept_sdk_license = True
android.allow_backup = True
android.debug_artifact = apk
android.release_artifact = apk
android.sdk_path = /usr/local/lib/android/sdk

# python-for-android: 'develop' carries the newer SDL2 / NDK 28 / 16 KB-page fixes
p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 1
