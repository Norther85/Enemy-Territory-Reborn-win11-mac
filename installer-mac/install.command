#!/bin/bash
# Installs Enemy Territory Reborn on a Mac with Apple silicon and leaves one app, "Enemy Territory Reborn.app".
# Start it in the Terminal: type bash and a space, drag this file into the window, press Enter.
#
# If the ready app lies next to this file, it is used. If not, the game is built here from its source: this script gets
# everything that needs, from the official places, and checks it. No game files are in the package: pak0.pk3 to pak2.pk3
# come from your own Enemy Territory, or from the free original after you accepted its licence.
#
#   --to FOLDER     where the app goes, /Applications if nothing is said
#   --game FOLDER   your Enemy Territory, the folder with pak0.pk3, pak1.pk3 and pak2.pk3
#   --hd FILE       the texture pack hd_4x.pk3; --no-hd leaves it out
#   --yes           asks nothing
#   --build         builds the game even if the ready app is there
#   --build-only    builds the app without game files into the work folder and stops
#   --work FOLDER   where to build; it stays there, so the next time is quicker
#
# To remove the game: move the app to the Trash, and with it, for the settings,
# the folder "Enemy Territory Reborn" in the Library/Application Support of your home folder.
set -uo pipefail

NAME='Enemy Territory Reborn'
# Where the ready texture pack can be downloaded, for example https://github.com/WHO/WHAT/releases/download/VERSION. Empty: nowhere.
RELEASE_URL=''

# What is fetched, and how it is known to be the right thing
ETL_URL='https://github.com/etlegacy/etlegacy.git'
ETL_COMMIT=28403bc26ad3a29d9ae7914afb6fe0891e7e4c04
LIBS_URL='https://github.com/etlegacy/etlegacy-libs.git'
LIBS_COMMIT=6bf44adf4781a49713a1c81ba5de3bd0165339c5
CMAKE_URL='https://github.com/Kitware/CMake/releases/download/v4.2.3/cmake-4.2.3-macos-universal.tar.gz'
CMAKE_SHA=c2302d3e9c48daabee5ea7c4db4b2b93b989bcc89dae8b760880e00120641b5b
MVK_URL='https://github.com/KhronosGroup/MoltenVK/releases/download/v1.4.2/MoltenVK-macos.tar'
MVK_SHA=f95765a6229cb7b915990a2890ce12ebe36a730b021545d3d52ae69ce4c4024e
ORIGINAL_URLS='https://cdn.splashdamage.com/downloads/games/wet/WolfET.2.60d.dmg https://mirror.etlegacy.com/vanilla-files/WolfET.2.60d.dmg'
ORIGINAL_SHA=764cebe732ad3bd79e278371c489fe129e15b6191100396422fa82a3667798a3
PAKS='pak0.pk3:9558347f477bfbdc65b06768ce2e31d1 pak1.pk3:2502d531f5505d920ee1129baf392925 pak2.pk3:256da2aa10c43728f36515ddad1aa582'
# the intro is a file of its own, and many copies of the game lack it
INTRO=video/etintro.roq
INTRO_SHA=9710b6c7b0654109eecd0273ccee7868e49103cc796ecacaafe7f934573a8c7e
LICENCE=EULA_Wolfenstein_Enemy_Territory.txt
HD_NAME=hd_4x.pk3
HD_SIZE=1380522914
HD_MD5=f9878ea7897e3dad88693bbea7235926

# Only what every Mac has: whatever else is installed here, or set for other work, must not get into the game
for v in $(compgen -e); do
    case $v in
        HOME | USER | LOGNAME | TERM | LANG | LC_* | *_proxy | *_PROXY | __CF* | XPC_*) ;;
        *) unset "$v" 2>/dev/null ;;
    esac
done
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0

HERE=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd -P) || HERE=$PWD
TO='' GAME='' HD='' NO_HD='' YES='' WORK='' BUILD='' BUILD_ONLY='' KEEP='' LOG='' STAGED='' MNT=''
STARTED=$SECONDS

