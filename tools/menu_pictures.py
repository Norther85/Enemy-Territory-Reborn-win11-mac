"""Pictures of the menus in the four usual shapes of screen, side by side: menu_pictures.py [game|team|MENU ...].

Without names: the main ones. "game": joins the server of this PC and takes the menus and the screen of a running game.
"team": the same as a player of a team: choosing class and weapon, compass, large map, scores, quick menus.
Opens four windows for half a minute. The pictures: work/menus/SHAPE/*.jpg; a sheet for each menu: work/menus/MENU.jpg.
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME, OUT = ROOT / "work/win/game", ROOT / "work/menus"
SHAPES = {"4x3": (960, 720), "16x10": (1152, 720), "16x9": (1280, 720), "21x9": (1720, 720)}
MAIN = ["main", "playonline", "hostgame", "options_system_graphics", "options_controls_weapons",
        "options_customise_hud_crosshair", "profile", "mods", "viewreplay", "quit", "credits_etlegacy", "changelog"]
INGAME = ["ingame_main", "ingame_vote", "ingame_vote_map", "options_system_graphics", "ingame_serverinfo"]
TEAM = [("team_choice", "openlimbomenu", "openlimbomenu"), ("team_hud", "", ""), ("team_bigmap", "+mapexpand", "-mapexpand"),
        ("team_scores", "+scores", "-scores"), ("team_stats", "+stats", "-stats"),
        ("team_quickmessage", "mp_quickmessage", "mp_quickmessage"), ("team_fireteam", "mp_fireteamadmin", "mp_fireteamadmin")]
team = "team" in sys.argv
ingame = "game" in sys.argv or team
names = [a for a in sys.argv[1:] if a not in ("game", "team")] or (INGAME if ingame else MAIN)
steps = "wait 250\n" + "".join(f"show_menu only {n}\nwait 90\nscreenshotJPEG {n}\nwait 10\n" for n in names)
if team:
    names = [t[0] for t in TEAM]
    steps = "wait 100\nteam TEAM 2 3\nwait 250\n" + "".join(
        f"{on}\nwait 120\nscreenshotJPEG {n}\nwait 10\n{off}\nwait 60\n" for n, on, off in TEAM)
elif ingame:
    steps = "wait 200\nopenlimbomenu\nwait 60\nscreenshotJPEG limbo\nwait 10\nopenlimbomenu\nteam s\nwait 150\nscreenshotJPEG hud\nwait 10\n" + steps
steps += "quit\n"

runs = []
for k, (shape, (w, h)) in enumerate(SHAPES.items()):
    home = OUT / f"home{shape}"
    shutil.rmtree(home, ignore_errors=True)
    prof = home / "legacy/profiles/tester"
    prof.mkdir(parents=True)
    (prof / "etconfig.cfg").write_text("")
    (home / "legacy/profiles/defaultprofile.dat").write_text('"tester"')
    (home / "legacy" / ("autoexec_default.cfg" if ingame else "shots.cfg")).write_text(steps.replace("TEAM", "rb"[k % 2]))
    sets = dict(fs_basepath=GAME, fs_homepath=home, r_fullscreen=0, r_mode=-1, r_customwidth=w, r_customheight=h, s_initsound=0,
                in_mouse=0, logfile=2, com_recommendedSet=1, com_introPlayed=1,
                ui_cinematicintro=0, developer=1, com_maxfps=125, com_maxfpsUnfocused=125, r_swapInterval=0, name=f"s{shape}",
                cl_allowDownload=1, net_port=27970 + k)
    args = [str(GAME / "etl.exe")]
    for a, b in sets.items():
        args += ["+set", a, str(b)]
    runs.append(subprocess.Popen(args + (["+connect", "127.0.0.1:27960"] if ingame else ["+exec", "shots.cfg"]), cwd=GAME))
end = time.time() + 60
while time.time() < end and any(r.poll() is None for r in runs):
    time.sleep(0.3)
for r in runs:
    if r.poll() is None:
        print("a game did not end by itself")
        r.terminate()

try:
    from PIL import Image
except ImportError:
    sys.exit("No Pillow (py -3 -m pip install pillow): no sheets, the pictures are there.")
for n in (["limbo", "hud"] if ingame and not team else []) + names:
    row = []
    for shape in SHAPES:
        f = next(iter((OUT / f"home{shape}").rglob(n + ".jpg")), None)
        if f:
            i = Image.open(f).convert("RGB")
            row.append(i.resize((i.width // 2, i.height // 2)))
    if row:
        rows = [row[:3], row[3:]]
        W = max(sum(i.width + 8 for i in r) for r in rows)
        sheet = Image.new("RGB", (W, 2 * 368), "magenta")
        for y, r in enumerate(rows):
            x = 0
            for i in r:
                sheet.paste(i, (x, y * 368))
                x += i.width + 8
        sheet.save(OUT / f"{'game_' if ingame and not team else ''}{n}.jpg", quality=88)
    print(n, len(row), "pictures")
