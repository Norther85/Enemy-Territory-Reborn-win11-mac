"""Two of our Windows games play against each other on the server of this PC: two_players.py [SECONDS] [WIDTH] [HEIGHT] [MAXFPS] [vulkan|opengl].

With a renderer named: one game alone, full screen.

One draws with Vulkan, one with OpenGL. They get orders through a file (ctl.cfg), read when F5 is
sent to their window alone, so the real mouse and keyboard stay free. Prints ping, frames a second, the longest frames, the server's load and every
suspicious line of the logs. Logs and pictures: work/duel. Needs the server running and RCON_PASSWORD in server/.env.
"""
import ctypes
import random
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

ONE = sys.argv.pop() if sys.argv[-1] in ("vulkan", "opengl") else ""
SECS, W, H, CAP = (int(a) for a in (sys.argv[1:] + ["45", "1280", "720", "125"][len(sys.argv) - 1:]))
ROOT = Path(__file__).resolve().parent.parent
GAME, OUT = ROOT / "work/win/game", ROOT / "work/duel"
RCON = re.search(r"^RCON_PASSWORD=(.*)$", (ROOT / "server/.env").read_text(), re.M)[1].strip()
clean = lambda t: re.sub(r"\^.", "", t)


def ask(text, wait=0.4):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(wait)
        s.sendto(b"\xff\xff\xff\xffrcon " + RCON.encode() + b" " + text.encode(), ("127.0.0.1", 27960))
        got = ""
        try:
            while True:
                got += s.recv(65536)[10:].decode("latin-1")
        except (TimeoutError, ConnectionError):
            return clean(got)


class Player:
    def __init__(self, name, renderer, team, x):
        self.name, self.renderer, self.x, self.window = name, renderer, x, 0
        self.home = OUT / name
        shutil.rmtree(self.home, ignore_errors=True)
        prof = self.home / "legacy/profiles/tester"
        prof.mkdir(parents=True)
        (prof / "etconfig.cfg").write_text('bind F5 "execq ctl.cfg"\n')
        (self.home / "legacy/profiles/defaultprofile.dat").write_text('"tester"')
        self.ctl = self.home / "legacy/ctl.cfg"
        self.ctl.write_text("")
        (self.home / "legacy/autoexec_default.cfg").write_text(f"team {team} 0 3\n")
        sets = dict(fs_basepath=GAME, fs_homepath=self.home, r_fullscreen=int(bool(ONE)), r_mode=-1, r_customwidth=W, r_customheight=H,
                    s_initsound=0, in_mouse=0, logfile=2, cl_profile="tester", cl_defaultProfile="tester",
                    com_recommendedSet=1, com_introPlayed=1, ui_cinematicintro=0, cl_allowDownload=1, com_maxfps=CAP,
                    com_maxfpsUnfocused=CAP, r_swapInterval=0, cl_renderer=renderer, name=name, cg_autoReload=1)
        args = [str(GAME / "etl.exe")]
        for k, v in sets.items():
            args += ["+set", k, str(v)]
        self.p = subprocess.Popen(args + ["+connect", "127.0.0.1:27960"], cwd=GAME)

    def order(self, text):
        try:
            self.ctl.write_text(text + "\n")
        except OSError:
            return  # the game is reading it; the next order comes soon
        for m, l in ((0x100, 0x3F0001), (0x101, 0xC03F0001)):  # F5 down and up, to this window only
            ctypes.windll.user32.PostMessageW(ctypes.c_void_p(self.window), m, 0x74, ctypes.c_ssize_t(l))

    def log(self):
        f = next(iter(self.home.rglob("etconsole.log")), None)
        return clean(f.read_text("latin-1")) if f else ""

    def frame(self):
        n = re.findall(r"frame:(\d+)", self.log())
        return int(n[-1]) if n else 0


def move_window(pl):
    u = ctypes.windll.user32
    found = []
    pid = ctypes.c_ulong()
    cb = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(h, _):
        u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid))
        if pid.value == pl.p.pid and u.IsWindowVisible(ctypes.c_void_p(h)):
            found.append(h)
        return True

    u.EnumWindows(cb(each), None)
    for h in found[: 0 if ONE else 1]:
        u.SetWindowPos(ctypes.c_void_p(h), None, pl.x, 60, 0, 0, 0x15)  # size, order and focus stay
    return found[0] if found else 0