say() { printf '\n\033[1m%s\033[0m\n' "$1"; }
info() { printf '   %s\n' "$1"; }
fail() {
    printf '\n\033[1;31m%s\033[0m\n' "$1" >&2
    if [ -n "$LOG" ] && [ -s "$LOG" ]; then
        printf '\nThe last lines of %s:\n' "$LOG" >&2
        tail -n 12 "$LOG" | cut -c1-240 | sed 's/^/   /' >&2
    fi
    exit 1
}
ask() { # QUESTION: the answer goes to $answer
    answer=''
    [ -z "$YES" ] || return 0
    printf '%s ' "$1"
    if [ -t 0 ]; then read -r answer; else read -r answer 2>/dev/null </dev/tty; fi || fail 'Stopped: there is nobody to answer. Use --yes.'
    # a folder dragged into the Terminal comes with quotes or backslashes
    case $answer in \'*\') answer=${answer#\'}; answer=${answer%\'} ;; *\\*) answer=$(printf '%s' "$answer" | sed 's/\\\(.\)/\1/g') ;; esac
    answer=$(printf '%s' "$answer" | sed -e 's/^ *//' -e 's/ *$//')
}
yes_to() { ask "$1 [Y/n]"; case $answer in [nN]*) return 1 ;; esac; }
unmount() {
    [ -n "$MNT" ] || return 0
    hdiutil detach "$MNT" >/dev/null 2>&1 || hdiutil detach "$MNT" -force >/dev/null 2>&1
    rmdir "$MNT" 2>/dev/null
    MNT=''
}
finish() {
    unmount
    [ -z "$STAGED" ] || rm -rf "$STAGED"
    [ -z "$WORK" ] || rm -f "$WORK/running"
}
trap finish EXIT
trap 'printf "\nStopped.\n"; exit 130' INT TERM HUP

while [ $# -gt 0 ]; do
    case $1 in
        --to) TO=${2:-}; shift ;;
        --game) GAME=${2:-}; shift ;;
        --hd) HD=${2:-}; shift ;;
        --no-hd) NO_HD=1 ;;
        --yes) YES=1 ;;
        --build) BUILD=1 ;;
        --build-only) BUILD=1 BUILD_ONLY=1 ;;
        --work) WORK=${2:-} KEEP=1; shift ;;
        -h | --help) sed -n '2,/^set /p' "$0" | sed -e '$d' -e 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "Unknown: $1 (--help shows what there is)" ;;
    esac
    shift || break
done

# ---------------------------------------------------------------- helpers

sha() { shasum -a 256 "$1" 2>/dev/null | cut -d' ' -f1; }
size_of() { stat -f %z "$1" 2>/dev/null || echo 0; }
mount_of() { df -P "$1" 2>/dev/null | awk 'NR == 2 { sub(/^.*[0-9]+% +/, ""); print }'; }
free_mb() { df -Pm "$1" 2>/dev/null | awk 'NR == 2 { print $4 }'; }
copy() { cp -c "$1" "$2" 2>/dev/null || cp "$1" "$2"; } # without taking room twice, where the disk can do that

fetch() { # URL NAME SHA256
    local f="$WORK/downloads/$2" bar=-sS
    [ "$(sha "$f")" = "$3" ] && return 0
    [ ! -t 1 ] || bar=--progress-bar
    info "$2, from $(printf '%s' "$1" | cut -d/ -f3)"
    mkdir -p "$WORK/downloads"
    curl -fL --proto '=https' --connect-timeout 20 --retry 3 --retry-delay 2 -C - $bar -o "$f.part" "$1"
    if [ "$(sha "$f.part")" != "$3" ]; then
        [ "$(size_of "$f.part")" = 0 ] || info 'It did not arrive whole.'
        rm -f "$f.part"
        return 1
    fi
    mv "$f.part" "$f"
}

source_of() { # URL COMMIT FOLDER: git's own checksum, the commit, says whether it is the right one
    if [ "$(git -C "$3" rev-parse HEAD 2>/dev/null)" != "$2" ]; then
        rm -rf "$3"
        mkdir -p "$3"
        git -C "$3" init -q && git -C "$3" fetch -q --depth 1 "$1" "$2" || return 1
    fi
    git -C "$3" -c advice.detachedHead=false checkout -q --force "$2" && git -C "$3" clean -fdq -e /libs
}

good_game() { # FOLDER: the three original files are in it
    local p
    for p in $PAKS; do
        [ -f "$1/${p%%:*}" ] && [ "$(md5 -q "$1/${p%%:*}")" = "${p##*:}" ] || return 1
    done
}

good_intro() { [ "$(sha "$1")" = $INTRO_SHA ]; }

