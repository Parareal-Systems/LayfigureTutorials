#!/usr/bin/env bash
# Raise the patch number in the manifest (0.2.0 -> 0.2.1), if the add-on changed since that version came out.
# The pipeline runs it on main. It prints the new version, or nothing when there is nothing to raise: the version in
# the manifest is not out yet (no tag v<version>), or only tests and docs changed. Needs the repository's tags.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")/.."
manifest=layfigure_tutorials/blender_manifest.toml
version="$(sed -n 's/^version = "\([0-9]*\.[0-9]*\.[0-9]*\)"$/\1/p' "$manifest")"
[ -n "$version" ] || { echo "No version like 1.2.3 in $manifest" >&2; exit 1; }

git rev-parse -q --verify "refs/tags/v$version" > /dev/null || exit 0
changed="$(git diff --name-only "v$version" HEAD -- layfigure_tutorials build.sh)"
[ -n "$changed" ] || exit 0

next="${version%.*}.$(( ${version##*.} + 1 ))"
sed -i "s/^version = \"$version\"\$/version = \"$next\"/" "$manifest"
echo "$next"
