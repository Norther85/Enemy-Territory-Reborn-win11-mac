#!/bin/bash
# Makes work/dist/ET-Reborn-VERSION-mac.zip, for friends or a release on GitHub: the app, built by the installer itself, the
# installer, our changes to ET: Legacy and a guide. Without game files and textures. Also puts the Mac's part of the mod
# file into server/parts/: without it no Mac can join the server. Runs on a Mac.
set -euo pipefail
cd "$(dirname "$0")/.."
NAME='Enemy Territory Reborn'
VERSION=$(tr -d '[:space:]' <VERSION)
WORK=$PWD/work/mac
STAGE="$WORK/zip/ET Reborn for Mac"
OUT=$PWD/work/dist/ET-Reborn-$VERSION-mac.zip

/bin/bash installer-mac/install.command --build-only --work "$WORK/release"

rm -rf "$WORK/zip"
mkdir -p "$STAGE/files" work/dist
cp -R "$WORK/release/ready/$NAME.app" installer-mac/install.command "installer-mac/READ ME.txt" "$STAGE/"
cp VERSION LICENSE patches/reborn.patch patches/mac.patch installer-mac/EULA_Wolfenstein_Enemy_Territory.txt "$STAGE/files/"
cp -R installer-mac/shaders "$STAGE/files/"

# nothing that is not ours to give away, and nothing about the one who makes the package
pk3=$(find "$STAGE" -name '*.pk3' -o -name '*.roq')
case $pk3 in *$'\n'* | '') false ;; */legacy/legacy_*.pk3) ;; *) false ;; esac || { printf 'Not made, game files are in it:\n%s\n' "$pk3" >&2; exit 1; }
mkdir -p "$WORK/zip/inside"
unzip -q "$pk3" -d "$WORK/zip/inside"
names=(-e "$PWD")
[ -n "${GITHUB_ACTIONS:-}" ] || names+=(-e "$HOME" -e "/$(id -un)/") # there it is nobody's name, and MoltenVK was built there too
if grep -rlaF "${names[@]}" "$WORK/zip"; then echo 'Not made: these files have your name or your folders in them.' >&2; exit 1; fi
codesign --verify --strict --deep "$STAGE/$NAME.app"

cp "$WORK/zip/inside/cgame_mac" "$WORK/zip/inside/ui_mac" server/parts/
rm -f "$OUT"
ditto -c -k --norsrc --noextattr --keepParent "$STAGE" "$OUT"
rm -rf "$WORK/zip"
printf '\n%s\n%s bytes, SHA-256 %s\nFor the server: server/parts/cgame_mac and ui_mac\n' "$OUT" "$(stat -f %z "$OUT")" "$(shasum -a 256 "$OUT" | cut -d' ' -f1)"
