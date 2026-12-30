# Enemy Territory Reborn

Wolfenstein: Enemy Territory (Splash Damage, 2003), multiplayer, for Windows, Macs with Apple silicon, and a server in Docker
with bots and a control panel. Everything is compiled from the source of [ET: Legacy](https://github.com/etlegacy/etlegacy)
(GPL-3.0), which continues the source that id Software released, with our changes in `patches/`.

**No game files are included.** You need your own Enemy Territory; it is free on Steam.

![Axis soldiers in the bunker, 250 frames a second](docs/pictures/axis.jpg)
![Allied side, 250 frames a second](docs/pictures/allies.jpg)

*Our server with 24 bots, 2560x1080, quality High, with the 4x textures. The counter at the top is the game's own (Show FPS).*

- [What you need](#what-you-need) and [which file goes where](#which-file-goes-where)
- [Windows](#windows), [Mac](#mac), [Play](#play)
- [Server](#server): [Portainer](#portainer), [the panel with HTTPS](#the-panel-with-https), [on your own PC](#on-your-own-pc)
- [Textures](#textures), [Build it yourself](#build-it-yourself), [Frames a second](#frames-a-second), [State](#state)

## What you need

| | |
|---|---|
| Windows | Windows 10 or 11, 64-bit |
| Mac | Apple silicon (M1 or newer), macOS 12 or newer |
| Server | Linux with Docker, 64-bit PC processor (no ARM) |
| All | `pak0.pk3`, `pak1.pk3` and `pak2.pk3`, the original version 2.60b |

The three files are in the folder `etmain` of your Enemy Territory, on Steam usually
`C:\Program Files (x86)\Steam\steamapps\common\Wolfenstein Enemy Territory\etmain`.
The installers find them by themselves; only for the server you copy them by hand.

## Which file goes where

| File | Windows | Mac | Server |
|---|---|---|---|
| `pak0.pk3`, `pak1.pk3`, `pak2.pk3` | copied by the installer | copied by the installer | `FOLDER/gamefiles/` |
| `hd_4x.pk3`, the textures (optional) | next to `install.cmd`, or in Downloads | next to `install.command`, or in Downloads | not needed |
| More maps (`.pk3`) | come from the server | come from the server | `FOLDER/maps/`, or upload them in the panel |
| Passwords and settings | | | Portainer: environment variables. At home: `server/.env` |
| Bots | | | fetched by the server at its first start |

`FOLDER` is the folder you name in `ET_FOLDER`. On your own PC it is `server/`.

## Windows

1. Download `ET-Reborn-…-windows.zip` from [Releases](../../releases/latest) and unpack all of it.
2. For the textures put `hd_4x.pk3` next to `install.cmd`.
3. Double-click `install.cmd`. If Windows warns: More info, Run anyway (the program is not signed).

It copies the three files from your Enemy Territory, which stays as it is, and puts **Enemy Territory Reborn** on the desktop.
The game is in `Games\Enemy Territory Reborn` in your user folder. To remove it, delete that folder and the shortcut.

## Mac

1. Download `ET-Reborn-…-mac.zip` from [Releases](../../releases/latest) and unpack it.
2. For the textures put `hd_4x.pk3` next to `install.command`.
3. Open the Terminal, type `bash` and a space, drag `install.command` into the window, press Enter, and answer its questions.

If you have no Enemy Territory, it can load the free original from its makers, after you accept its licence.
You get one app, **Enemy Territory Reborn**. If macOS asks whether it may find devices in your network, allow it.

## Play

Start the game, open the console with the key left of the 1, and type `/connect ADDRESS:27960`. With a password on the server:
first `/password WORD`. **L** opens the choice of team and weapon.

OPTIONS, SYSTEM, GRAPHICS has the resolution, Max FPS and Show FPS. On Windows 250 or more is smooth on a 60 or 100 Hz screen,
360 on 144 and 180 Hz; a Mac fits its frames to the screen by itself.

## Server

It has three parts: the game (UDP 27960), map downloads for players (TCP 27980), and the control panel (TCP 27990, only on the server
itself). Open the first two in your firewall and router. Never open the panel's port to the Internet: use nginx, below.

### Portainer

1. On the server, as your usual user:

   ```sh
   mkdir -p ~/et-reborn/gamefiles ~/et-reborn/maps
   ```

   Copy `pak0.pk3`, `pak1.pk3` and `pak2.pk3` into `~/et-reborn/gamefiles`. The panel writes uploaded maps as the user with number
   1000 (see `id -u`); if yours is another: `sudo chown 1000 ~/et-reborn/maps`.
2. Stop an older Enemy Territory server on the same port.
3. In Portainer: **Stacks**, **Add stack**, name `et-reborn`, and paste [`server/portainer.yaml`](server/portainer.yaml).
4. Under **Environment variables** add:

   | Name | Value |
   |---|---|
   | `ET_FOLDER` | the folder of step 1 in full, for example `/home/debian/et-reborn` |
   | `RCON_PASSWORD` | a long password; the panel uses it to steer the game |
   | `PANEL_PASSWORD` | the panel's password, 8 characters or more |
   | `DOWNLOAD_URL` | `http://ADDRESS:27980`, with the address or name players use |
   | `SERVER_NAME` | the name in the server list |
   | `JOIN_PASSWORD` | leave it out, and anybody can join |
   | `DEDICATED` | `1`: only who knows the address. `2`: also in the public server list |
   | `BOTS` | `1`, or `0` for none |

5. **Deploy the stack.** The first start loads the bots (30 MB). The log of `game` shows `The bots are ready.`

A new version: **Update the stack** with **Re-pull image**. Settings, experience and bots stay, in the volumes `state` and `bots`.
Without Portainer the same file works with `docker compose -f portainer.yaml up -d` and the variables in a file `.env` next to it.

### The panel with HTTPS

[`server/nginx-panel.conf.example`](server/nginx-panel.conf.example) is a complete site for nginx on the same server: change the
name, the certificate and the addresses that may open it. The game and the downloads do not go through nginx.

**Simple** in the panel has the maps to click on, ready-made rules, bots, players and a message to everybody. **Advanced** has every setting,
the map rotation, map files, the log and a console. What is changed there is kept, and goes before the variables above.

![The control panel](docs/pictures/panel.jpg)

**How it is protected.** One password, 8 wrong tries a minute and no more, and a sign-in that ends after 12 hours. Orders from other sites' pages are refused.
Settings are checked before they reach the game, and map files with programs in them are not taken. Its container is read-only and has no
rights on the server. `tools/panel_check.py security` tries to get past all of this. It has no HTTPS of its own, so keep it behind nginx,
open only to your own addresses, and choose long passwords for `PANEL_PASSWORD` and `RCON_PASSWORD`: the second one works from outside through the game's own port.

### On your own PC

With Docker Desktop, and bots compiled from source too:

1. `bash tools/get_source.sh`, then `py -3 tools/get_bots.py`.
2. The three files into `server/gamefiles/`; copy `server/.env.example` to `server/.env` and fill it in.
3. The players' parts of the mod file into `server/parts/`: `cgame_mp_x64.dll`, `ui_mp_x64.dll`, `cgame_mac`, `ui_mac`. They are inside
   `legacy_….pk3` in the release (a zip under another name), or come from your own build. Players of a system whose part is missing cannot join.
4. In `server/`: `docker compose up -d --build`. The panel is at http://127.0.0.1:27990.

On Windows the firewall has to let UDP 27960 and TCP 27980 in, or only your own PC reaches the server.

## Textures

A pack is any file `etmain/hd_*.pk3`. Packs made for the original game work too, once their name starts with `hd_`. Our
installers know one, `hd_4x.pk3`, the game's own pictures enlarged four times (1.3 GB). It is not in this repository, as it is made from the
game's files. You can make a pack from your own:

```sh
py -3 -m pip install pillow
py -3 -I tools/make_hd.py "FOLDER WITH pak0.pk3" hd_mine.pk3 --upscaler realesrgan-ncnn-vulkan.exe
```

Copy it into `etmain` of the installed game (on a Mac `~/Library/Application Support/Enemy Territory Reborn/etmain`). It needs about
2 GB more memory on the graphics card. OPTIONS, SYSTEM, ADVANCED GRAPHICS turns it off. The server does not care who has one.

## Build it yourself

**Windows:** download this repository, unpack it, double-click `install.cmd` in its main folder. It offers to install what is missing (Git, CMake,
Microsoft's C++ tools), gets the source, builds the game and installs it. `build.ps1 -BuildOnly` leaves it in `work\win\package`.

**Mac:** `bash installer-mac/install.command` builds and installs the same way (`--help` lists the choices).

**Everything for a release** is built by GitHub, `.github/workflows/build.yml`, from the commit in `tools/get_source.sh`. A tag such as `r5`, the end of
`VERSION`, makes the release and the images `ghcr.io/norther85/et-reborn-game`, `-web` and `-panel`. After a change in `etlegacy/`:
`git -C etlegacy diff > patches/reborn.patch`; on a Mac `./tools/make_mac_patch.sh`.

## Frames a second

Measured on the map oasis at 3440x1440, quality High, with the 4x textures:

| | Frames a second | How even |
|---|---|---|
| Windows, GeForce RTX 5070, Vulkan | 250, steady at the limit that was set | the longest frame 4.3 ms, where 4.0 is ideal; graphics card 22 to 33% busy |
| Mac mini M4, Metal, 100 Hz screen | 200, two for each picture on the screen | no picture shown twice in 397; graphics part 77% busy |

The game allows 500 at most. The RTX 5070 reached that too, at 3440x1440 with the original textures. A fresh install starts with a limit of 125, so raise Max FPS in
OPTIONS, SYSTEM, GRAPHICS. Slower graphics cards have not been measured. How it was done: [`docs/plan.md`](docs/plan.md).

## State

2026-12-30:

| Part | State |
|---|---|
| Windows game | played by hand against bots at 3440x1440: a steady 250 frames a second (Vulkan, RTX 5070) |
| Mac game | drawn by Metal. 200 frames a second on a Mac mini M4 at 3440x1440 with the textures; joined a server in the same house |
| Server | runs in Docker Desktop with 24 players, nearly all bots, at a few percent of a processor core |
| Bots | [Omni-bot](https://github.com/jswigart/omni-bot) 0.93; play all six maps, and know the way on about 680 more |
| Control panel | tested by script, its protection too, and behind nginx. Nobody from outside has examined it |
| Screens | menus and game in 4:3, 16:10, 16:9 and 21:9, not stretched |
| Not tested | many real players, a game over the Internet, Intel Macs (not supported) |

Findings and measurements: [`docs/plan.md`](docs/plan.md).

## Credits and licence

id Software and Splash Damage made the game, the [ET: Legacy](https://www.etlegacy.com) team keeps its source alive, Omni-bot's authors made
the bots. This project is under the [GNU GPL 3](LICENSE), as ET: Legacy is. It has no connection with any of them.
