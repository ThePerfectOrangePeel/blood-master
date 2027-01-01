#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q 'std.enc.hex_digit_lower' digit.blood || { echo "std.enc.hex_digit_lower not used"; exit 1; }
grep -q 'std.enc.hex_nibble' nibble.blood || { echo "std.enc.hex_nibble not used"; exit 1; }
echo "G12 verified"