def load():
    r = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}} {{.MemUsage}}", "et-reborn-game-1"],
                       capture_output=True, text=True).stdout.strip()
    g = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader"],
                       capture_output=True, text=True).stdout.strip()
    return r, g


if OUT.exists():
    shutil.rmtree(OUT)
start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
ps = [Player(n, *a) for n, a in (("vulkan", ("vulkan", "r", 20)), ("opengl", ("opengl1", "b", 60 + W))) if ONE in ("", n)]

try:
    t0 = time.time()
    while time.time() - t0 < 30 and not all("CL_InitCGame" in p.log() for p in ps):
        time.sleep(0.5)
    print(f"in the game after {time.time() - t0:.0f} s")
    for p in ps:
        p.window = move_window(p)  # full screen: stays where it is
    time.sleep(3)
    pings, loads = {}, []
    f0 = None
    t0 = time.time()
    k = 0
    while time.time() - t0 < SECS:
        for p in ps:
            if p.p.poll() is not None:
                print("BAD ", p.name, "ended with", p.p.returncode)
            mv = random.choice(["+forward; -back; -left; -right", "+forward; +left; -right", "+forward; +right; -left",
                                "+back; -forward; +left", "+forward; +sprint; -left; -right"])
            p.order(f"{mv}; {random.choice(['+attack', '-attack', '+moveup', '-moveup'])}; "
                    + ("com_speeds 1" if k > 1 else "com_speeds 0"))
        for m in re.finditer(r"^\s*\d+\s+-?\d+\s+(\d+)\s+(\w+)", ask("status"), re.M):
            pings.setdefault(m[2], []).append(int(m[1]))
        if k % 3 == 1:
            loads.append(load())
        time.sleep(1.5)
        k += 1
        if k == 3:
            f0 = [(p.frame(), time.time()) for p in ps]
    f1 = [(p.frame(), time.time()) for p in ps]
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "tools/window_picture.ps1"),
                    str(OUT)] + [str(p.p.pid) for p in ps])
finally:
    for p in ps:
        if p.p.poll() is None:
            p.p.terminate()
for p, a, b in zip(ps, f0, f1):
    ms = [int(x) for x in re.findall(r"all:\s*(\d+)", p.log())]
    ms.sort()
    fps = (b[0] - a[0]) / (b[1] - a[1])
    pg = pings.get(p.name, [0])
    print(f"{p.name}: {fps:.0f} frames a second (limit {CAP}), work per frame: middle {statistics.median(ms or [0])} ms, "
          f"99% under {ms[int(len(ms) * .99)] if ms else 0} ms, longest {ms[-1] if ms else 0} ms, {len(ms)} frames; "
          f"ping middle {statistics.median(pg)}, highest {max(pg)}, {len(pg)} readings")
print("server load:", *(f"{a} | graphics card {b}" for a, b in loads), sep="\n  ")
bad = re.compile(r"error|warning|hitch|fail|invalid|overflow|timed out|lost|unpure|connection|crash|dropped|VK_", re.I)
srv = subprocess.run(["docker", "logs", "--since", start, "et-reborn-game-1"], capture_output=True, text=True, encoding="utf-8",
                     errors="replace")
srvlog = re.sub(r"\x1b\[[0-9;]*m", "", srv.stdout + srv.stderr)
for who, text in [("server", srvlog)] + [(p.name, p.log()) for p in ps]:
    seen = {}
    for line in text.splitlines():
        if bad.search(line) and "mni-" not in line:
            key = re.sub(r"\s*\]?\s*\d+\s", " ", line, count=1).strip()[:150]
            seen[key] = seen.get(key, 0) + 1
    print(who, "lines to look at:")
    for key, n in list(seen.items())[:25]:
        print(f"   {n}x {key}")
print("kills:", [x.strip()[:90] for x in srvlog.splitlines() if "Kill:" in x or " was " in x][:8])
