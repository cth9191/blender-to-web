"""Blind side-by-side sheets: your work beside the reference, labelled only A and B.

  # two shots (a folder of numbered frames, or a video file, on either side)
  python tools/blind_sheet.py --ours renders/round1 --theirs refs/reference.mp4 --name round1 \
      --times 2,5,8,11 --strip 4.0:5.5:2 --whole 4

  # two sets of stills (matched by file name, or in sorted order if no names match)
  python tools/blind_sheet.py --ours previews/all/r3 --theirs refs/stills --name look3 --stills

  # no reference at all: leave --theirs out. The same sheets, one column, no A or B and no key.
  python tools/blind_sheet.py --ours renders/round1 --name round1 --times 2,5,8 --whole 4

What it makes, in --out (default review/blind/<name>):
  pair_SS.SSs.jpg one large pair per --times entry (seconds)                 for detail, materials, light
  strip_N.jpg    --strip start:end:step, every step-th frame in that window  for a fast moment (an ignition, a hit)
  sec_SS.jpg     --whole N, every second of the shot at N frames a second    so judges read the WHOLE shot
  still_NN.jpg   --stills mode, one pair per matched image

What makes it blind and fair:
  - one coin flip decides which side is A for the whole set; the answer goes to --key-dir (default review/keys),
    NOT into the output folder, and no output file name says which is which
  - both sides go through the same fit to the same size and the same JPEG pass (--jpeg), so a clean render does not
    sit beside a compressed download and win on sharpness alone
  - --mask blacks out the same rectangles on both sides (watermarks, logos, burned-in text): fractions of the frame,
    "x0,y0,x1,y1", repeatable

Frame folders: any image whose name ends in a number (f0001.png, shot_0240.jpg). Frame n is time (n - 1) / fps;
a missing frame falls back to the nearest one there is. Videos need ffmpeg on PATH. Needs Pillow (pip install pillow).
The judges must be given ONLY the files in --out. Keep the key, the source folders and this command out of their brief.
"""
import argparse
import io
import os
import random
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

IMG = (".png", ".jpg", ".jpeg", ".webp", ".exr", ".tif", ".tiff", ".bmp")
VID = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


def fit(im, w, h):
    """Letterbox to w x h on black: nothing is cropped and nothing is stretched."""
    im = im.convert("RGB")
    s = min(w / im.width, h / im.height)
    r = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    out = Image.new("RGB", (w, h), (0, 0, 0))
    out.paste(r, ((w - r.width) // 2, (h - r.height) // 2))
    return out


class Frames:
    """A folder of numbered frames."""

    def __init__(self, folder, fps):
        self.fps, self.files = fps, {}
        for n in os.listdir(folder):
            m = re.search(r"(\d+)\.[A-Za-z]+$", n)
            if m and n.lower().endswith(IMG):
                self.files[int(m.group(1))] = os.path.join(folder, n)
        if not self.files:
            sys.exit(f"no numbered frames in {folder}")
        self.have = sorted(self.files)
        self.seconds = (self.have[-1] - 1) / fps

    def prepare(self, indexes):
        pass

    def get(self, idx):
        f = min(self.have, key=lambda x: abs(x - (idx + 1)))
        return Image.open(self.files[f])


class Video:
    """A video file, decoded once at the working frame rate; only the frames asked for are kept."""

    def __init__(self, path, fps):
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            sys.exit("ffmpeg and ffprobe are needed to read a video")
        self.path, self.fps, self.cache = path, fps, {}
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                                "-of", "csv=p=0:s=,", path], capture_output=True, text=True).stdout.replace("\n", ",").split(",")
        vals = [v for v in probe if v.strip()]
        self.w, self.h, self.seconds = int(vals[0]), int(vals[1]), float(vals[2])
        self.count = int(self.seconds * fps)

    def prepare(self, indexes):
        want = {max(0, min(self.count - 1, i)) for i in indexes} - set(self.cache)
        if not want:
            return
        size = self.w * self.h * 3
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.path, "-vf", f"fps={self.fps}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             stdout=subprocess.PIPE)
        i, last = 0, max(want)
        while i <= last:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            if i in want:
                self.cache[i] = Image.frombytes("RGB", (self.w, self.h), buf)
            i += 1
        p.kill()

    def get(self, idx):
        idx = max(0, min(self.count - 1, idx))
        if idx not in self.cache:
            self.prepare([idx])
        return self.cache[min(self.cache, key=lambda x: abs(x - idx))]


