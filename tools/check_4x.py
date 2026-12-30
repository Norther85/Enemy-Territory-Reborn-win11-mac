"""Compares a pack of enlarged pictures with the originals of the same name: check_4x.py PACK FOLDER_WITH_PAKS OUT.json
Colour and brightness, transparency, seen the right way up, and whether tiles still meet at their edges. Run with "py -3 -I"."""
import collections
import io
import json
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

PACK, PAKS, OUT = sys.argv[1:4]


def originals():
    o = {}
    for n in ("pak0", "pak1", "pak2"):
        for i in zipfile.ZipFile(f"{PAKS}/{n}.pk3").infolist():
            k = i.filename.lower()
            if k.endswith((".tga", ".jpg")):
                o[k.rsplit(".", 1)[0]] = (n, i.filename)
    return o


def seam(a):
    """Step over the edge of the tile against the usual step between neighbours, both ways."""
    f = lambda e, i: float(np.abs(e).mean() / (np.abs(i).mean() + 1))
    return max(f(a[0] - a[-1], np.diff(a, axis=0)), f(a[:, 0] - a[:, -1], np.diff(a, axis=1)))


def look(job):
    big_name, pak, name = job
    try:
        b = Image.open(io.BytesIO(zipfile.ZipFile(PACK).read(big_name)))
        s = Image.open(io.BytesIO(zipfile.ZipFile(f"{PAKS}/{pak}.pk3").read(name)))
        ba, sa = b.mode in ("RGBA", "LA"), s.mode in ("RGBA", "LA")
        B, S = b.convert("RGBA"), s.convert("RGBA")
        d = np.asarray(B.resize(S.size, Image.BOX), np.float32)
        o = np.asarray(S, np.float32)
        vis = o[..., 3:] > 8 if sa and o[..., 3].max() > 8 else np.ones_like(o[..., 3:], bool)
        w = vis.sum()
        r = {"name": big_name, "size": b.size, "alpha": [sa, ba]}
        r["colour"] = float((np.abs(d[..., :3] - o[..., :3]) * vis).sum() / w / 3)
        r["shift"] = [float(((d[..., c] - o[..., c]) * vis[..., 0]).sum() / w) for c in range(3)]
        r["flipped"] = float((np.abs(d[::-1, :, :3] - o[..., :3])).mean())
        r["adiff"] = float(np.abs(d[..., 3] - o[..., 3]).mean())
        r["solid"] = bool(o[..., 3].min() > 250)
        if big_name.lower().startswith("textures/"):
            r["seam"] = [seam(o[..., :3]), seam(np.asarray(b.convert("RGB"), np.float32))]
        return r
    except Exception as e:  # noqa: BLE001
        return {"name": big_name, "error": repr(e)}


if __name__ == "__main__":
    og = originals()
    jobs = [(i.filename, *og[i.filename.lower().rsplit(".", 1)[0]]) for i in zipfile.ZipFile(PACK).infolist()
            if not i.is_dir() and i.filename.lower().rsplit(".", 1)[0] in og]
    with ProcessPoolExecutor(10) as ex:
        res = list(ex.map(look, jobs, chunksize=8))
    json.dump(res, open(OUT, "w"))
    bad = [r for r in res if "error" in r]
    good = [r for r in res if "error" not in r]
    q = lambda f: [round(x, 1) for x in np.percentile([f(r) for r in good], [50, 90, 99, 100])]
    print(len(res), "compared;", len(bad), "unreadable", bad[:3])
    print("colour difference (0-255), middle/90%/99%/worst:", q(lambda r: r["colour"]))
    print("transparency difference:", q(lambda r: r["adiff"]))
    print("alpha there (original, new):", collections.Counter(map(lambda r: tuple(r["alpha"]), good)))
    show = lambda t, l: print(f"{t}: {len(l)}", *[f"\n     {x}" for x in l[:14]])
    show("colour off by more than 8", [(r["name"], round(r["colour"]), [round(x) for x in r["shift"]]) for r in sorted(good, key=lambda r: -r["colour"]) if r["colour"] > 8])
    show("upside down", [r["name"] for r in good if r["flipped"] < r["colour"] * .6 and r["colour"] > 4])
    show("transparency lost or changed", [(r["name"], round(r["adiff"]), r["alpha"]) for r in sorted(good, key=lambda r: -r["adiff"]) if r["adiff"] > 4])
    t = [r for r in good if "seam" in r and r["seam"][0] < 1.6 and r["seam"][1] > max(2.2, 2 * r["seam"][0])]
    show("tiles that no longer meet", [(r["name"], [round(x, 1) for x in r["seam"]]) for r in sorted(t, key=lambda r: -r["seam"][1])])
