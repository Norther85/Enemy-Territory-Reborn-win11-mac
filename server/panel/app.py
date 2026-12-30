"""The server's control panel: a small web server that talks to the game over RCON. Python's own library only.

What is changed here is kept in the game's own folder (panel.json, and panel.cfg, which reborn.cfg reads at each start).
Only the settings in settings.json can be changed, each checked for its kind; free commands go through the console alone.
"""
import hmac
import io
import json
import os
import re
import secrets
import socket
import struct
import threading
import time
import zipfile
import zlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

GAME = (os.environ.get("GAME_HOST", "game"), 27960)
RCON = os.environ.get("RCON_PASSWORD", "")
LOGIN = os.environ.get("PANEL_PASSWORD", "")
STATE = Path(os.environ.get("STATE", "/state"))
MAPS = Path(os.environ.get("MAPS", "/maps"))
BOTS = Path(os.environ.get("BOTS", "/bots/omni-bot.cfg"))
PAKS = Path(os.environ.get("PAKS", "/paks"))
HERE = Path(__file__).resolve().parent
MAX_UPLOAD = 1 << 30
GROUPS = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
ITEMS = {i["k"]: i for g in GROUPS for i in g["items"]}
MODES = {"2": "Objective", "3": "Stopwatch", "5": "Last man standing"}
STOCK = ["oasis", "battery", "goldrush", "radar", "railgun", "fueldump"]
NAME = re.compile(r"[A-Za-z0-9_\-+.]{1,60}")
orders = threading.Lock()
lock, files = threading.Lock(), threading.RLock()
KEEP = 3.0  # seconds a look at the game is good for, however many pages are open


class Bad(Exception):
    pass


# --- the game ---------------------------------------------------------------------------------------------------------
budget = {"n": 0.0, "t": 0.0}


def turn():
    """The game takes 10 packets at once from one address and then one a second (its guard against password guessing), and
    drops the rest without a word. So the panel counts along and waits."""
    with lock:
        now = time.monotonic()
        budget["n"] = max(0.0, budget["n"] - (now - budget["t"]) / 1.02)
        budget["t"] = now
        budget["n"] += 1
        late = budget["n"] - 9
    if late > 0:
        time.sleep(late * 1.02)


def packet(text, wait=0.25, first=1.5):
    turn()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(first)
        try:
            s.connect(GAME)
            s.send(b"\xff\xff\xff\xff" + text.encode("latin-1", "replace"))
            got = [s.recv(65536)]
        except OSError as e:
            raise Bad("The server does not answer.") from e
        s.settimeout(wait)
        try:
            while True:
                got.append(s.recv(65536))
        except OSError:
            return [g[4:].decode("latin-1") for g in got]


def rcon(command, wait=0.25, silent=False):
    """silent: a command that may have nothing to say, which the server then does not answer at all."""
    if any(ord(c) < 32 for c in command):
        raise Bad("One line only.")
    with orders:
        try:
            out = "".join(p.partition("\n")[2] for p in packet(f"rcon {RCON} {command}", wait, 0.35 if silent else 1.5))
        except Bad:
            if not silent:
                raise
            return ""
    if out.startswith("Bad rconpassword"):
        raise Bad("The game server refuses the panel's RCON password.")
    return out


def plain(t):
    return re.sub(r"\^.", "", t)


def quoted(v):
    """A value that cannot leave its quotes, nor start a second command."""
    return '"' + re.sub(r'[";\x00-\x1f\\]', "", str(v)) + '"'


def cvars():
    out = {}
    for line in rcon("cvarlist", 0.12).splitlines():
        m = re.search(r'(\w+)\s+"(.*)" (?:\^.)*[-!](?:\^.)* "(.*)"\s*(?:\^.)*$', line)
        if m:
            out[m[1].lower()] = (m[2], m[3])
    return out


def status():
    info = packet("getstatus", 0.05)[0].split("\n")[1]
    f = info.split("\\")[1:]
    info = dict(zip([k.lower() for k in f[::2]], f[1::2]))
    teams = info.get("p", "")
    players = []
    st = rcon("status", 0.06) if teams.strip("-") else ""
    for m in re.finditer(r"^\s*(\d+)\s+(-?\d+)\s+(\w+)\s(.*?)\s+(-?\d+)\s+(\S+)\s+\d+\s+\d+\s+\d+\s*$", st, re.M):
        n = int(m[1])
        t = teams[n] if n < len(teams) else "0"
        players.append({"id": n, "score": int(m[2]), "ping": int(m[3]) if m[3].isdigit() else None, "name": plain(m[4]).strip(),
                        "team": {"1": "axis", "2": "allies", "3": "spec"}.get(t, "joining"), "bot": m[6] == "bot"})
    return info, players


