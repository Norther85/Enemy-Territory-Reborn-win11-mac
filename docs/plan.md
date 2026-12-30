# Plan and findings

## Steps

1. Server in Docker with fast downloads. **Done, on one PC** (2026-12-30).
2. Mac part of the mod file (`cgame_mac`, `ui_mac`) and the Mac game, Vulkan over Metal: **done** (2026-12-30, by script and pictures; see Mac).
3. Windows game: frames a second, Vulkan against OpenGL, measured.
4. Wide menus and high resolutions: **done** (2026-12-30, by pictures; not clicked through by hand). 5. HD textures, as an optional pack: **done**. 6. Installers: **done** for Windows and the Mac (by script).

## Checks (by script, 2026-12-30)

Everything ran on one PC, so these speeds show what the programs can do; over the Internet the line is the limit.

| Check | Result |
|---|---|
| 60 MB map by web, by our game | about 0.6 s |
| The same through the game (`sv_dlRate 2000`) | 0.9 MB a second, and it breaks at 32 MB |
| Join from an empty folder, 18 MB mod file fetched | in the game after 5 s, OpenGL and Vulkan |
| `pak0.pk3`, configs and folders asked from the web part | refused |

## Two games at once (`tools/two_players.py`, 2026-12-30)

Two of our Windows games on one PC (RTX 5070) and its Docker server, one player in each team on Oasis, running and
shooting by script. They never met, so hits and deaths are not tested.

| | Vulkan | OpenGL |
|---|---|---|
| 1280x720, limit 125: frames a second | 125 | 125 |
| 1600x900, limit 500: frames a second | 500 | 499 |
| Work of the processor per frame at 500 (whole ms): middle, longest | 0, 1 | 1, 3 |
| Ping: middle, highest (first round) | 0, 12 | 1.5, 12 |
| Ping: middle, highest (second round) | 1, 48 | 3, 35 |

Server: 3 to 5% of one core, 112 MB, no hitch or error in its log. Graphics card: 8% at 125, 26 to 29% at 500, both games
together. `com_maxfps` allows 500 at most. Not tested: many players, a real network.

3440x1440 full screen, one game: 500 frames a second with both (the limit); graphics card 24 to 25% with Vulkan, 11 to 12% with OpenGL.

## Screen shapes (`tools/menu_pictures.py`, `game`, `team`)

ET: Legacy never stretches its menus; it kept a window of 608 units in the middle. Ours (`patches/reborn.patch`):
- `Cui_MenuWidth`: the window follows the screen up to 16:9 (821 units); 21:9 keeps that, in the middle. The menus take
  it as `__MENU_WIDTH`; server list, mods, replays and profiles got wider with it.
- New resolutions (modes 21 to 26: 1280x720, 1280x800, 1600x900, 2560x1080, 3440x1440, 3840x1600), listed by shape. The
  two menus that make a profile have a shorter list, the long one would run off the screen.
- 333 and 500 in the list of frame limits. `show_menu only NAME` for the pictures.

Looked at in 4:3, 16:10, 16:9 and 21:9: 12 main menus, 5 in-game ones, team, class and weapon choice, large map, compass,
scores, quick messages. The team screen stays 4:3 in the middle with a plain border: it is one painted picture.

## HD textures (`tools/make_hd.py`, `tools/hd_compare.py`)

**How it works.** A pack `etmain/hd_*.pk3` holds only pictures, `hd/CRC_SIZE.jpg|png`, named after the content of the picture
they stand in for. `R_LoadHdImage` (both renderers) looks there after reading the original; `r_hdTextures 0` turns it off
(OPTIONS, SYSTEM, ADVANCED GRAPHICS). A map with its own picture of the same name never gets a wrong one.
`FS_PakIsHd`: the server neither lists nor forbids such a pack, and nothing else can be read from it on a pure server.
A player could still make a pack with odd colours to see others better: fine among friends, to be thought of for a public server.

