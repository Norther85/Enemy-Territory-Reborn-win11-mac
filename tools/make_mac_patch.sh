#!/bin/bash
# Writes patches/mac.patch: everything that etlegacy/ holds beyond its commit and patches/reborn.patch. The Mac's changes
# have a file of their own, so that whoever makes reborn.patch anew on another computer cannot lose them.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
export GIT_INDEX_FILE="$root/work/mac.index"
mkdir -p "$root/work"; rm -f "$GIT_INDEX_FILE"
git -C "$root/etlegacy" read-tree HEAD
git -C "$root/etlegacy" apply --cached "$root/patches/reborn.patch"
git -C "$root/etlegacy" diff --no-ext-diff --no-color --full-index --ignore-submodules > "$root/patches/mac.patch.new"
rm -f "$GIT_INDEX_FILE"
mv "$root/patches/mac.patch.new" "$root/patches/mac.patch"
grep -c '^diff ' "$root/patches/mac.patch" | sed 's/$/ files changed for the Mac/'
