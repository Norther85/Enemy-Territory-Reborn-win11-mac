"""Makes a pack of HD pictures out of the player's own game files: make_hd.py FOLDER_WITH_PAKS OUT.pk3 [options].

  --upscaler PROGRAM  realesrgan-ncnn-vulkan; without it the pictures are only enlarged softly (for tests)
  --model NAME        realesrgan-x4plus
  --max N             longest side of a picture, 2048; 1024 needs a quarter of the memory
  --only TEXT         only files whose name holds TEXT
  --work FOLDER       keeps the enlarged pictures, so that a second run is quick

The result is made from the game's files: it is for this player's own use and must not be passed on.
In the pack each picture is named after the original's CRC and size (R_LoadHdImage in the game's source).
Run it with "py -3 -I": it reads files that came from elsewhere.
"""
import argparse
import io
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageFilter

Image.MAX_IMAGE_PIXELS = 8192 * 8192
PAD, X = 16, 4
KINDS = ("textures/", "models/", "gfx/", "icons/", "sprites/")
NOT = ("lightmap", "/font", "noise", "white.", "black.", "clear.", "gradient", "crosshair")


def wanted(name):
    n = name.lower()
    if not n.endswith((".tga", ".jpg")) or any(x in n for x in NOT):
        return False
    return n.startswith(KINDS) or (n.startswith("maps/") and n.endswith("_cc.tga"))


def padded(im, wrap):
    """The picture with 16 more pixels around it, so that the edges of tiles still meet: the other side, or the edge again."""
    w, h = im.size
    out = Image.new(im.mode, (w + 2 * PAD, h + 2 * PAD))
    if wrap:
        for x in range(-1, 2):
            for y in range(-1, 2):
                out.paste(im, (PAD + x * w, PAD + y * h))
    else:
        out.paste(im.resize(out.size), (0, 0))
        out.paste(im.crop((0, 0, w, 1)).resize((w, PAD)), (PAD, 0))
        out.paste(im.crop((0, h - 1, w, h)).resize((w, PAD)), (PAD, PAD + h))
        out.paste(im.crop((0, 0, 1, h)).resize((PAD, h)), (0, PAD))
        out.paste(im.crop((w - 1, 0, w, h)).resize((PAD, h)), (PAD + w, PAD))
        out.paste(im, (PAD, PAD))
    return out


