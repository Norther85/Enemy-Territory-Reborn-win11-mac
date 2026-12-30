"""Tries everything the control panel can do and asks the game itself for the result: panel_check.py [settings] [maps] [bots] [security] [players]

Each part runs on a server of its own, made for the test from the same images and thrown away after it (project et-check-...),
all at the same time, so the real server and its settings stay as they are. "players" opens two of our games for about 40 s
(windows, no sound), to be moved, muted and kicked; without a word on the command line it is left out.
Build first: docker compose build, in server/.
"""
import http.client
import io
import json
import os
import re
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = dict(l.split("=", 1) for l in (ROOT / "server/.env").read_text().splitlines() if "=" in l and not l.startswith("#"))
PARTS = {"settings": 28100, "maps": 28200, "players": 28300, "bots": 28600, "security": 28700}
if not os.environ.get("ET_CHECK"):
    want = [a for a in sys.argv[1:] if a in PARTS] or ["settings", "maps", "bots", "security"]
    runs = [subprocess.Popen([sys.executable, __file__, p], env={**os.environ, "ET_CHECK": p}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for p in want]
    for p, r in zip(want, runs):
        print(f"--- {p}\n{r.communicate()[0].strip()}")
    sys.exit(any(r.returncode for r in runs))
PART = os.environ["ET_CHECK"]
GAME, WEB, PORT = PARTS[PART], PARTS[PART] + 1, PARTS[PART] + 2
COMPOSE = ["docker", "compose", "-p", f"et-check-{PART}"]
STACK = {**os.environ, "BIND": "127.0.0.1", "PANEL_BIND": "127.0.0.1", "GAME_PORT": str(GAME), "WEB_PORT": str(WEB), "PANEL_PORT": str(PORT), "DEDICATED": "1", "DOWNLOAD_URL": ""}
cookie, bad = "", 0


def ask(path, body=None, headers=None, raw=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=40)
    head = {"Cookie": cookie, **({"X-Panel": "1"} if body is not None or raw else {}), **(headers or {})}
    c.request("POST" if body is not None or raw else "GET", path, raw or (json.dumps(body) if body is not None else None), head)
    r = c.getresponse()
    data = r.read()
    try:
        return r.status, json.loads(data), r
    except ValueError:
        return r.status, data, r


def rcon(text):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(0.6)
        s.sendto(b"\xff\xff\xff\xffrcon " + ENV["RCON_PASSWORD"].encode() + b" " + text.encode(), ("127.0.0.1", GAME))
        got = ""
        try:
            while True:
                got += s.recv(65536)[10:].decode("latin-1")
        except (TimeoutError, ConnectionError):
            return re.sub(r"\^.", "", got)


def cvar(k):
    m = re.search(r'is:\s*"(.*?)"', rcon(k))
    return m[1] if m else None


def ok(good, what, more=""):
    global bad
    bad += not good
    if not good or "-v" in sys.argv:
        print("ok  " if good else "BAD ", what, more)
    return good


def do(what, **more):
    return ask("/api/do", {"what": what, **more})


def until(test, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if test():
                return True
        except (KeyError, TypeError, OSError, http.client.HTTPException):
            pass
        time.sleep(0.4)
    return False


state = lambda: ask("/api/state")[1]
up = lambda *a: subprocess.run(COMPOSE + list(a), cwd=ROOT / "server", env=STACK, capture_output=True, text=True)
try:
    r = up("up", "-d", "--no-build")
    ok(r.returncode == 0, "the test's own server", r.stderr[-400:])
    until(lambda: ask("/api/state")[0] == 401)
    until(lambda: cvar("mapname"))
    # who is not signed in gets nothing
    for p in ("/api/state", "/api/settings", "/api/log", "/pic/shot/oasis"):
        ok(ask(p)[0] == 401, f"{p} without signing in")
    ok(ask("/api/do", {"what": "reboot"})[0] == 401, "an order without signing in")
    ok(ask("/api/upload", raw=b"x")[0] == 401, "an upload without signing in")
    ok(ask("/api/login", {"password": "wrong"})[0] == 403, "a wrong password")
    for p in ("/app.py", "/../app.py", "/static/app.js", "/.env"):
        ok(ask(p)[0] in (401, 404), f"{p} is not given out")
    st, _, r = ask("/api/login", {"password": ENV["PANEL_PASSWORD"]})
    ok(st == 200, "signing in")
    cookie = r.getheader("Set-Cookie").split(";")[0]
    ok(all(x in r.getheader("Set-Cookie") for x in ("HttpOnly", "SameSite=Strict")), "the cookie is closed")
    ok(ask("/api/do", {"what": "swap"}, {"Origin": "http://elsewhere.example"})[0] == 403, "an order from another site")
    ok(ask("/api/do", {"what": "swap"}, {"X-Panel": "0"})[0] == 403, "an order without our header")

    st, sets, _ = ask("/api/settings")
    items = {i["k"]: i for g in sets["groups"] for i in g["items"]}
    ok(not set(items) - set(sets["values"]), "the server knows every setting", str(set(items) - set(sets["values"])))
    bot = lambda k, v: ask("/api/bots", {"key": k, "value": v})
    count = lambda: sum(p["bot"] for p in state()["players"])
    ok(sets["bots"] == {"MaxBots": "10", "CurrentDifficulty": "3", "moveskill": "2", "BalanceTeams": "1"}, "the bots' first settings", str(sets["bots"]))
    if PART != "bots":  # the other parts want the server to themselves
        ok(bot("MaxBots", 0)[0] == 200 and until(lambda: count() == 0, 30), "no bots", str(count()))
    if PART == "bots":
        ok(until(lambda: count() == 10, 40), "ten bots come by themselves", str(count()))
        teams = lambda: sorted(p["team"] for p in state()["players"])
        ok(until(lambda: teams() == ["allies"] * 5 + ["axis"] * 5, 15), "five in each team", str(teams()))
        for k, v in (("CurrentDifficulty", "5"), ("moveskill", "4"), ("BalanceTeams", "0"), ("CurrentDifficulty", "-1")):
            a = bot(k, v)
            ok(a[0] == 200 and a[1]["bots"][k] == v, f"{k} {v}", str(a[1]))
        for k, v in (("MaxBots", "99"), ("MaxBots", "4;quit"), ("rconpassword", "1"), ("moveskill", "")):
            ok(bot(k, v)[0] == 409, f"refused: {k} = {v!r}")
        bot("MaxBots", 4)
        ok(until(lambda: count() == 4, 30), "down to four", str(count()))
        do("map", map="radar")
        ok(until(lambda: state()["map"] == "radar" and count() == 4, 30), "four on the next map too", str(count()))
        do("reboot")
        time.sleep(3)
        ok(until(lambda: count() == 4, 40), "and after a restart", str(count()))
        ok(ask("/api/settings")[1]["bots"]["CurrentDifficulty"] == "-1", "their settings too")
        bot("MaxBots", 0)
        ok(until(lambda: count() == 0, 30), "no bots", str(count()))
    if PART == "security":
        def line(text, wait=5):  # word for word, as no proper client would send it
            with socket.create_connection(("127.0.0.1", PORT), wait) as c:
                c.sendall(text.encode())
                got = b""
                try:
                    while x := c.recv(65536):
                        got += x
                except TimeoutError:
                    return got.decode("latin-1") + "[still open]"
                return got.decode("latin-1")
        top = "POST /api/login HTTP/1.1\r\nHost: x\r\nX-Panel: 1\r\n"
        for n in ("-1", "1e3", "+5", "9" * 30):
            a = line(f"{top}Content-Length: {n}\r\n\r\n{{}}")
            ok(a.startswith("HTTP/1.1 400") and "still open" not in a, f"a false length, {n}", a[:80])
        a = line(top + "Transfer-Encoding: chunked\r\n\r\n0\r\n\r\nGET /style.css HTTP/1.1\r\nHost: x\r\n\r\n")
        ok(a.count("HTTP/1.1 ") == 1 and " 400 " in a[:20], "a second request hidden in the first", a[:80])
        a = line("GET / HTTP/1.1\r\nHost: x\r\nContent-Length: 40\r\n\r\nGET /style.css HTTP/1.1\r\nHost: x\r\n\r\n")
        ok(a.count("HTTP/1.1 ") == 1, "the same in a GET", str(a.count("HTTP/1.1 ")))
        a = line(f"{top}Content-Length: 900000\r\n\r\n")
        ok(" 401 " in a[:20], "a long text from someone not signed in", a[:80])
        me, cookie = cookie, ""
        ok(ask("/api/login", raw=b"[" * 4000)[0] == 400, "a text nested without end")
        cookie = me
        for n in ("cgame_mac", "ui_mac", "cgame_mp_x64.dll", "sub/qagame.mp.x86_64.so", "vm/cgame.qvm"):
            f = io.BytesIO()
            with zipfile.ZipFile(f, "w") as z:
                z.writestr("maps/x.bsp", "x")
                z.writestr(n, "x")
            ok(ask("/api/upload", raw=f.getvalue(), headers={"X-File": "bad_test.pk3"})[0] == 409, f"a map with the program {n}")
        for n in ("../x.pk3", "..%2fx.pk3", "pak0.pk3", "legacy_x.pk3", "x.cfg", ""):
            ok(ask("/api/upload", raw=b"x", headers={"X-File": n})[0] == 409, f"a map file called {n!r}")
        for k in ("rconpassword", "set a 1;rconpassword"):
            ok(ask("/api/console", {"command": k})[0] == 409, f"console: {k}")
        ok(ENV["RCON_PASSWORD"] not in json.dumps(ask("/api/console", {"command": "cvarlist"})[1]), "no password in the console")
        ok(ENV["RCON_PASSWORD"] not in json.dumps(ask("/api/log")[1]), "nor in the log")
        # many connections that say nothing: refused beyond the limit, and all well afterwards
        idle = [socket.create_connection(("127.0.0.1", PORT), 5) for _ in range(150)]
        time.sleep(1)
        threads = lambda: int(up("exec", "-T", "panel", "sh", "-c", "ls /proc/1/task | wc -l").stdout)
        n = threads()
        ok(n <= 70, "threads with 150 connections", str(n))
        for c in idle:
            c.close()
        ok(until(lambda: ask("/api/state")[0] == 200, 20), "the panel answers again")
        ok(until(lambda: threads() <= 4, 20), "the threads are gone", str(threads()))
        # guesses, many at the same moment; one was used up above
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(40) as e:
            got = [x[0] for x in e.map(lambda i: ask("/api/login", {"password": f"guess {i}"}), range(40))]
        ok(got.count(403) <= 8 and got.count(429) >= 32, "guesses let in out of 40", str(got.count(403)))
        ok(ask("/api/login", {"password": ENV["PANEL_PASSWORD"]})[0] == 429, "then not even the right one for a minute")
        ok(ask("/api/state")[0] == 200, "who is signed in stays so")
        ask("/api/logout", {})
        ok(ask("/api/state")[0] == 401, "signed out, the old cookie is worth nothing")
        for x in ("game", "web", "panel"):
            ok("NoNewPrivs:\t1" in up("exec", "-T", x, "cat", "/proc/1/status").stdout, f"{x} cannot gain rights")
        ok("CapEff:\t0000000000000000" in up("exec", "-T", "game", "cat", "/proc/1/status").stdout, "the game has no rights at all")
    if PART == "settings":
        # every setting, two     different values each: is it in the game?
        seen, last = {}, []
        for turn in (0, 1):
            new = {}
            for k, i in items.items():
                t = i["t"]
                new[k] = {"bool": str(turn), "limit": ("3", "-1")[turn], "text": ("Panel test", "ET Reborn")[turn], "secret": ("abc123", "")[turn]}.get(t) or \
                    ("" if t == "secret" else i["o"][turn][0] if t == "list" else str((i["min"] + 1, min(i["max"], 200))[turn]) if t == "int" else "")
            st, a, _ = ask("/api/save", {"settings": new})
            ok(st == 200, "saving all settings", str(a))
            live = ask("/api/settings")[1]["values"]
            names = {i["n"]: k for k, i in items.items()}
            wait = [names[n] for n in a["later"]]
            last = [k for k in new if live[k]["live"] != new[k]]
            ok(set(last) == set(wait), "the panel says which settings wait for a map", f"{last} {wait}")
            print(f"     {len(new) - len(last)} settings at once, {len(last)} with the next map: {', '.join(last)}")
            goal = ("battery", "oasis")[turn]
            do("map", map=goal)
            ok(until(lambda: state()["map"] == goal), f"map {goal}")
            time.sleep(1)
            now = ask("/api/settings")[1]["values"]
            ok(not [k for k in new if now[k]["live"] != new[k]], "all of them after a map", str([(k, new[k], now[k]["live"]) for k in new if now[k]["live"] != new[k]]))
        for k, v in (("g_gravity", "1;quit"), ("g_gravity", "99999"), ("g_friendlyFire", "2"), ("sv_hostname", 'a";quit'), ("rconpassword", "x"), ("sv_hostname", "a\nquit")):
            ok(ask("/api/save", {"settings": {k: v}})[0] == 409, f"refused: {k} = {v!r}")

    if PART == "maps":
        pick = ask("/api/maps")[1]
        ok([m["id"] for m in pick["maps"]][:6] == ["oasis", "battery", "goldrush", "radar", "railgun", "fueldump"], "the six maps")
        for m in pick["maps"][:6]:
            for kind in ("shot", "map"):
                st, d, r = ask(f"/pic/{kind}/{m['id']}")
                ok(st == 200 and d[:8] == b"\x89PNG\r\n\x1a\n", f"picture {kind} of {m['id']}")
        do("map", map="radar")
        ok(until(lambda: state()["map"] == "radar"), "play now")
        time.sleep(1)
        do("next", map="fueldump")
        ok(state()["next"] == "fueldump", "play next", str(state()["next"]))
        do("skip")
        ok(until(lambda: state()["map"] == "fueldump"), "next map")
        time.sleep(1)
        ok(ask("/api/rotation", {"maps": ["fueldump", "goldrush"], "mode": "3"})[0] == 200 and state()["next"] == "goldrush", "a rotation", state()["next"])
        do("skip")
        ok(until(lambda: state()["map"] == "goldrush" and state()["mode"] == "Stopwatch"), "a rotation with another mode", str(state()))
        ok(until(lambda: state()["next"] == "fueldump"), "the rotation goes round", state()["next"])
        ok(do("map", map="../x")[0] == 409 and do("map", map="oasis;quit")[0] == 409, "no other name than a map's")

        # files
        def pack(files):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                for n, d in files.items():
                    z.writestr(n, d)
            return b.getvalue()
        bsp = zipfile.ZipFile(ROOT / "server/gamefiles/pak0.pk3").read("maps/railgun.bsp")
        good = pack({"maps/panel_test.bsp": bsp, "scripts/panel_test.arena": '{\n\tmap "panel_test"\n\tlongname "<b>Panel test</b>"\n}'})
        for n, d in (("pak0.pk3", good), ("a.zip", good), ("no.pk3", b"nothing"), ("empty.pk3", pack({"a.txt": "a"})), ("dll.pk3", pack({"maps/a.bsp": "a", "cgame_mp_x64.dll": "a"}))):
            ok(ask("/api/upload", raw=d, headers={"X-File": n})[0] == 409, f"upload refused: {n}")
        sent = ask("/api/upload", raw=good, headers={"X-File": "panel_test.pk3"})
        ok(sent[0] == 200, "upload", str(sent[1]))
        ok(ask("/api/upload", raw=good, headers={"X-File": "../../panel_test.pk3"})[0] == 409, "no path, no overwriting")
        c = http.client.HTTPConnection("127.0.0.1", WEB)
        c.request("HEAD", "/etmain/panel_test.pk3")
        ok(c.getresponse().status == 200, "players can load the new map")
        do("map", map="panel_test")
        ok(until(lambda: state()["map"] == "panel_test"), "the new map runs", state()["map"])
        ok(ask("/api/delete", {"file": "panel_test.pk3"})[0] == 409, "a map in play is not deleted")
        do("map", map="oasis")
        until(lambda: state()["map"] == "oasis")
        time.sleep(1)
        ok(ask("/api/delete", {"file": "panel_test.pk3"})[0] == 200 and not (ROOT / "server/maps/panel_test.pk3").exists(), "delete")

        # console and log
        ok("map" in ask("/api/console", {"command": "status"})[1]["answer"], "console")
        ok(ask("/api/console", {"command": "rconpassword"})[0] == 409, "no passwords in the console")
        whole = json.dumps(ask("/api/console", {"command": "cvarlist"})[1]) + json.dumps(ask("/api/log")[1])
        ok(ENV["RCON_PASSWORD"] not in whole and ENV["PANEL_PASSWORD"] not in whole, "no password shows anywhere")
        for w in ("restart", "swap", "shuffle"):
            ok(do(w)[0] == 200, w)
            time.sleep(1)
            ok(until(lambda: "map" in state()), f"alive after {w}")

    if PART == "players":
        sys.argv = ["x", "1", "800", "450", "60"]
        src = (ROOT / "tools/two_players.py").read_text(encoding="utf-8").split("if OUT.exists():")[0].replace('"work/duel"', '"work/panel"').replace("27960", str(GAME))
        g = {"__file__": str(ROOT / "tools/two_players.py")}
        exec(compile(src, "two_players", "exec"), g)
        ps = [g["Player"](n, r, t, x) for n, r, t, x in (("Anna", "vulkan", "r", 20), ("Bert", "vulkan", "b", 860))]
        try:
            who = lambda n: next((p for p in state()["players"] if p["name"] == n), {})
            ok(until(lambda: who("Anna")["team"] == "axis" and who("Bert")["team"] == "allies", 90), "players and their teams", str(state()["players"]))
            # experience over a map change: in the middle of a round, and after its end
            anna = ps[0]
            anna.window = g["move_window"](anna)
            fights = lambda: anna.log().count("FIGHT!")  # the round has begun
            n0 = fights()
            rcon("devmap oasis")
            ok(cvar("g_xpSave") == "1", "experience is kept by default")
            until(lambda: fights() > n0, 30)
            time.sleep(1)
            for n in range(1, 4):
                anna.order(f"give skill {n}")
                time.sleep(1)
            until(lambda: (who("Anna").get("score") or 0) >= 60, 6)
            xp = who("Anna")["score"]
            ok(xp >= 60, "Anna earned some", str(xp))
            n0 = fights()
            do("map", map="battery")
            ok(until(lambda: state()["map"] == "battery" and who("Anna")["score"] == xp, 15), "experience after a map change in mid-round", f"{xp}, then {who('Anna')}")
            rcon("set g_intermissionTime 5")
            rcon("set nextmap vstr p1")
            until(lambda: fights() > n0, 30)
            time.sleep(4)
            rcon("set timelimit 0.05")
            ok(until(lambda: state()["map"] == "oasis" and who("Anna")["score"] >= xp, 40), "experience after the end of a round", f"{xp}, then {state()['map']} {who('Anna')}")
            print(f"     experience: {xp}, then {who('Anna')['score']} two maps later")
            time.sleep(2)
            for t in ("spec", "allies", "axis"):
                do(t, id=who("Anna")["id"])
                ok(until(lambda: who("Anna")["team"] == t, 5), f"move to {t}", str(who("Anna")))
            for w in ("mute", "unmute"):
                a = do(w, id=who("Bert")["id"])
                ok(a[0] == 200, w, str(a[1]))
            ok(do("say", text='hello "all"; quit')[0] == 200, "a message")
            heard = lambda: any("hello all quit" in f.read_text("latin-1") for f in ps[0].home.rglob("etconsole.log"))
            ok(until(heard, 6), "Anna reads the message")
            bot("MaxBots", 6)
            ok(until(lambda: count() == 4, 40), "two people and four bots make six", str(count()))
            do("kick", id=who("Bert")["id"])
            ok(until(lambda: not who("Bert"), 10), "kick")
            ok(until(lambda: count() == 5, 40), "a bot comes for who left", str(count()))
            until(lambda: False, 12)
            names = subprocess.run(COMPOSE + ["exec", "-T", "panel", "python", "-c", "import sqlite3;print([r[0][:9] for r in sqlite3.connect('file:/state/etl.db?mode=ro', uri=True).execute('select guid from xpsave_users')])"], cwd=ROOT / "server", env=STACK, capture_output=True, text=True)
            ok(names.stdout.count("'") == 4, "experience of the two people is on the disk that stays, none of bots", names.stdout + names.stderr[-200:])
            bot("MaxBots", 0)
            ok(until(lambda: count() == 0, 40), "no bots", str(count()))
        finally:
            for p in ps:
                p.p.terminate()

        # does it all last?
        ask("/api/save", {"settings": {"g_gravity": "640", "sv_maxclients": "20"}})
        ask("/api/rotation", {"maps": ["radar", "oasis"], "mode": "2"})
        do("reboot")
        time.sleep(3)
        ok(until(lambda: state()["slots"] == 20, 30) and cvar("g_gravity") == "640", "restart, and the settings are still there", f"{cvar('g_gravity')}")
        ok(until(lambda: state()["map"] == "radar", 10), "the rotation too", state().get("map"))
    ask("/api/logout", {})
    ok(ask("/api/state")[0] == 401, "signing out")
finally:
    if PART == "maps":
        (ROOT / "server/maps/panel_test.pk3").unlink(missing_ok=True)
    up("down", "-v", "-t", "2")
print("all good" if not bad else f"{bad} BAD")
sys.exit(bool(bad))