**Made on each player's own computer**, from the player's own `pak0-2.pk3`. Small graphics cards: `--max 1024`. A finished pack may be passed
on too, for nothing and only for Enemy Territory: the game's licence, section 2, lets a mod hold its textures (our reading, no lawyer's).

**The game's own pictures** (`pak0`): 573 textures, 326 for models, most 256 or smaller. The maker takes 1210 from pak0 to 2.

Measured with a trial pack, only enlarged softly (four times, up to 2048; 330 MB): lets itself be used on our server, 500 frames
a second (the limit, 1600x900, Vulkan); 12.8 s until in the game instead of 5.0; 2.1 GB of graphics memory instead of 0.3.
OpenGL: 496 frames a second, 22.1 s instead of 4.8, 0.75 GB instead of 0.03 (rough readings of the whole card).

**The pack we use** (the user's choice, 2026-12-30): Splatterladder HD Pack 2.6 by WolfRTCW, `sl-hdet2.6.zip`, 683,206,901 bytes, MD5
1838b84731cb08c9d696ded6b11ec150 (both from its ModDB page). No licence is stated there, so it is never part of our package.
ModDB refuses scripts: the installer opens the page, the player clicks, the installer waits for the file in Downloads,
checks size and MD5 and unpacks its `.pk3` files as `etmain/hd_*.pk3`.

`FS_ReadHdFile`: such a pack needs no conversion. Its pictures count by name, only for files that come from `pak0-2`, and only below
`textures/`, `models/`, `sprites/`; its shaders and menus are ignored; a picture that was solid stays solid.

What is in it: `z_hdet2.6.pk3`, 1245 pictures, every one for an original, 655 of them 1024 wide, 27 of 2048. `z_axis.pk3` holds other Axis
bodies (`.mdm`) and nothing else that is new: not installed. The user saw two faults, both mended:
- The loading screen: the pack has another map of Europe at another scale, with a soldier on it, so the pins would be in the wrong places. The
  original stays (the rest of its 2D pictures are nearly all the originals, unchanged).
- Too dark (a tenth of the pictures below 36% of the original's brightness): `r_hdTextures 2`, the default, gives each picture
  the mean brightness of the original, at most three times brighter. 1 is the pack as it is, 0 off.

Measured with the real pack (1600x900, Vulkan, our server): 500 frames a second (the limit), 9.3 s until in the game instead of 5.3, about
1 GB more graphics memory. Looked at: five places on oasis, an Axis soldier, the MP 40, the loading screen. Not seen: other
maps, Allied soldiers, OpenGL with this pack.

`make_hd.py` stays as another way. New weapon models by InspirationTuts are only mentioned on ModDB. No remade oasis found.

**The 4x pack** (the user's own, 2026-12-30; replaces Splatterladder's in the installer): `mods/ET_4x_AI_UpScale/z_et_4x_AI_UpScale.pk3`, 1,380,522,914 bytes, MD5
f9878ea7897e3dad88693bbea7235926. 981 pictures, each exactly four times its original (477 of 1024, 143 of 2048, 4 of 4096); no scripts or programs in it.
Made from the game's files: may go out for nothing, see above. Loads with ours: 6.7 s for the level instead of about 5, 3.4 GB in use on the whole graphics card.
`tools/check_4x.py` compares colour, transparency and edges with the originals: middle difference 2.5 of 255. Doubtful: `logs_sd/ring.tga` far too dark
(-67), `snow_noisy`, `mxrock4b_snow`; edges that may no longer meet in 32, first `fence_m01`, `chateau_c08`, `chateau_c11`. Nothing repaired: the user judges by eye.

## Installer (`installer/`, `tools/pack_windows.py`)

A zip of 21 MB, `work/dist/ET-Reborn-VERSION-windows.zip`, without any game file; holds the licence and our patch. `install.cmd`
finds the player's Enemy Territory (Steam, GOG, usual folders, or asks), copies `pak0-2` and checks their MD5, makes
a shortcut. Puts in `hd_4x.pk3` (size and MD5 checked) if it lies next to it, one folder up or in Downloads; `-NoHd` leaves it out. No administrator.
Tested by script in its quiet mode with the Steam copy: with the pack, a second time, without it, with a broken one; not by hand, not on another PC. The
program is not signed: Windows may warn.

## Mac (`patches/mac.patch`, `installer-mac/`, `tools/make_mac_*.sh`, 2026-12-30)

ET: Legacy's Vulkan renderer, through MoltenVK 1.4.2 to Metal; OpenGL stays as a way out. One app holds everything, the game files and the
pack too; settings are in `~/Library/Application Support/Enemy Territory Reborn`. The installer takes the player's own game or loads the
original from its makers (257 MB, licence accepted by the player). What we changed for the Mac, all in `mac.patch`:

- Mouse: macOS's acceleration was in every movement. `in_mouse 1` takes the movement before it, so a sensitivity means the same as on Windows.
- Films were stretched over a wide screen; now 4:3 in the middle. In `reborn.patch` since 2026-12-30, so for Windows too (built, not looked at there).
- Brightness: three seconds after each start `r_gamma` was cut to a whole number, 1.3 became 1. Mended.
- ET: Legacy takes the download mark off everything around its app, which can be all of Downloads. Switched off.
- Frames a second on the screen: `cl_showFPS 1`. `cg_drawFPS` does not exist in this version. For Windows too (`reborn.patch`); nothing changes for the Mac.

**Frames and the screen.** A frame limit that is no whole multiple of the screen's rate makes uneven steps: with 125 on 100 Hz every fourth picture
shows twice the time of the others. Above 75 Hz ET: Legacy also changed pictures in the middle of a refresh. Now the game asks macOS for the rate,
moves the limit to it (`r_fitRefresh`; 125 becomes 120 on 60 Hz, 150 on 75, 200 on 100, 120 on 120, 144 on 144, 240 on 240), begins its
frames in step with the refreshes and hands them over on the refresh. A Mac that is too slow gets fewer frames, but even ones, and
tries again after 5 to 60 s. Screens that change their rate by themselves (MacBook Pro, adaptive sync) get each picture at once.

Mac mini M4, 3440x1440, 100 Hz, oasis, 4x pack:

| | Refreshes with the old picture again | Largest step off the ideal 10 ms | From ready to the screen |
|---|---|---|---|
| Before, limit 125 | 163 of 699 | 13.7 ms | 4.7 ms |
| Now, 125 becomes 200 | 0 of 397 | 1.9 ms | 13.9 ms |
| Now, `r_vkTearing 1`, 250 becomes 300 | 0 of 299 | 0.7 ms | 3.5 ms, but it can tear |

At 200 the graphics part is 77% busy. With a second program taking it for 7 s the game fell to 72 a second with stutter; afterwards the numbers were the old
ones. Other screens only in a simulation of the real code: 50 to 240 Hz settle evenly, whatever the moment of the start.

**Does Windows need this? No** (measured 2026-12-30, RTX 5070, 3440x1440, Vulkan, oasis with 24 bots, 4x pack, hidden window; each limit 6 s of real
frames, laid over ideal screens by calculation). The limit is held exactly from 125 to 500, 99% of the frames within 0.5 ms. Steps off by more than a quarter:

| Limit | 60 Hz | 100 Hz | 144 Hz | 180 Hz |
|---|---|---|---|---|
| 125 (the default) | 9% | 26% | 14%, 13% shown twice | 100%, 31% shown twice |
| 250 | 0% | 0% | 26% | 97% |
| 333 | 0% | 0% | 31% | 15% |
| 360 | 0% | 0% | 0% | 2% |
| 500 | 0% | 0% | 0% | 21% |

Full screen without border, 3440x1440, the user playing (and calling it smooth): 250 FPS, longest frame 4.7 ms, graphics card 13 to 19% busy.
**Quality.** A new player gets "High" without doing anything: the first start runs `preset_high.cfg` (seen with a fresh profile, Vulkan and OpenGL). Our tests did not: they
are started with `com_recommendedSet 1`, which skips it, so `r_picmip 1` halved every picture. Every look at a pack on Windows before 2026-12-30 04:20 was at half size.
With High, 4x antialiasing and the 4x pack: 5.0 GB in use on the whole graphics card instead of 3.6, 22 to 33% busy, 8.7 s for the level.

So a limit that fits the screen does it, no code: twice the screen's rate, or 360 to 500. Not measured: a visible window, full screen, adaptive sync.

**Movement.** `pmove_fixed 1` moves a player in steps of 8 ms. On 100 Hz 102 of 399 steps from refresh to refresh were off by more than a quarter; with 0
it is 1 of 396. So the server has 0 now, ET: Legacy's own value. Jumps are equal without it (`g_fixedphysics 1`): 31.9 units high at 43 frames a
second, 32.8 to 33.0 from 76 to 300.

**Traps.** `wait` counts twice per frame, and a hidden window or one without the keyboard runs at half the limit: frame rates measured there are wrong.
`hdiutil attach -mountpoint` fails on an external disk, so the original is mounted in the system's own temporary folder. The compiler writes
the folder's path, with the user's name, into the programs: `-ffile-prefix-map`; the packer refuses a package that has it. The intro film is
a file of its own (`etmain/video/etintro.roq`) that many copies lack. Apple stops a downloaded app it has not checked (Open Anyway), but not
the one the installer puts together. "VM_Create on cgame failed" on a Mac: the server was built before `cgame_mac` and `ui_mac` lay in
`server/parts/`; build it again.

Checked by script: installing with an own game, with the pack, with a broken one, with a wrong folder, over an older app, with the licence declined and
accepted (a stand-in for the original); joining a server on the same Mac, download by web and through the game; sound, films, made-up mouse
movements, every entry of the top bar. On our server, hidden, watching the bots for 12 s: 250
frames a second (the limit), the longest 4.9 ms. **Not tested:** a real mouse, the intro film, MacBook screens (Retina, camera),
other rates than 100 Hz for real, other Macs, the real download of the original, the app without the script.

## Control panel (`server/panel/`, `tools/panel_check.py`, 2026-12-30)

`app.py`: Python's own library, one container, not root, read-only but for the maps and the game's state folder. It talks RCON.
Changes are kept in `panel.json` and written to `panel.cfg`, which `reborn.cfg` reads before the first map (some settings
only count then). `settings.json` lists what can be changed and how each value is checked. Free commands: console only.

- **The server takes 10 packets at once from one address, then one a second** (`sv_protect 1`, right password or not) and drops the
  rest silently. The panel counts along and waits, asks for the state at most every 3 s for all pages together, and sends
  many settings as one `exec panel.cfg`.
- An order that prints nothing gets no answer at all.
- Each map sets `g_gravity` to its own value (800). Ours: `g_userGravity` stands above it (`g_spawn.c`).
- `map X` did not find a file put there after the last map was loaded. Ours: it looks again (`sv_ccmds.c`).
- The mod sets `sv_floodProtect` to 0 and uses `g_floodProtection`.
- Experience (`g_xpSave`) was written only at the end of a round and when a player left, so a map changed in mid-round lost it.
  Ours: also at shutdown (`G_ShutdownGame`), not at a restart of the same map. Kept in `etl.db`, by the player's guid; `db_uri` puts that
  file into the volume `state` (it lay outside, so a rebuilt server forgot everybody).
  Tested with a real game: 60 points, still 60 after a change in mid-round and after the end of a round.
- The mod file holds the time it was built, so Docker's and the Windows build's differ. The package takes the server's.

The check runs on servers of its own, thrown away after it. Not tested: many players, a slow line, the panel from another computer.

**Other computers and the firewall.** Docker Desktop's own rules hold only for networks marked public; on a private one Windows drops what
comes from outside, though the PC reaches itself at its own address. Needed as administrator: UDP 27960 and TCP 27980 in, profile private, local subnet. Done on this PC (2026-12-30: "ET Reborn game", "ET Reborn downloads"). A Mac in the same house has joined
through both (2026-12-30): mod file fetched by web, on a team among the bots.

## Bots (`tools/get_bots.py`, `server/bots.cfg`, `tools/bots_check.py`, 2026-12-30)

Omni-bot, the one ET: Legacy has its interface for. Branch `stable` (Enemy Territory), commit b3f10f3, compiled for Linux in the
Dockerfile's stage `bots` (25 s, with Debian's Boost 1.83). The branch holds no scripts or routes for Enemy Territory; those come from the
package ET: Legacy hands out (0.93, 682 maps). Omni-bot names no licence: neither is in this repository, nor may they go into the Windows package.

- Defaults: 10 players in all, difficulty 3 of 6, even teams, a bot leaves when a person joins a team, asleep while nobody is there.
- The bots keep their settings in `omni-bot.cfg` (volume `bots`); the panel reads that file and changes it with `bot ...` over RCON.
- Ten bots for a minute on each map (by script): 4 to 8 kills, flags captured, bridges, command posts and MG nests built, dynamite
  planted; 1 to 2% of the processor. 24 bots with one of our games joined: 4%, 150 MB.
- Tested through the panel: number up, down and off, over a map change and a restart; a bot goes when a person joins a team and
  one comes when they leave. Not tested: a whole round to its end.

## Findings

- **Downloads through the game break at 32 MB.** The block number is sent as 16 bits with a sign (`sv_client.c`,
  `MSG_WriteShort`), so block 32768 arrives as -32768 and the game (`cl_parse.c`, "Expected block") refuses it. Web
  downloads are not touched. A repair has to handle 64 MB too, where the number becomes 0, which means "first block".
- The mod file (`legacy_*.pk3`) goes to every player and has to hold `cgame` and `ui` for each system.
- The version's name comes from `VERSION` through `CI_ETL_DESCRIBE`; otherwise builds call themselves `_dirty`.
- A first start with an empty folder waits for a player profile and does not join.
- The user's old folder holds the mod silEnT, which has no part for Macs with Apple silicon: the likely reason for the
  friends' version error. Not proven.
- Old settings of the user: `com_maxfps 85` holds the game at 85 frames a second, `rate 5000` makes downloads slow.
- With Docker Desktop on Windows the server sees every player under Docker's own address (172.x). Bans and the flood
  protection go by address, so they hit everybody at once. To be looked at before many people play; Linux not tried.

## GitHub, release, Portainer (2026-12-30)

`build.ps1` (or `install.cmd`) builds and installs in one go: 131 s from a clean copy, and the result joined our server. `.github/workflows/build.yml` does
the same on GitHub's machines, for the Mac and the server too; a tag makes the release. Three things that went wrong on the way: git's `bash.exe` is
not always one folder above `git.exe`; `! command` in a script with `bash -e` never stops it, so the check for game files had no teeth;
Windows asks about the firewall for every new copy of the game, also a hidden one.

`server/portainer.yaml` was run from the images without bots and without anything from this folder: bots loaded at the first start, the panel behind nginx with
HTTPS, the cookie marked Secure.

**The panel's protection, looked through on 2026-12-30.** Found and closed, each with a test (`tools/panel_check.py security`):
a `Content-Length` of -1 made it read without an end, before any sign-in; guesses at the same moment got past the limit of 8;
a body it does not read (chunked, or in a GET) could pass for a second request; a map could carry the Mac's program files, which have no ending;
a packed `.arena` text was unpacked whole; no limit to connections (now 64). The containers cannot gain rights, and the game's has none.
Left as it is: the limit counts for everybody together, so a stranger who can reach the panel can keep the owner from signing in. nginx's list of addresses is against that.