def bleed(rgb, alpha):
    """Colour spread into the transparent parts, or the enlarged edges get a dark rim."""
    mask = alpha.point(lambda a: 255 if a > 8 else 0)
    out = rgb
    for r in (1, 2, 4, 8):
        soft = Image.composite(rgb, Image.new("RGB", rgb.size), mask).filter(ImageFilter.GaussianBlur(r))
        weight = mask.filter(ImageFilter.GaussianBlur(r))
        px = [tuple(min(255, c * 255 // k) for c in p) if k else p for p, k in zip(soft.getdata(), weight.getdata())]
        fill = Image.new("RGB", rgb.size)
        fill.putdata(px)
        got = weight.point(lambda k: 255 if k else 0)
        out = Image.composite(out, Image.composite(fill, out, got), mask)
        rgb, mask = out, Image.composite(Image.new("L", mask.size, 255), mask, got)
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("paks", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--upscaler", type=Path)
    a.add_argument("--model", default="realesrgan-x4plus")
    a.add_argument("--max", type=int, default=2048)
    a.add_argument("--only", default="")
    a.add_argument("--work", type=Path)
    o = a.parse_args()
    if not o.out.name.startswith("hd_"):
        sys.exit("The pack's name has to begin with hd_: the game knows it by that.")
    work = o.work or Path(tempfile.mkdtemp(prefix="hd"))
    small, large = work / "small", work / f"large_{o.model if o.upscaler else 'soft'}"
    small.mkdir(parents=True, exist_ok=True)
    large.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    todo = {}
    for pak in sorted(o.paks.glob("*.pk3")):
        if pak.name.startswith(("hd_", "legacy_")):
            continue
        with zipfile.ZipFile(pak) as z:
            for i in z.infolist():
                if not wanted(i.filename) or o.only.lower() not in i.filename.lower():
                    continue
                key = f"{i.CRC:08x}_{i.file_size}"
                if key in todo:
                    continue
                try:
                    im = Image.open(io.BytesIO(z.read(i)))
                    im.load()
                except Exception as e:  # noqa: BLE001  a broken picture is left as it is
                    print("left out:", i.filename, e)
                    continue
                if min(im.size) < 16 or max(im.size) >= o.max or len(im.convert("RGB").getcolors(4) or range(9)) < 3:
                    continue
                todo[key] = (i.filename.lower(), im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB"))
    print(f"{len(todo)} pictures")

    def prepare(item):
        key, (name, im) = item
        f = small / f"{key}.png"
        if not f.exists():
            rgb = im.convert("RGB")
            if im.mode == "RGBA" and im.getchannel("A").getextrema()[0] < 9:
                rgb = bleed(rgb, im.getchannel("A"))
            padded(rgb, name.startswith("textures/") and "/skies" not in name).save(f)

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(prepare, todo.items()))
    print(f"prepared after {time.time() - t0:.0f} s")
    missing = [k for k in todo if not (large / f"{k}.png").exists()]
    if missing and o.upscaler:
        part = Path(tempfile.mkdtemp(prefix="hdin"))
        for k in missing:
            (part / f"{k}.png").write_bytes((small / f"{k}.png").read_bytes())
        r = subprocess.run([str(o.upscaler.resolve()), "-i", str(part), "-o", str(large.resolve()), "-n", o.model, "-s", "4", "-f", "png"],
                           cwd=o.upscaler.resolve().parent, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if r.returncode:
            sys.exit(f"The upscaler failed ({r.returncode}): {r.stderr[-400:]}")
    elif missing:
        def soft(k):
            i = Image.open(small / f"{k}.png")
            i.resize((i.width * X, i.height * X), Image.LANCZOS).save(large / f"{k}.png", compress_level=1)
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(soft, missing))
    print(f"enlarged after {time.time() - t0:.0f} s")

    def finish(item):
        key, (name, im) = item
        big = Image.open(large / f"{key}.png").convert("RGB")
        w, h = im.size
        if big.size != ((w + 2 * PAD) * X, (h + 2 * PAD) * X):
            return key, name, None, 0
        big = big.crop((PAD * X, PAD * X, (PAD + w) * X, (PAD + h) * X))
        # an upscaler may drift in colour or, on some graphics cards, give black: the mean has to stay
        m0, m1 = (i.convert("L").resize((1, 1), Image.BOX).getpixel((0, 0)) for i in (im.convert("RGB"), big))
        if im.mode == "RGB" and abs(m0 - m1) > 12:
            return key, name, None, 0
        k = min(1.0, o.max / max(big.size))
        size = (int(big.width * k), int(big.height * k))
        if k < 1:
            big = big.resize(size, Image.LANCZOS)
        b = io.BytesIO()
        if im.mode == "RGBA":
            wrap = name.startswith("textures/")
            al = padded(im.getchannel("A"), wrap).resize(((w + 2 * PAD) * X, (h + 2 * PAD) * X), Image.BICUBIC)
            al = al.crop((PAD * X, PAD * X, (PAD + w) * X, (PAD + h) * X))
            big.putalpha(al if k == 1 else al.resize(size, Image.LANCZOS))
            big.save(b, "png", compress_level=6)
            return key, name, "png", b.getvalue()
        big.save(b, "jpeg", quality=93, subsampling=0)
        return key, name, "jpg", b.getvalue()

    n = bytes_ = 0
    tmp = o.out.with_suffix(".tmp")
    with ThreadPoolExecutor(8) as ex, zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for key, name, ext, data in ex.map(finish, todo.items()):
            if ext is None:
                print("the original stays:", name)
                continue
            z.writestr(f"hd/{key}.{ext}", data)
            n += 1
            bytes_ += len(data)
    tmp.replace(o.out)
    print(f"{o.out}: {n} pictures, {bytes_ / 1e6:.0f} MB, {time.time() - t0:.0f} s")


main()
