#!/usr/bin/env bash
# Fail if any 64-bit native library in an APK or AAB isn't aligned for 16 KB memory pages.
# Google Play requires this for apps targeting Android 15+ (API 35+). Used by CI after each build.
# Usage: tools/check_16kb.sh bin/app.apk
set -euo pipefail

pkg="$1"
command -v readelf >/dev/null || { echo "readelf not found (install binutils)"; exit 1; }
dir="$(mktemp -d)"
trap 'rm -rf "$dir"' EXIT
unzip -q "$pkg" -d "$dir"

checked=0
bad=0
while IFS= read -r so; do
  # Not every *.so is a native library: python-for-android ships the app's Python code as an archive
  # named libpybundle.so. Only ELF files (magic bytes 7f 45 4c 46) are checked.
  if [ "$(head -c 4 "$so" | od -An -tx1 | tr -d ' \n')" != "7f454c46" ]; then
    echo "Skipping (not a native library): ${so#"$dir"/}"
    continue
  fi
  checked=$((checked + 1))
  aligns="$(readelf -lW "$so" | awk '$1 == "LOAD" { print $NF }')"
  if [ -z "$aligns" ]; then
    echo "Could not read LOAD segments: ${so#"$dir"/}"
    bad=1
    continue
  fi
  # Every LOAD segment must be aligned to at least 16 KB (0x4000).
  while read -r align; do
    if (( align < 16384 )); then
      echo "Not 16 KB aligned (LOAD align $align): ${so#"$dir"/}"
      bad=1
      break
    fi
  done <<< "$aligns"
done < <(find "$dir" -path '*arm64-v8a*' -name '*.so')

if (( checked == 0 )); then
  echo "No arm64-v8a native libraries found in $pkg"
  exit 1
fi
if (( bad )); then
  echo "16 KB page size check failed. See https://developer.android.com/guide/practices/page-sizes"
  exit 1
fi
echo "All $checked arm64-v8a libraries in $pkg are 16 KB aligned."