def source(path, fps):
    if os.path.isdir(path):
        return Frames(path, fps)
    if path.lower().endswith(VID):
        return Video(path, fps)
    sys.exit(f"{path}: give a folder of frames or a video file")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ours", required=True)
    ap.add_argument("--theirs", default="", help="leave out when there is no reference: sheets of ours alone")
    ap.add_argument("--name", required=True, help="a neutral name for this set, e.g. round3")
    ap.add_argument("--out", default="")
    ap.add_argument("--key-dir", default=os.path.join("review", "keys"))
    ap.add_argument("--fps", type=float, default=24)
    ap.add_argument("--times", default="", help="seconds for the large pairs, e.g. 2,5,8")
    ap.add_argument("--strip", action="append", default=[], help="start:end:step in seconds and frames, e.g. 4.0:5.5:2")
    ap.add_argument("--whole", type=int, default=0, help="frames a second for the whole-shot sheets")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--mask", action="append", default=[], help="x0,y0,x1,y1 as fractions of the frame")
    ap.add_argument("--size", default="960x540")
    ap.add_argument("--jpeg", type=int, default=62, help="the shared JPEG pass (lower hides more of a quality gap)")
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()

    W, H = (int(x) for x in a.size.lower().split("x"))
    out = a.out or os.path.join("review", "blind", a.name)
    os.makedirs(out, exist_ok=True)
    os.makedirs(a.key_dir, exist_ok=True)
    if os.path.abspath(a.key_dir).startswith(os.path.abspath(out)):
        sys.exit("the key folder must not be inside the output folder")
    masks = [tuple(float(x) for x in m.split(",")) for m in a.mask]
    solo = not a.theirs
    swap = random.Random(a.seed).random() < 0.5          # True: A = ours

    def treat(im):
        im = fit(im, W, H)
        d = ImageDraw.Draw(im)
        for x0, y0, x1, y1 in masks:
            d.rectangle((int(W * x0), int(H * y0), int(W * x1), int(H * y1)), fill=(0, 0, 0))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=a.jpeg)
        return Image.open(io.BytesIO(b.getvalue())).convert("RGB")

    def sides(o, t):
        o, t = treat(o), treat(t)
        return (o, t) if swap else (t, o)

    def pair(o, t, path, label):
        if solo:
            im = Image.new("RGB", (W, H + 26), (15, 15, 15))
            im.paste(treat(o), (0, 26))
            ImageDraw.Draw(im).text((6, 6), label, fill=(255, 255, 255))
            im.save(path, quality=90)
            return
        x, y = sides(o, t)
        im = Image.new("RGB", (2 * W + 8, H + 26), (15, 15, 15))
        im.paste(x, (0, 26)); im.paste(y, (W + 8, 26))
        d = ImageDraw.Draw(im)
        d.text((6, 6), f"A   {label}", fill=(255, 255, 255)); d.text((W + 14, 6), f"B   {label}", fill=(255, 255, 255))
        im.save(path, quality=90)

    made = 0
    if a.stills:
        def stills(folder):
            return {os.path.splitext(n)[0]: os.path.join(folder, n) for n in sorted(os.listdir(folder)) if n.lower().endswith(IMG)}
        so = stills(a.ours)
        st = stills(a.theirs) if not solo else so
        common = [k for k in so if k in st]
        pairs = [(so[k], st[k]) for k in common] if common else list(zip(so.values(), st.values()))
        if not pairs:
            sys.exit("no images to pair")
        for i, (po, pt) in enumerate(pairs):
            pair(Image.open(po), Image.open(pt), os.path.join(out, f"still_{i + 1:02d}.jpg"), f"view {i + 1}")
            made += 1
    else:
        ours = source(a.ours, a.fps)
        theirs = source(a.theirs, a.fps) if not solo else ours
        seconds = min(ours.seconds, theirs.seconds)
        times = [float(x) for x in a.times.split(",") if x.strip()]
        strips = []
        for s in a.strip:
            t0, t1, step = s.split(":")
            strips.append(list(range(round(float(t0) * a.fps), round(float(t1) * a.fps) + 1, int(step))))
        whole = []
        if a.whole:
            step = a.fps / a.whole
            whole = [[round(sec * a.fps + k * step) for k in range(a.whole)] for sec in range(int(seconds) + (1 if seconds % 1 > 0.5 else 0))]
        need = [round(t * a.fps) for t in times] + [i for s in strips for i in s] + [i for s in whole for i in s]
        if not need:
            sys.exit("nothing asked for: give --times, --strip or --whole (or --stills)")
        ours.prepare(need); theirs.prepare(need)

        def strip_sheet(idxs, path):
            rw, rh = W * 2 // 3, H * 2 // 3
            if solo:
                im = Image.new("RGB", (rw, len(idxs) * (rh + 6)), (15, 15, 15))
                d = ImageDraw.Draw(im)
                for i, idx in enumerate(idxs):
                    im.paste(treat(ours.get(idx)).resize((rw, rh)), (0, i * (rh + 6)))
                    d.text((6, i * (rh + 6) + 4), f"{idx / a.fps:.2f} s", fill=(255, 255, 255))
                im.save(path, quality=88)
                return
            im = Image.new("RGB", (2 * rw + 8, len(idxs) * (rh + 6)), (15, 15, 15))
            d = ImageDraw.Draw(im)
            for i, idx in enumerate(idxs):
                x, y = sides(ours.get(idx), theirs.get(idx))
                im.paste(x.resize((rw, rh)), (0, i * (rh + 6))); im.paste(y.resize((rw, rh)), (rw + 8, i * (rh + 6)))
                d.text((6, i * (rh + 6) + 4), f"A  {idx / a.fps:.2f} s", fill=(255, 255, 255))
                d.text((rw + 14, i * (rh + 6) + 4), f"B  {idx / a.fps:.2f} s", fill=(255, 255, 255))
            im.save(path, quality=88)

        for t in times:
            idx = round(t * a.fps)
            pair(ours.get(idx), theirs.get(idx), os.path.join(out, f"pair_{t:06.2f}s.jpg"), f"{t:g} s")
            made += 1
        n = 0
        for idxs in strips:
            for i0 in range(0, len(idxs), 7):          # at most 7 rows a sheet, so each row stays large enough to read
                n += 1
                strip_sheet(idxs[i0:i0 + 7], os.path.join(out, f"strip_{n}.jpg"))
                made += 1
        for sec, idxs in enumerate(whole):
            strip_sheet(idxs, os.path.join(out, f"sec_{sec:02d}.jpg"))
            made += 1

    if solo:
        print(f"wrote {made} sheets of our frames alone to {out} (no reference, so no A or B and no key)")
        return
    key = os.path.join(a.key_dir, a.name + ".txt")
    with open(key, "w", encoding="utf-8") as fh:
        fh.write(f"A = {'ours' if swap else 'theirs'}, B = {'theirs' if swap else 'ours'}\n")
        fh.write(f"ours: {os.path.abspath(a.ours)}\ntheirs: {os.path.abspath(a.theirs)}\nsize {W}x{H}, jpeg {a.jpeg}, masks {masks}\n")
    print(f"wrote {made} sheets to {out} | key: {key} (keep it away from the judges)")


main()