sign() { # APP: an app that never leaves this Mac needs no developer account
    xattr -cr "$1" 2>/dev/null
    codesign --force --sign - "$1" 2>"$WORK/sign.log" && codesign --verify --strict "$1" 2>>"$WORK/sign.log" || {
        LOG="$WORK/sign.log"
        return 1
    }
}

# ---------------------------------------------------------------- before anything is touched

printf '\033[1m%s\033[0m\n' "$NAME"
[ "$(uname -s)" = Darwin ] || fail 'This is for a Mac. For Windows there is another package.'
[ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ] || fail 'This Mac has an Intel processor. The game is made for Apple silicon (M1 and newer).'
[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 12 ] || fail 'macOS 12 or newer is needed.'
[ "$(id -u)" != 0 ] || fail 'Please start it without sudo: the game would belong to the wrong user.'

for f in "$HERE/files" "$HERE/.."; do [ -f "$f/VERSION" ] && FILES=$(cd "$f" && pwd -P) && break; done
[ -n "${FILES:-}" ] || fail 'The files next to this script are missing: unpack the whole zip first.'
VERSION=$(tr -d '[:space:]' <"$FILES/VERSION")
PATCHES=$FILES; [ -f "$PATCHES/mac.patch" ] || PATCHES=$FILES/patches
SHADERS=$FILES/shaders; [ -d "$SHADERS" ] || SHADERS=$HERE/shaders
for f in "$PATCHES/reborn.patch" "$PATCHES/mac.patch" "$SHADERS"; do [ -e "$f" ] || fail "Missing: $f. Unpack the whole zip first."; done
# tells this game from an older one of the same version. LC_ALL: the order of the files depends on the language otherwise
STAMP="$VERSION $(export LC_ALL=C; cat "$PATCHES/reborn.patch" "$PATCHES/mac.patch" "$SHADERS"/*.spv "${BASH_SOURCE[0]:-$0}" 2>/dev/null | shasum -a 256 | cut -c1-16)"

if [ -z "$TO" ] && [ -z "$BUILD_ONLY" ]; then
    ask 'Where should the game go? Drag a folder here, or press Enter for the Applications folder:'
    TO=${answer:-/Applications}
fi
TO=${TO:-$HOME}
case $TO in "~") TO=$HOME ;; "~/"*) TO=$HOME/${TO#\~/} ;; esac
if [ "$TO" = /Applications ] && [ ! -w "$TO" ]; then TO=$HOME/Applications; fi
mkdir -p "$TO" 2>/dev/null
[ -d "$TO" ] && [ -w "$TO" ] || fail "It is not possible to write to $TO. Choose another folder."
TO=$(cd "$TO" && pwd -P)
APP="$TO/$NAME.app"
MOUNT=$(mount_of "$TO")
case $(diskutil info -plist "$MOUNT" 2>/dev/null | plutil -extract FilesystemType raw - 2>/dev/null) in
    apfs | hfs) ;;
    *) fail "An app cannot live on this disk, because of its format: $MOUNT. Choose a folder on a Mac disk." ;;
esac

if [ -z "$WORK" ]; then # on the same disk as the game: a second one may have no room
    case $MOUNT in
        / | /System/Volumes/Data) WORK=$HOME/Library/Caches/et-reborn ;;
        *) WORK=$MOUNT/.et-reborn-$(id -u) ;;
    esac
fi
mkdir -p "$WORK/tmp" || fail "It is not possible to write to $WORK."
WORK=$(cd "$WORK" && pwd -P)
export TMPDIR=$WORK/tmp
if [ -f "$WORK/running" ] && kill -0 "$(cat "$WORK/running")" 2>/dev/null; then
    p=$WORK; WORK=''
    fail "The installer is running already (its work is in $p)."
fi
echo $$ >"$WORK/running"
caffeinate -i -w $$ & # a Mac that falls asleep breaks a download off

playing() { pgrep -f "$APP/Contents/MacOS/" >/dev/null; }
[ -n "$BUILD_ONLY" ] || ! playing || fail 'The game is running: quit it first.'

# ---------------------------------------------------------------- the app without game files

tools_ready() {
    xcode-select -p >/dev/null 2>&1 || return 1
    printf 'int main(void) { return 0; }\n' >"$WORK/tmp/t.c"
    LOG=$WORK/tools.log
    { clang -arch arm64 -o "$WORK/tmp/t" "$WORK/tmp/t.c" && "$WORK/tmp/t" && git --version; } >"$LOG" 2>&1 && LOG=''
}

