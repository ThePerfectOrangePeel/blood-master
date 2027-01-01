#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.blood/bin:$PATH"
OUT=$(blood rewrite --pass ffi-links 2>&1) || { echo "$OUT"; exit 1; }
echo "$OUT"
echo "$OUT" | grep -q "0 files would change" || { echo "ffi-links preview not clean"; exit 1; }
blood build ffialign --emit cdylib --emit-header header.h -o libffialign.so
grep -q "BLOOD_ALIGNAS" header.h
echo "ffi-links preview clean; header uses BLOOD_ALIGNAS"
