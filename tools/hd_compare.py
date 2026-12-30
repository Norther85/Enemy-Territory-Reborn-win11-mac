"""The same place with and without an HD pack: hd_compare.py PACK.pk3 [vulkan|opengl1] [WIDTH HEIGHT]

Both join this PC's server (map oasis): first one after the other, for load time, frames a second and graphics memory, then
together, looking from the same places. About a minute, windows without sound, the mouse stays free.
"look" as the last word: only the second part. Pictures: work/hd/compare.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOOK = sys.argv[-1] == "look" and bool(sys.argv.pop())
HDMODE = 2
SPOTS = ["7220 4224 -400 45", "3660 7360 -400 0", "832 2472 -450 0", "8060 3548 -400 180", "4160 7328 -410 225"]  # x y z angle
pack = Path(sys.argv[1]).resolve()
renderer = sys.argv[2] if len(sys.argv) > 2 else "vulkan"
W, H = (int(a) for a in (sys.argv[3:5] or (1600, 900)))
PICTURES = ROOT / "work/hd/compare"
PICTURES.mkdir(parents=True, exist_ok=True)
sys.argv = [sys.argv[0], "10", str(W), str(H), "500"]
src = (ROOT / "tools/two_players.py").read_text(encoding="utf-8").split("if OUT.exists():")[0]
exec(compile(src.replace('"work/duel"', '"work/hd/homes"'), "two_players", "exec"))


def memory():
    return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True).stdout.split()[0])


def start(name, hd, x):
    real = subprocess.Popen

    def popen(args, **kw):
        home = Path(args[args.index("fs_homepath") + 1])
        (home / "legacy/autoexec_default.cfg").unlink()  # stays a spectator, who may use setviewpos
        if hd:
            (home / "etmain").mkdir(exist_ok=True)
            os.link(pack, home / "etmain" / pack.name)
        more = ["+set", "r_hdTextures", str(HDMODE if hd else 0), "+set", "r_picmip", "0", "+set", "r_textureMode", "GL_LINEAR_MIPMAP_LINEAR",
                "+set", "r_ext_texture_filter_anisotropic", "16", "+set", "developer", "0"]
        return real(args[:-2] + more + args[-2:], **kw)

    subprocess.Popen = popen
    try:
        p = Player(name, renderer, "s", x)
    finally:
        subprocess.Popen = real
    return p


def picture(p, name):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(ROOT / "tools/window_picture.ps1"), str(PICTURES), str(p.p.pid)])
    (PICTURES / f"{p.p.pid}.png").replace(PICTURES / f"{name}.png")


def ready(ps):
    t0, took = time.time(), {}
    while time.time() - t0 < 60 and len(took) < len(ps):
        for p in ps:
            if p.p.poll() is not None:
                sys.exit(f"{p.name} ended with {p.p.returncode}")
            if p.name not in took and "CL_InitCGame" in p.log():
                took[p.name] = time.time() - t0
        time.sleep(0.25)
    for p in ps:
        p.window = move_window(p)
    time.sleep(4)
    return took


# numbers one after the other, so that neither game disturbs the other
for hd in () if LOOK else (0, 1):
    before = memory()
    p = start(f"server_hd{hd}", hd, 60)
    try:
        took = ready([p])
        p.order("com_speeds 1")
        time.sleep(1)
        a, ta = p.frame(), time.time()
        time.sleep(4)
        b, tb = p.frame(), time.time()
        print(f"hd {hd}: in the game after {took[p.name]:.1f} s, {(b - a) / (tb - ta):.0f} frames a second, "
              f"{memory() - before} MB more graphics memory")
        for l in dict.fromkeys(x for x in p.log().splitlines() if re.search(r"error|unpure|not pure|invalid|kicked|hd_", x, re.I)):
            print("   ", l[:150])
    finally:
        p.p.terminate()
        p.p.wait()

# pictures of both at once
ps = [start(f"look_hd{hd}", hd, 20 + hd * 200) for hd in (0, 1)]
try:
    ready(ps)
    for p in ps:
        p.order("team s; cg_draw2D 0")
    time.sleep(1.5)
    for n, spot in enumerate(SPOTS):
        for hd, p in enumerate(ps):
            p.order(f"setviewpos {spot}")
            time.sleep(1)
            picture(p, f"spot{n}_hd{hd}")
finally:
    for p in ps:
        if p.p.poll() is None:
            p.p.terminate()
