"""Makes work/dist/ET-Reborn-VERSION-windows.zip, for friends or a release: the game, the installer, our changes and the licence.
No game files and no textures. pack_windows.py [--game FOLDER] [--pk3 FILE]

The mod file has to be the very one the server gives out, or each player loads it again when joining. So it comes from the
server's image (docker compose build, in server/), or is named with --pk3.
"""
import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "VERSION").read_text().strip()
PK3 = f"legacy_{VERSION}.pk3"
a = argparse.ArgumentParser()
a.add_argument("--game", type=Path, default=ROOT / "work/win/game")
a.add_argument("--pk3", type=Path)
o = a.parse_args()
dist = ROOT / "work/dist"
dist.mkdir(parents=True, exist_ok=True)
if not o.pk3:
    o.pk3 = ROOT / "work" / PK3
    box = subprocess.run(["docker", "create", "et-reborn-game"], capture_output=True, text=True, check=True).stdout.strip()
    try:
        subprocess.run(["docker", "cp", "-q", f"{box}:/et/legacy/{PK3}", str(o.pk3)], check=True)
    finally:
        subprocess.run(["docker", "rm", box], capture_output=True)
have = zipfile.ZipFile(o.pk3).namelist()
missing = [n for n in ("cgame_mp_x64.dll", "ui_mp_x64.dll", "cgame_mac", "ui_mac") if n not in have]
if missing:
    print("Careful: players of these cannot join a server with this mod file:", ", ".join(missing))
if not (o.game / "etl.exe").exists():
    sys.exit("Build the game first: tools\\build-windows.ps1")

files = {f"game/{p.relative_to(o.game).as_posix()}": p for p in o.game.rglob("*") if p.is_file() and p.suffix != ".pk3"}
files[f"game/legacy/{PK3}"] = o.pk3
files |= {p.name: p for p in (ROOT / "installer").iterdir()}
files |= {"LICENSE.txt": ROOT / "LICENSE", "source/reborn.patch": ROOT / "patches/reborn.patch"}
crlf = lambda p: p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
top = f"ET-Reborn-{VERSION}-windows"
out = dist / f"{top}.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n, p in sorted(files.items()):
        z.writestr(zipfile.ZipInfo.from_file(p, f"{top}/{n}"), crlf(p) if p.suffix in (".cmd", ".ps1", ".txt") else p.read_bytes(), zipfile.ZIP_DEFLATED)
    z.writestr(f"{top}/source/README.txt", "Enemy Territory Reborn is ET: Legacy (https://github.com/etlegacy/etlegacy, GPL-3.0), commit 28403bc, with reborn.patch applied.\r\n")
print(out, out.stat().st_size, "bytes")