# --- what the panel keeps ---------------------------------------------------------------------------------------------
def load():
    try:
        d = json.loads((STATE / "panel.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"settings": d.get("settings", {}), "rotation": d.get("rotation") or STOCK, "mode": d.get("mode", "2")}


def rotation_lines(d):
    r = d["rotation"]
    return [f'set p{i + 1} "set g_gametype {d["mode"]} ; map {m} ; set nextmap vstr p{(i + 1) % len(r) + 1}"' for i, m in enumerate(r)]


def store(d):
    text = ["// Written by the control panel. Changes made here by hand are lost."]
    text += [f"set {k} {quoted(v)}" for k, v in d["settings"].items() if k in ITEMS]
    if "g_gravity" in d["settings"]:  # each map sets g_gravity to its own; 800 is what maps have, so it leaves them alone
        text.append(f"set g_userGravity {'0' if d['settings']['g_gravity'] == '800' else quoted(d['settings']['g_gravity'])}")
    text += rotation_lines(d) + ['set panel_maps "vstr p1"']
    for name, body in (("panel.json", json.dumps(d, indent=1)), ("panel.cfg", "\n".join(text) + "\n")):
        tmp = STATE / (name + ".tmp")
        tmp.write_text(body, encoding="latin-1" if name.endswith("cfg") else "utf-8", errors="replace")
        tmp.replace(STATE / name)


def apply():
    """The game reads panel.cfg: at once, one frame later."""
    rcon("exec panel.cfg", 0.03, True)
    time.sleep(0.15)


def check(k, v):
    i = ITEMS.get(k)
    if not i:
        raise Bad(f"{k} cannot be changed here.")
    v, t = str(v).strip(), i["t"]
    if t == "bool" and v not in ("0", "1"):
        raise Bad(f"{i['n']}: on or off.")
    if t == "list" and v not in [o[0] for o in i["o"]]:
        raise Bad(f"{i['n']}: not one of the choices.")
    if t in ("int", "limit"):
        lo, hi = (i["min"], i["max"]) if t == "int" else (-1, 32)
        if not re.fullmatch(r"-?\d{1,6}", v) or not lo <= int(v) <= hi:
            raise Bad(f"{i['n']}: a whole number from {lo} to {hi}.")
    if t in ("text", "secret"):
        if len(v) > i["max"] or re.search(r'[";\\\x00-\x1f]', v):
            raise Bad(f"{i['n']}: at most {i['max']} characters, without quotes, semicolons or backslashes.")
    return v


# --- maps and their pictures ------------------------------------------------------------------------------------------
def png(tga):
    """A Targa picture (24 or 32 bits, packed or not) as PNG without its alpha: browsers do not know Targa."""
    idlen, _, kind = tga[0], tga[1], tga[2]
    w, h, bits, desc = struct.unpack_from("<HHBB", tga, 12)
    n = bits // 8
    if kind not in (2, 10) or n not in (3, 4) or w * h > 1 << 24:
        raise ValueError
    data, size = tga[18 + idlen:], w * h * n
    if kind == 10:
        out, p = bytearray(), 0
        while len(out) < size:
            c = data[p]
            k = ((c & 127) + 1) * n
            if c & 128:
                out += data[p + 1:p + 1 + n] * (k // n)
                p += 1 + n
            else:
                out += data[p + 1:p + 1 + k]
                p += 1 + k
        data = bytes(out)
    data = data[:size]
    rgb = bytearray(w * h * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = data[2::n], data[1::n], data[0::n]
    rows = [b"\0" + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h)]
    if not desc & 32:
        rows.reverse()
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(b"".join(rows), 6)) + part(b"IEND", b""))


maps_cache = {"key": None, "maps": {}, "pics": {}}


def maps():
    with files:
        packs = [PAKS / "pak0.pk3"] + sorted(MAPS.glob("*.pk3"))
        key = [(p.name, p.stat().st_mtime, p.stat().st_size) for p in packs if p.exists()]
        if key == maps_cache["key"]:
            return maps_cache["maps"]
        found = {}
        for p in packs:
            try:
                with zipfile.ZipFile(p) as z:
                    names = {n.lower(): n for n in z.namelist()}
                    for low in names:
                        m = re.fullmatch(r"maps/([a-z0-9_\-+.]+)\.bsp", low)
                        if not m:
                            continue
                        e = {"id": m[1], "name": m[1], "about": "", "file": None if p.name == "pak0.pk3" else p.name, "size": p.stat().st_size, "pack": p}
                        arena = names.get(f"scripts/{m[1]}.arena")
                        if arena:
                            with z.open(arena) as f:  # only its start: packed, a small file can be a huge one
                                t = plain(f.read(20000).decode("latin-1"))
                            for field, word in (("name", "longname"), ("about", "briefing")):
                                x = re.search(rf'^\s*{word}\s+"(.*?)"', t, re.M | re.I)
                                if x:
                                    e[field] = x[1].replace("*", " ").strip()[:400]
                        for kind, stem in (("shot", f"levelshots/{m[1]}"), ("map", f"levelshots/{m[1]}_cc")):
                            e[kind] = next((names[stem + x] for x in (".jpg", ".tga", ".png") if stem + x in names), None)
                        found[m[1]] = e
            except (OSError, zipfile.BadZipFile, KeyError):
                continue
        order = {n: i for i, n in enumerate(STOCK)}
        maps_cache.update(key=key, pics={}, maps=dict(sorted(found.items(), key=lambda x: (order.get(x[0], 99), x[1]["name"].lower()))))
        return maps_cache["maps"]


def picture(kind, name):
    e = maps().get(name)
    if not e or not e.get(kind):
        return None
    with files:
        if (kind, name) not in maps_cache["pics"]:
            with zipfile.ZipFile(e["pack"]) as z:
                if z.getinfo(e[kind]).file_size > 32 << 20:
                    return None
                raw = z.read(e[kind])
            low = e[kind].lower()
            try:
                maps_cache["pics"][kind, name] = (png(raw), "image/png") if low.endswith("tga") else (raw, "image/png" if low.endswith("png") else "image/jpeg")
            except (ValueError, IndexError, struct.error):
                return None
        return maps_cache["pics"][kind, name]


def one_map(name):
    if not isinstance(name, str) or not NAME.fullmatch(name) or name.lower() not in maps():
        raise Bad("That map is not on the server.")
    return name.lower()


def map_file(name):
    name = os.path.basename(unquote(name))
    if not NAME.fullmatch(name) or not name.lower().endswith(".pk3") or re.fullmatch(r"(?i)(pak\d|mp_bin|legacy_.*)\.pk3", name):
        raise Bad("Not a usable name for a map file: letters, digits, - and _, ending in .pk3.")
    return name


def look_into(path):
    """What an uploaded file must be: a pack with a map in it and no program, since it goes on to every player."""
    try:
        with zipfile.ZipFile(path) as z:
            names = [n.lower() for n in z.namelist()]
    except (zipfile.BadZipFile, OSError) as e:
        raise Bad("That is not a .pk3 file.") from e
    # by name too: the Mac's parts of the game have no ending (cgame_mac)
    if any(n.endswith((".dll", ".so", ".dylib", ".exe", ".qvm")) or re.match(r"(cgame|ui|qagame|tvgame)[._]", n.rpartition("/")[2]) for n in names):
        raise Bad("There is a program in that file. Only maps are taken.")
    found = [n[5:-4] for n in names if re.fullmatch(r"maps/[^/]+\.bsp", n)]
    if not found:
        raise Bad("There is no map in that file.")
    return found


# --- what the page asks for ---------------------------------------------------------------------------------------------
seen = {"map": None, "since": None}


looked = {"t": 0.0, "state": None, "next": "", "next_t": 0.0, "map": None}
look = threading.Lock()


def api_state(_):
    with look:
        if time.monotonic() - looked["t"] > KEEP:
            looked["state"] = game_state()
            looked["t"] = time.monotonic()
        return looked["state"]


def forget():
    looked.update(t=0.0, next_t=0.0)


def game_state():
    info, players = status()
    m = info.get("mapname", "")
    if m != seen["map"]:
        seen.update(map=m, since=time.time() if seen["map"] else None)
    d = load()
    nxt = ""
    if m != looked["map"] or time.monotonic() - looked["next_t"] > 20:
        looked.update(next=plain(rcon("nextmap", 0.05)), next_t=time.monotonic(), map=m)
    raw = looked["next"]
    x = re.search(r'is:\s*"(.*?)"', raw)
    if x:
        y = re.search(r"\b[dp](\d+)\b", x[1])  # d: the game's own rotation file, in the order of STOCK
        z = re.search(r"\bmap (\S+)", x[1])
        if y and int(y[1]) <= len(d["rotation"]):
            nxt = d["rotation"][int(y[1]) - 1]
        elif "panel_next" in x[1]:
            nxt = d.get("next") or panel_next["map"]
        elif z:
            nxt = z[1]
    return {"map": m, "name": plain(info.get("sv_hostname", "")), "players": players, "slots": int(info.get("sv_maxclients", 0) or 0),
            "mode": MODES.get(info.get("g_gametype"), "Other"), "timelimit": info.get("timelimit", ""), "version": info.get("version", "")[:60],
            "since": seen["since"], "next": nxt, "locked": info.get("g_needpass") == "1"}


panel_next = {"map": ""}


def api_maps(_):
    d = load()
    return {"maps": [{k: v for k, v in e.items() if k != "pack"} | {"shot": bool(e["shot"]), "map": bool(e["map"])} for e in maps().values()],
            "rotation": d["rotation"], "mode": d["mode"], "modes": MODES}


BOT = {"MaxBots": ("maxbots", 0, 63), "CurrentDifficulty": ("difficulty", -1, 6), "moveskill": ("moveskill", 0, 4), "BalanceTeams": ("balanceteams", 0, 1)}


def bots():
    """The bots keep their settings themselves, in a file of their own that is only read here."""
    try:
        t = BOTS.read_text(encoding="latin-1")
    except OSError:
        return None
    found = {k.lower(): v.strip() for k, v in re.findall(r"^\s*(\w+)\s*=\s*([^\r\n#]*)", t, re.M)}
    return {k: {"true": "1", "false": "0"}.get(v := found.get(k.lower(), ""), v) for k in BOT}


def api_bots(b):
    k, v = b.get("key"), str(b.get("value"))
    if k not in BOT or not re.fullmatch(r"-?\d{1,2}", v) or not BOT[k][1] <= int(v) <= BOT[k][2]:
        raise Bad("Not a setting of the bots.")
    rcon(f"bot {BOT[k][0]} {v}", silent=True)
    for _ in range(20):
        if (bots() or {}).get(k) == v:
            return {"bots": bots()}
        time.sleep(0.1)
    raise Bad("The bots did not take that.")


def api_settings(_):
    live, saved = cvars(), load()["settings"]
    out = {}
    for k in ITEMS:
        v = live.get(k.lower())
        if v:
            out[k] = {"live": v[0], "value": saved.get(k, v[0]), "saved": k in saved}
    return {"groups": GROUPS, "values": out, "bots": bots()}


def api_save(b):
    new = {k: check(k, v) for k, v in dict(b.get("settings", {})).items()}
    if not new:
        raise Bad("Nothing to save.")
    with files:
        d = load()
        d["settings"].update(new)
        store(d)
    apply()
    live = cvars()
    later = [k for k, v in new.items() if live.get(k.lower(), ("",))[0] != v]
    return {"saved": len(new), "later": [ITEMS[k]["n"] for k in later]}


def api_reset(b):
    """Back to what the server's own files say: forgotten here, and in force after a restart of the server."""
    keys = [k for k in b.get("keys", []) if k in ITEMS]
    with files:
        d = load()
        for k in keys:
            d["settings"].pop(k, None)
        store(d)
    return {"forgotten": len(keys)}


def api_rotation(b):
    r = [one_map(m) for m in b.get("maps", [])][:64]
    if not r:
        raise Bad("At least one map has to stay in the rotation.")
    mode = str(b.get("mode", "2"))
    if mode not in MODES:
        raise Bad("Unknown game mode.")
    with files:
        d = load()
        d.update(rotation=r, mode=mode)
        store(d)
    apply()
    now = packet("getstatus", 0.05)[0].split("\\mapname\\")[-1].split("\\")[0].split("\n")[0]
    after = (r.index(now) + 1) % len(r) + 1 if now in r else 1
    rcon(f'set nextmap "vstr p{after}"', 0.03, True)
    return {}


def api_do(b):
    what = b.get("what")
    if what == "map":
        m, d = one_map(b.get("map")), load()
        store(d)
        apply()
        rcon(f"vstr p{d['rotation'].index(m) + 1}" if m in d["rotation"] else f"map {m}", silent=True)
        return {}
    if what == "next":  # once, and then on with the rotation
        m, d = one_map(b.get("map")), load()
        store(d)
        apply()
        if m in d["rotation"]:
            rcon(f'set nextmap "vstr p{d["rotation"].index(m) + 1}"', silent=True)
        else:
            panel_next["map"] = m
            rcon(f'set panel_next "map {m} ; set nextmap vstr p1"', silent=True)
            rcon('set nextmap "vstr panel_next"', silent=True)
        return {}
    if what in ("kick", "mute", "unmute", "axis", "allies", "spec"):
        n = b.get("id")
        if not isinstance(n, int) or not 0 <= n < 64:
            raise Bad("Unknown player.")
        return {"answer": plain(rcon({"kick": f'clientkick {n}', "mute": f"mute {n}", "unmute": f"unmute {n}", "axis": f"forceteam {n} r",
                                      "allies": f"forceteam {n} b", "spec": f"forceteam {n} s"}[what], silent=True))}
    if what == "say":
        t = re.sub(r'[";\\\x00-\x1f]', "", str(b.get("text", ""))).strip()[:140]
        if not t:
            raise Bad("Write something first.")
        rcon(f"say {t}", 0.05, True)
        rcon(f'cp "{t}"', 0.05, True)
        return {}
    simple = {"skip": "vstr nextmap", "restart": "map_restart 0", "swap": "swap_teams", "shuffle": "shuffle_teams", "reboot": "quit"}
    if what not in simple:
        raise Bad("Unknown order.")
    rcon(simple[what], silent=True)
    return {}


def api_console(b):
    c = str(b.get("command", "")).strip().lstrip("/")[:400]
    if not c:
        raise Bad("Write a command first.")
    if re.search(r"rconpassword|sv_privatepassword|refereepassword", c, re.I):
        raise Bad("Passwords stay in the server's .env file.")
    return {"answer": hide(plain(rcon(c, silent=True)))[-60000:]}


def hide(t):
    for s in (RCON, LOGIN):
        if s:
            t = t.replace(s, "***")
    return re.sub(r"(?i)(password\W+)[^\s\"]+", r"\1***", t)


def api_log(_):
    try:
        with open(STATE / "etconsole.log", "rb") as f:
            f.seek(0, io.SEEK_END)
            f.seek(max(0, f.tell() - 40000))
            t = f.read().decode("latin-1")
    except OSError:
        return {"lines": []}
    drop = re.compile(r"^\s*\d*\s*(rcon from|\]?status|cvarlist)", re.I)
    lines = [hide(plain(x)).rstrip() for x in t.splitlines()[1:]]
    return {"lines": [x for x in lines if x and not drop.search(x)][-300:]}


def api_delete(b):
    name = map_file(b.get("file", ""))
    with files:
        hit = [m for m, e in maps().items() if e["file"] == name]
        if not hit:
            raise Bad("That file is not there.")
        if status()[0].get("mapname") in hit:
            raise Bad("That map is being played. Change the map first.")
        d = load()
        d["rotation"] = [m for m in d["rotation"] if m not in hit] or STOCK
        store(d)
        (MAPS / name).unlink()
    return {}


GET = {"state": api_state, "maps": api_maps, "settings": api_settings, "log": api_log}
POST = {"save": api_save, "reset": api_reset, "rotation": api_rotation, "bots": api_bots, "do": api_do, "console": api_console, "delete": api_delete}
STATIC = {"/": ("index.html", "text/html; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"), "/icon.svg": ("icon.svg", "image/svg+xml")}
sessions, tries = {}, []
door = threading.Lock()
MAX_LINES = 64  # connections at once


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "panel", ""
    timeout = 60

    def log_message(self, *_):
        pass

    def send(self, code, body=b"", kind="application/json", extra=()):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                     ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store"),
                     ("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"), *extra):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def user(self):
        m = re.search(r"(?:^|;\s*)et_panel=([\w-]{20,})", self.headers.get("Cookie", ""))
        now = time.time()
        for k in [k for k, t in list(sessions.items()) if t < now]:
            sessions.pop(k, None)
        return m[1] if m and m[1] in sessions else None

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Content-Length") or self.headers.get("Transfer-Encoding"):
            self.close_connection = True  # what follows is not read, and must not pass for the next request
        if path in STATIC:
            f, kind = STATIC[path]
            return self.send(200, (HERE / "static" / f).read_bytes(), kind)
        if not self.user():
            return self.send(401, {"error": "Please sign in."})
        m = re.fullmatch(r"/pic/(shot|map)/([a-z0-9_\-+.]+)", path)
        if m:
            p = picture(m[1], m[2])
            return self.send(200, p[0], p[1], [("Cache-Control", "private, max-age=3600")]) if p else self.send(404, {"error": "No picture."})
        return self.answer(GET.get(path.removeprefix("/api/")), None)

    def do_POST(self):
        path = urlsplit(self.path).path
        origin = self.headers.get("Origin")
        size = self.headers.get("Content-Length") or "0"
        if self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,12}", size):  # "-1" would read without an end
            self.close_connection = True
            return self.send(400, {"error": "Not understood."})
        size = int(size)
        # Another site's page can send forms here, but neither this header nor the right Origin.
        if self.headers.get("X-Panel") != "1" or (origin and urlsplit(origin).netloc != self.headers.get("Host")):
            self.close_connection = True
            return self.send(403, {"error": "Refused."})
        if path == "/api/upload":
            return self.upload(size) if self.user() else self.gone()
        if size > (1 << 20 if self.user() else 4096):
            return self.gone()
        try:
            b = json.loads(self.rfile.read(size) or b"{}")
            assert isinstance(b, dict)
        except (ValueError, AssertionError, RecursionError):
            return self.send(400, {"error": "Not understood."})
        if path == "/api/login":
            now = time.time()
            if len(LOGIN) < 8:
                return self.send(403, {"error": "Set PANEL_PASSWORD (8 characters or more) in .env (in Portainer: the stack's environment variables) and start the panel again."})
            with door:  # one at a time, or many guesses at the same moment would all be let in
                tries[:] = [t for t in tries if t > now - 60]
                full = len(tries) >= 8
                right = not full and hmac.compare_digest(str(b.get("password", "")).encode("utf-8", "replace"), LOGIN.encode())
                if not full and not right:
                    tries.append(now)
            if full:
                return self.send(429, {"error": "Too many tries. Wait a minute."})
            if not right:
                print("panel: a wrong password", flush=True)
                return self.send(403, {"error": "Wrong password."})
            t = secrets.token_urlsafe(32)
            sessions[t] = now + 12 * 3600
            return self.send(200, {}, extra=[("Set-Cookie", f"et_panel={t}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200"
                                             + ("; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""))])
        u = self.user()
        if not u:
            return self.send(401, {"error": "Please sign in."})
        if path == "/api/logout":
            sessions.pop(u, None)
            return self.send(200, {})
        return self.answer(POST.get(path.removeprefix("/api/")), b)

    def gone(self):
        self.close_connection = True
        return self.send(401, {"error": "Please sign in."})

    def answer(self, f, b):
        if not f:
            return self.send(404, {"error": "Not found."})
        try:
            d = f(b)
            if b is not None:
                forget()
            return self.send(200, d)
        except Bad as e:
            return self.send(HTTPStatus.CONFLICT, {"error": str(e)})
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            print("panel:", type(e).__name__, e, flush=True)
            return self.send(400, {"error": "That did not work."})

    def upload(self, size):
        self.close_connection = True
        tmp = MAPS / f".upload-{secrets.token_hex(6)}"
        try:
            name = map_file(self.headers.get("X-File", ""))
            if not 0 < size <= MAX_UPLOAD:
                raise Bad("At most 1 GB.")
            if (MAPS / name).exists():
                raise Bad("A file of that name is already there. Delete it first.")
            with open(tmp, "wb") as f:
                left = size
                while left:
                    c = self.rfile.read(min(left, 1 << 20))
                    if not c:
                        raise Bad("The upload broke off.")
                    f.write(c)
                    left -= len(c)
            found = look_into(tmp)
            with files:
                tmp.rename(MAPS / name)
            return self.send(200, {"maps": found})
        except Bad as e:
            return self.send(HTTPStatus.CONFLICT, {"error": str(e)})
        except OSError as e:
            print("panel: upload:", e, flush=True)
            return self.send(500, {"error": "The map folder cannot be written."})
        finally:
            tmp.unlink(missing_ok=True)


class Server(ThreadingHTTPServer):
    lines = threading.BoundedSemaphore(MAX_LINES)

    def process_request(self, request, client_address):
        if not self.lines.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.lines.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.lines.release()


if __name__ == "__main__":
    if len(LOGIN) < 8:
        print("No PANEL_PASSWORD (8 characters or more) in .env: nobody can sign in.", flush=True)
    Server(("0.0.0.0", 8000), Handler).serve_forever()