get_tools() {
    tools_ready && return
    if ! xcode-select -p >/dev/null 2>&1; then
        LOG=''
        say "Apple's command line tools"
        info 'They turn the source into a game, and are free. macOS now asks in a window of its own:'
        info 'click Install there and accept. This can take a while; the script goes on by itself.'
        xcode-select --install >/dev/null 2>&1
        while ! tools_ready; do
            LOG=''
            sleep 5
        done
    else
        fail "Apple's command line tools do not work. If it is about a licence, enter: sudo xcodebuild -license"
    fi
}

build() {
    local src=$WORK/source out=$WORK/build game=$WORK/game cmake f r pid done_ settings
    [ "$(free_mb "$WORK")" -ge 2000 ] || fail "Not enough room on $(mount_of "$WORK"): 2 GB are needed to build."
    get_tools

    say 'Getting the source and the tools (190 MB)'
    fetch "$CMAKE_URL" cmake.tar.gz $CMAKE_SHA || fail 'CMake could not be loaded. Check the connection and start again: what has arrived is kept.'
    fetch "$MVK_URL" MoltenVK.tar $MVK_SHA || fail 'MoltenVK could not be loaded. Check the connection and start again: what has arrived is kept.'
    info 'ET: Legacy, from github.com'
    LOG=$WORK/source.log
    { source_of "$ETL_URL" $ETL_COMMIT "$src" && source_of "$LIBS_URL" $LIBS_COMMIT "$src/libs"; } >"$LOG" 2>&1 ||
        fail 'The source could not be loaded. Check the connection and start again.'
    { git -C "$src" apply --whitespace=nowarn "$PATCHES/reborn.patch" && git -C "$src" apply --whitespace=nowarn "$PATCHES/mac.patch"; } >"$LOG" 2>&1 ||
        fail 'Our changes do not fit the source. That is a mistake in this package.'
    rm -rf "$WORK/cmake" "$WORK/moltenvk" "$WORK/shaders"
    mkdir -p "$WORK/cmake" "$WORK/moltenvk"
    { tar -xf "$WORK/downloads/cmake.tar.gz" -C "$WORK/cmake" --strip-components 1 && tar -xf "$WORK/downloads/MoltenVK.tar" -C "$WORK/moltenvk"; } >"$LOG" 2>&1 ||
        fail 'Unpacking failed.'
    cp -R "$SHADERS" "$WORK/shaders"
    cmake=$WORK/cmake/CMake.app/Contents/bin/cmake

    say 'Building the game'
    LOG=$WORK/build.log
    # nothing from Homebrew and the like: the app would need it on every other Mac too.
    # Nor the path of this folder, with your name in it: the compiler writes it into the programs if it is not told otherwise
    {
        echo 'set(CMAKE_IGNORE_PREFIX_PATH /opt/homebrew /usr/local /opt/local /sw)'
        for f in C CXX OBJC; do printf 'set(CMAKE_%s_FLAGS_INIT "\\"-ffile-prefix-map=%s/=\\"")\n' $f "$WORK"; done
    } >"$WORK/mac.cmake"
    export CI=true CI_ETL_DESCRIBE=$VERSION
    # what an earlier run left was made with its settings
    settings=$(cat "$WORK/mac.cmake" "${BASH_SOURCE[0]:-$0}" | shasum -a 256 | cut -c1-16)
    [ "$(cat "$out/settings" 2>/dev/null)" = "$settings" ] || rm -rf "$out"
    "$cmake" -S "$src" -B "$out" -G 'Unix Makefiles' -DCMAKE_TOOLCHAIN_FILE="$WORK/mac.cmake" \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=12.0 \
        -DBUNDLED_LIBS=ON -DBUNDLED_MOLTENVK=OFF -DBUILD_SERVER=OFF -DBUILD_CLIENT=ON -DBUILD_MOD=ON -DBUILD_SERVER_MOD=ON \
        -DFEATURE_RENDERER1=ON -DFEATURE_RENDERER2=OFF -DFEATURE_RENDERER_VULKAN=ON -DRENDERER_DYNAMIC=ON \
        -DVK_SHADER_PREBUILT_DIR="$WORK/shaders" -DFEATURE_AUTOUPDATE=OFF -DINSTALL_EXTRA=OFF -DCMAKE_INSTALL_PREFIX="$game" \
        >"$LOG" 2>&1 || fail 'Preparing the build failed.'
    printf '%s\n' "$settings" >"$out/settings"
    "$cmake" --build "$out" --parallel "$(sysctl -n hw.ncpu)" >>"$LOG" 2>&1 &
    pid=$!
    while kill -0 $pid 2>/dev/null; do
        if [ -t 1 ]; then
            done_=$(grep -oE '^\[ *[0-9]+%\]' "$LOG" | tail -1)
            printf '\r   %s ' "${done_:-[  0%]}"
        fi
        sleep 1
    done
    wait $pid || fail 'Building failed.'
    [ ! -t 1 ] || printf '\r   [100%%]\n'
    rm -rf "$game" "$WORK/ready"
    "$cmake" --install "$out" >>"$LOG" 2>&1 || fail 'Putting the game together failed.'

    READY="$WORK/ready/$NAME.app"
    r=$READY/Contents/Resources
    mkdir -p "$WORK/ready"
    {
        cp -R "$game/bin/$NAME.app" "$WORK/ready/" && mkdir -p "$READY/Contents/Frameworks" "$r/licences" &&
            cp -R "$game/lib/etlegacy/etmain" "$game/lib/etlegacy/legacy" "$r/" && cp "$game"/lib/etlegacy/librenderer_*_mac "$r/" &&
            lipo "$WORK/moltenvk/MoltenVK/MoltenVK/dynamic/dylib/macOS/libMoltenVK.dylib" -thin arm64 -output "$READY/Contents/Frameworks/libMoltenVK.dylib" &&
            cp "$game/lib/etlegacy/COPYING.txt" "$r/licences/Enemy Territory Reborn, ET Legacy.txt" &&
            cp "$WORK/moltenvk/MoltenVK/LICENSE" "$r/licences/MoltenVK.txt" && printf '%s\n' "$STAMP" >"$r/build.txt"
    } >>"$LOG" 2>&1 || fail 'Putting the app together failed.'
    # everything in it has to be there on any Mac
    if otool -L "$READY/Contents/MacOS/$NAME" "$r"/*_mac "$r"/legacy/*_mac "$READY/Contents/Frameworks/libMoltenVK.dylib" |
        grep -E '^[[:space:]]' | grep -vE '^[[:space:]]+(/usr/lib/|/System/Library/|@rpath/libMoltenVK|[^/ ]*_mac |.*/(librenderer_|cgame|ui|qagame|tvgame)[a-z0-9_]*_mac )' >"$WORK/libraries.log"; then
        LOG=$WORK/libraries.log
        fail 'The game needs something that is not part of macOS.'
    fi
    LOG=''
    for f in "$READY"/Contents/Frameworks/*.dylib "$r"/*_mac "$r"/legacy/*_mac; do
        codesign --force --sign - "$f" 2>"$WORK/sign.log" || { LOG=$WORK/sign.log; fail 'Signing failed.'; }
    done
    sign "$READY" || fail 'Signing the app failed.'
}

READY=''
if [ -z "$BUILD" ]; then
    # the one in the package, or the installed one if it is this very version
    if [ -d "$HERE/$NAME.app" ]; then
        READY="$HERE/$NAME.app"
        codesign --verify --strict "$READY" 2>/dev/null && [ -f "$READY/Contents/Resources/build.txt" ] ||
            fail 'The app in this package is not whole: load the zip again and unpack it.'
    elif [ "$(cat "$APP/Contents/Resources/build.txt" 2>/dev/null)" = "$STAMP" ]; then
        READY=$APP
    fi
fi
if [ -n "$BUILD_ONLY" ]; then
    build
    say 'Ready'
    info "$READY"
    exit 0
fi

# ---------------------------------------------------------------- the original files

find_game() {
    local d
    [ -z "$GAME" ] || {
        for d in "$GAME" "$GAME/etmain"; do good_game "$d" && printf '%s' "$d" && return; done
        return 1
    }
    for d in "$APP/Contents/Resources/etmain" "$HERE" "$HERE/etmain" "$WORK/original" \
        "$HOME/Library/Application Support/$NAME/etmain" "$HOME/Library/Application Support/etlegacy/etmain" \
        /Applications/etmain /Applications/*/etmain "$HOME"/Applications/*/etmain "$TO"/*/etmain; do
        [ -f "$d/pak0.pk3" ] && good_game "$d" && printf '%s' "$d" && return
    done
    mdfind "kMDItemFSName == 'pak0.pk3'" 2>/dev/null | while IFS= read -r d; do
        good_game "$(dirname "$d")" && dirname "$d" && break
    done | head -1
}

