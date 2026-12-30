"""Fetches the bots (Omni-bot 0.93) into bots/: the source, which the server's Docker build compiles, and the matching scripts and
map routes from the package that ET: Legacy hands out. Omni-bot names no licence, so neither is part of this repository."""
import hashlib
import io
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

BOTS = Path(__file__).resolve().parent.parent / "bots"
COMMIT = "b3f10f334de6"  # branch "stable"
URL = "https://mirror.etlegacy.com/omnibot/omnibot-linux-latest.tar.gz"  # 30 MB
SHA = "0cb75e8ca35ae413158f8057461527ee88eda3f831d7d10148fd40fbe729eb33"


def git(*a, cwd=BOTS):
    subprocess.run(["git", *a], cwd=cwd, check=True)


BOTS.mkdir(exist_ok=True)
src = BOTS / "source"
if not src.exists():
    git("clone", "-q", "--filter=blob:none", "--no-checkout", "-b", "stable", "https://github.com/jswigart/omni-bot", "source")
    git("config", "core.longpaths", "true", cwd=src)
    git("sparse-checkout", "set", "--no-cone", "/.gitmodules", "/0.83/Omnibot/", cwd=src)
    git("checkout", "-q", COMMIT, cwd=src)
    git("submodule", "update", "-q", "--init", "0.83/Omnibot/dependencies/gmscriptex", cwd=src)
if not (BOTS / "data/et/nav").exists():
    raw = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "generic-client"}), timeout=120).read()
    if hashlib.sha256(raw).hexdigest() != SHA:
        sys.exit("The package has changed since this was written. Look at it, and at COMMIT and SHA in this script, before using it.")
    shutil.rmtree(BOTS / "data", ignore_errors=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        for m in t.getmembers():
            m.name = m.name.removeprefix("omni-bot/")
            if m.isfile() and m.name.startswith(("et/", "global_scripts/")) and "incomplete_navs" not in m.name:  # scripts and routes, no programs
                t.extract(m, BOTS / "data", filter="data")
print("bots/ is ready:", len(list((BOTS / "data/et/nav").glob("*.way"))), "maps with routes")
