"""Do the bots play? bots_check.py [SECONDS]: ten bots on each of the six maps, on six servers of its own at the same time (project
et-bots-MAP, thrown away after it), for 60 s. Counts kills, scores and what they reach on the map. Build first: docker compose build."""
import os
import re
import secrets
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server"
MAPS = ["oasis", "battery", "goldrush", "radar", "railgun", "fueldump"]
SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
PW = secrets.token_urlsafe(12)
plain = lambda t: re.sub(r"\^.|\x1b\[[0-9;]*m", "", t)


def one(i, name):
    port = 28500 + 10 * i
    env = {**os.environ, "BIND": "127.0.0.1", "GAME_PORT": str(port), "RCON_PASSWORD": PW, "DEDICATED": "1", "DOWNLOAD_URL": "", "JOIN_PASSWORD": ""}
    dc = lambda *a: subprocess.run(["docker", "compose", "-p", f"et-bots-{name}", *a], cwd=SERVER, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")

    def rcon(text):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.7)
            s.sendto(b"\xff\xff\xff\xffrcon " + f"{PW} {text}".encode(), ("127.0.0.1", port))
            got = ""
            try:
                while True:
                    got += s.recv(65536)[10:].decode("latin-1")
            except OSError:
                return plain(got)
    try:
        r = dc("up", "-d", "--no-build", "--no-deps", "game")
        if r.returncode:
            return name, "no server: " + r.stderr[-200:]
        # Without a person the bots sleep; this file is only this server's.
        dc("exec", "-T", "game", "sed", "-i", "s/SleepBots = 1/SleepBots = 0/", "/et/legacy/omni-bot/et/user/omni-bot.cfg")
        time.sleep(3)
        rcon(f"map {name}")
        time.sleep(SECONDS)
        cpu = re.search(r"utilization:\s*(\d+)", st := rcon("status"))
        rows = re.findall(r"^\s*\d+\s+(-?\d+)\s+\d+ (.*?)\s+-?\d+\s+bot\s", st, re.M)
        log = plain(dc("logs", "--no-log-prefix", "game").stdout)
        log = log[log.rfind(f"map: {name}"):]
        kills = re.findall(r"^.*\bKill: .*$", log, re.M)
        aims = sorted(set(re.findall(r"(?:Objective|legacy announce|popup:|legacy popup:)[^\n]*", log)))
        bad = sorted(set(re.findall(r"^.*(?:script error|runtime error|exception|No waypoint|crash).*$", log, re.M | re.I)))
        return name, {"bots": len(rows), "scores": sorted((int(a) for a, _ in rows), reverse=True), "kills": len(kills), "cpu": cpu and int(cpu[1]), "reached": aims, "bad": bad[:5]}
    finally:
        dc("down", "-v", "-t", "1")


with ThreadPoolExecutor(6) as p:
    out = list(p.map(lambda x: one(*x), enumerate(MAPS)))
good = 0
for name, d in out:
    if isinstance(d, str):
        print("BAD ", name, d)
        continue
    ok = d["bots"] == 10 and max(d["scores"]) > 0 and not d["bad"]
    good += ok
    print("ok  " if ok else "BAD ", name, {k: v for k, v in d.items() if k != "reached"})
    for a in d["reached"][:12]:
        print("       ", a[:130])
sys.exit(good != len(MAPS))