original_game() { # the free one from its makers, to $WORK/original; fails if the player does not want it
    local u image=$WORK/downloads/WolfET.2.60d.dmg licence=$FILES/$LICENCE p from
    [ -f "$licence" ] || licence=$HERE/$LICENCE
    [ -f "$licence" ] || fail "Missing: $LICENCE. Unpack the whole zip first."
    info 'The original is free, and comes from Splash Damage, who made it: 257 MB.'
    info 'You have to accept the licence of id Software first.'
    if ! open -e "$licence" 2>/dev/null; then cat "$licence"; else info 'It opens now in a window of its own.'; fi
    ask '   Do you accept it? Enter yes or no:'
    case $answer in [yY][eE][sS]) ;; *) return 1 ;; esac
    [ "$(free_mb "$WORK")" -ge 900 ] || fail "Not enough room on $(mount_of "$WORK"): 900 MB are needed for the original game."
    for u in $ORIGINAL_URLS; do fetch "$u" WolfET.2.60d.dmg $ORIGINAL_SHA && break; done
    [ -f "$image" ] || fail 'The original game could not be loaded. Check the connection and start again: what has arrived is kept.'
    LOG=$WORK/original.log
    mkdir -p "$WORK/original/video"
    MNT=$(mktemp -d "$(getconf DARWIN_USER_TEMP_DIR)et-reborn.XXXXXX") # macOS refuses a place on an external disk
    # the image asks for the same licence once more
    printf 'Y\n' | PAGER=/bin/cat hdiutil attach "$image" -readonly -nobrowse -noautoopen -noverify -mountpoint "$MNT" >"$LOG" 2>&1 || fail 'The original game could not be opened.'
    from=$(find "$MNT" -name pak0.pk3 -print 2>/dev/null | head -1)
    for p in $PAKS $INTRO:; do cp "$(dirname "$from")/${p%%:*}" "$WORK/original/${p%%:*}" 2>>"$LOG"; done
    unmount
    good_game "$WORK/original" || fail 'The files of the original game are not the expected ones.'
    LOG=''
}

