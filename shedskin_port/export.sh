#!/bin/bash
# Build the pyc port of shedskin (issues/196 Step 1) in shedskin_port/build/:
#   build/upstream/shedskin   shedskin at the pinned commit, untouched
#   build/port/shedskin       the same plus pyc_port.patch and driver.py
# SHEDSKIN names the shedskin git checkout (default: ../shedskin beside pyc).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
SHEDSKIN=${SHEDSKIN:-$HERE/../../shedskin}
COMMIT=$(cat "$HERE/COMMIT")
B=$HERE/build
rm -rf "$B/upstream" "$B/port"
mkdir -p "$B/upstream" "$B/port"
git -C "$SHEDSKIN" archive "$COMMIT" shedskin | tar -x -C "$B/upstream"
cp -r "$B/upstream/shedskin" "$B/port/"
patch -s -d "$B/port" -p1 < "$HERE/pyc_port.patch"
cp "$HERE/driver.py" "$B/port/shedskin/driver.py"
cp "$HERE/phase1.py" "$B/port/phase1.py"  # Step 4 phase (1), beside the package
echo "shedskin $COMMIT -> $B/{upstream,port}"
