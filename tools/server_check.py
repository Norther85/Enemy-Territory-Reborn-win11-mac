"""Checks a running server: server_check.py [ADDRESS] [GAME PORT] [WEB PORT].

Asks the game server for its status, downloads every map and the mod file from the web part and measures the speed, and
sees that the web part gives out nothing else.
"""
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
GAME = int(sys.argv[2]) if len(sys.argv) > 2 else 27960
WEB = int(sys.argv[3]) if len(sys.argv) > 3 else 27980
bad = 0


def say(ok, text):
    global bad
    bad += not ok
    print("ok  " if ok else "BAD ", text)


def status():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(3)
        s.sendto(b"\xff\xff\xff\xffgetstatus\n", (HOST, GAME))
        t = s.recv(65536).decode("latin-1").split("\n")
    f = t[1].split("\\")[1:]
    return dict(zip(f[::2], f[1::2])), [p for p in t[2:] if p]


def get(path):
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(f"http://{HOST}:{WEB}/{path}", timeout=20) as r:
            n = 0
            while b := r.read(1 << 20):
                n += len(b)
            return r.status, n, time.perf_counter() - t0
    except urllib.error.HTTPError as e:
        return e.code, 0, 0


try:
    info, players = status()
    say(True, f"{info.get('sv_hostname')}: {info.get('version')}, map {info.get('mapname')}, {len(players)} players")
    say(info.get("sv_dlRate") == "2000", f"sv_dlRate {info.get('sv_dlRate')}")
    mod = f"legacy/legacy_{info.get('mod_version', '')}.pk3"
except OSError as e:
    say(False, f"the game server does not answer: {e}")
    mod = ""

here = Path(__file__).resolve().parent.parent
files = [f"etmain/{p.name}" for p in (here / "server" / "maps").glob("*.pk3")]
files.append(f"legacy/legacy_{(here / 'VERSION').read_text().strip()}.pk3")
for f in files:
    code, n, t = get(f)
    say(code == 200 and n, f"{f}: {code}, {n / 1e6:.1f} MB" + (f", {n / 1e6 / t:.0f} MB a second" if n else ""))
for f in ("", "etmain/", "etmain/pak0.pk3", "etmain/server.cfg", "legacy/../etmain/README.md", "etmain/README.md", ".env"):
    code, n, t = get(f)
    say(code in (400, 403, 404), f"/{f} refused ({code})")
sys.exit(bad > 0)
