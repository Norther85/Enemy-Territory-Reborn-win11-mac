#!/bin/bash
# Fetches ET: Legacy's source at our commit into etlegacy/ and puts our changes (patches/reborn.patch) into it. When the patch has
# changed since, the source is made anew. A source folder that this script did not make is left alone.
set -euo pipefail
cd "$(dirname "$0")/.."
COMMIT=28403bc26ad3a29d9ae7914afb6fe0891e7e4c04
LIBS=6bf44adf4781a49713a1c81ba5de3bd0165339c5
want="$COMMIT $(git hash-object --no-filters patches/reborn.patch)"
if [ -d etlegacy ]; then
    [ -f etlegacy/.git/reborn ] || { echo 'etlegacy/ is there already and stays as it is.'; exit 0; }
    [ "$(cat etlegacy/.git/reborn)" != "$want" ] || { echo 'The source is up to date.'; exit 0; }
fi
get() { # FOLDER URL COMMIT: the commit is git's own checksum of everything in it
    mkdir -p "$1"
    [ -e "$1/.git" ] || git -C "$1" init -q
    git -C "$1" config core.autocrlf false
    git -C "$1" config core.longpaths true
    git -C "$1" cat-file -e "$3^{commit}" 2>/dev/null || git -C "$1" fetch -q --depth 1 "$2" "$3"
    git -C "$1" -c advice.detachedHead=false checkout -q --force "$3"
}
echo 'Getting the source of ET: Legacy'
rm -f etlegacy/.git/reborn
get etlegacy https://github.com/etlegacy/etlegacy.git $COMMIT
get etlegacy/libs https://github.com/etlegacy/etlegacy-libs.git $LIBS
git -C etlegacy clean -fdq -e /libs
git -C etlegacy apply --whitespace=nowarn ../patches/reborn.patch
echo "$want" > etlegacy/.git/reborn
echo 'The source is ready.'