say 'Looking for your Enemy Territory'
FROM=$(find_game)
[ -n "$FROM" ] || [ -z "$GAME" ] || fail "The original pak0.pk3, pak1.pk3 and pak2.pk3 (version 2.60b) are not in $GAME."
[ -n "$FROM" ] || [ -z "$YES" ] || fail "$(printf '%s\n%s' 'It was not found on this Mac. Say where it is with --game FOLDER, or start again without --yes:' 'the free original can be loaded, but only you can accept its licence.')"
while [ -z "$FROM" ]; do
    info 'It was not found. If you have it, drag its folder into this window and press Enter.'
    info 'If not, just press Enter: the original can be loaded for free.'
    ask '   Folder:'
    GAME=$answer
    if [ -z "$GAME" ]; then
        original_game || fail 'Without the original files there is no game. Nothing was installed.'
        FROM=$WORK/original
    else
        FROM=$(find_game) || { info 'The original pak0.pk3, pak1.pk3 and pak2.pk3 (version 2.60b) are not in it.'; FROM=''; }
    fi
done
info "$FROM"

find_intro() {
    local d
    for d in "$FROM" "$APP/Contents/Resources/etmain" "$WORK/original" "$HOME/Library/Application Support/$NAME/etmain"; do
        good_intro "$d/$INTRO" && printf '%s' "$d/$INTRO" && return
    done
    return 1
}
FILM=$(find_intro)
if [ -z "$FILM" ]; then
    info 'The intro film is not there. The game works without it, but the free original has it.'
    if [ -z "$YES" ] && yes_to '   Load the original too, for the film?' && original_game; then FILM=$(find_intro); fi
fi

# ---------------------------------------------------------------- the textures

find_hd() {
    local f
    for f in "$HD" "$HERE/$HD_NAME" "$HERE/../$HD_NAME" "$HOME/Downloads/$HD_NAME" "$WORK/downloads/$HD_NAME"; do
        [ -n "$f" ] && [ -f "$f" ] && printf '%s' "$f" && return
    done
}

