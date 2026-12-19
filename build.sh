#!/usr/bin/env bash
# Build the installable Blender extension: dist/layfigure_tutorials-<version>.zip (needs Layfigure)
#
#   ./build.sh              build, validate, then open Blender with both add-ons in a throwaway profile
#   ./build.sh --no-launch  build and validate only
#   BLENDER=/path/to/blender ./build.sh
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
BLENDER="${BLENDER:-blender}"
LAUNCH=1
[ "${1:-}" = "--no-launch" ] && LAUNCH=0
command -v "$BLENDER" >/dev/null || { echo "Blender not found (set BLENDER=/path/to/blender)" >&2; exit 1; }

cd "$HERE"
find layfigure_tutorials -name __pycache__ -prune -exec rm -rf {} +
mkdir -p dist
rm -f dist/layfigure_tutorials-*.zip

# --factory-startup keeps your own Blender preferences and add-ons out of the build.
"$BLENDER" --factory-startup --command extension build --source-dir layfigure_tutorials --output-dir dist
zip="$(ls dist/layfigure_tutorials-*.zip)"
"$BLENDER" --factory-startup --command extension validate "$zip"
find layfigure_tutorials -name __pycache__ -prune -exec rm -rf {} +

echo
echo "Built $HERE/$zip"
echo "Install: Blender > Preferences > Get Extensions > Install from Disk"

if [ "$LAUNCH" = 1 ]; then
  # Layfigure's own repository, beside this one
  base="${LAYFIGURE_PATH:-$HERE/../Layfigure}"
  [ -x "$base/build.sh" ] || { echo "(Layfigure not found at $base: set LAYFIGURE_PATH to open Blender with both add-ons)" >&2; exit 0; }
  main="$(ls -t "$base"/dist/layfigure-[0-9]*.zip 2>/dev/null | head -1 || true)"
  [ -n "$main" ] || { "$base/build.sh" --no-launch; main="$(ls -t "$base"/dist/layfigure-[0-9]*.zip | head -1)"; }
  BLENDER="$BLENDER" tools/try_in_blender.sh "$main" "$zip"
fi
