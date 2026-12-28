#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="$(python3 -c 'import plistlib; print(plistlib.load(open("info.plist", "rb"))["version"])')"
TAG="${1:-v$VERSION}"

if [[ "$TAG" != "v$VERSION" ]]; then
  echo "Tag $TAG does not match info.plist version v$VERSION" >&2
  exit 1
fi

RUNTIME_FILES=(
  info.plist
  icon.png
  projects.py
  open_unity.py
  open_rider.py
  open_terminal.py
  terminals.py
  unity_common.py
)

for file in "${RUNTIME_FILES[@]}"; do
  if [[ ! -f "$file" ]]; then
    echo "Missing runtime file: $file" >&2
    exit 1
  fi
done

DIST="$ROOT/dist"
mkdir -p "$DIST"
ASSET="$DIST/Unity-Launch-$VERSION.alfredworkflow"
rm -f "$ASSET"

zip -q -X "$ASSET" "${RUNTIME_FILES[@]}"

if ! unzip -Z1 "$ASSET" | grep -x 'info.plist' >/dev/null; then
  echo "Package check failed: info.plist is missing from archive root" >&2
  exit 1
fi

echo "$ASSET"