PACK='' OLD_PACK=$APP/Contents/Resources/etmain/$HD_NAME
if [ -z "$NO_HD" ]; then
    say 'Upscaled textures'
    [ -z "$HD" ] || [ -f "$HD" ] || fail "There is no such file: $HD"
    PACK=$(find_hd)
    if [ -z "$PACK" ] && [ -f "$OLD_PACK" ]; then PACK=$OLD_PACK; fi
    if [ -z "$PACK" ] && [ -n "$RELEASE_URL" ] && yes_to '   Load the pack of upscaled textures, 1.3 GB?'; then
        [ "$(free_mb "$WORK")" -ge 3000 ] || fail 'Not enough room for the textures: 3 GB are needed.'
        info "$HD_NAME, from $(printf '%s' "$RELEASE_URL" | cut -d/ -f3)"
        mkdir -p "$WORK/downloads"
        curl -fL --proto '=https' --connect-timeout 20 --retry 3 -C - --progress-bar -o "$WORK/downloads/$HD_NAME" "$RELEASE_URL/$HD_NAME" && PACK=$WORK/downloads/$HD_NAME
    fi
    if [ -z "$PACK" ]; then
        info "$HD_NAME was not found, so the game gets its original textures."
        info 'To add them later, put the file next to this script or into Downloads, and start the script again.'
    elif [ "$(size_of "$PACK")" != $HD_SIZE ] || [ "$(md5 -q "$PACK")" != $HD_MD5 ]; then
        info "This pack is not whole, so it was left out. Load it again: $PACK"
        PACK=''
    else
        info "$PACK"
    fi
fi

# ---------------------------------------------------------------- one app of all that

[ -n "$READY" ] || build

say 'Making the app'
need=400
[ -z "$PACK" ] || [ "$PACK" = "$OLD_PACK" ] || need=1900
[ "$(free_mb "$TO")" -ge $need ] || fail "Not enough room on $MOUNT: $need MB are needed."
STAGED="$TO/.$NAME.new"
rm -rf "$STAGED"
mkdir -p "$STAGED" || fail "It is not possible to write to $TO."
new=$STAGED/$NAME.app
cp -cR "$READY" "$new" 2>/dev/null || { rm -rf "$new"; cp -R "$READY" "$new"; } || fail 'Copying the app failed.'
etmain=$new/Contents/Resources/etmain
for p in $PAKS; do
    f=${p%%:*}
    rm -f "$etmain/$f"
    copy "$FROM/$f" "$etmain/$f" && chmod 644 "$etmain/$f" || fail "Copying $f failed."
done
rm -f "$etmain/$HD_NAME" "$etmain/$INTRO"
if [ -n "$FILM" ]; then mkdir -p "$etmain/video" && copy "$FILM" "$etmain/$INTRO" && chmod 644 "$etmain/$INTRO" || fail 'Copying the intro film failed.'; fi
if [ -n "$PACK" ]; then copy "$PACK" "$etmain/$HD_NAME" && chmod 644 "$etmain/$HD_NAME" || fail 'Copying the textures failed.'; fi
sign "$new" || { get_tools && sign "$new"; } || fail 'Signing the app failed.' # an older macOS may need Apple's tools for it
LOG=''
# what went in is what came out
good_game "$etmain" || fail 'The game files were damaged on the way: is the disk all right?'
[ -z "$PACK" ] || [ "$(md5 -q "$etmain/$HD_NAME")" = $HD_MD5 ] || fail 'The textures were damaged on the way: is the disk all right?'

! playing || fail 'The game is running: quit it and start this script again.'
if [ -e "$APP" ]; then
    mv "$APP" "$STAGED/old.app" || fail "The old game could not be replaced. Allow the Terminal to do so: System Settings, Privacy & Security, App Management."
fi
mv "$new" "$APP" || { [ ! -e "$STAGED/old.app" ] || mv "$STAGED/old.app" "$APP"; fail "It is not possible to write to $TO."; }
rm -rf "$STAGED"
STAGED=''
touch "$APP"
[ -n "$KEEP" ] || { rm -rf "$WORK"; WORK=''; }

say "Ready, after $((SECONDS - STARTED)) seconds"
info "$APP"
info 'If macOS asks whether the game may find devices in your network, allow it: servers at home are not reachable without.'
if [ -z "$YES" ] && yes_to "   Start it now?"; then open "$APP"; fi
exit 0
