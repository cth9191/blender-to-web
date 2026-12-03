"""Pull the boxes' zips into a render folder, verify every frame, and say which boxes are safe to stop.

  python farm/fetch.py <job> <render folder> [box numbers...] [--size 1920x1080]

Reads farm/job_<job>.json (which frames each box owes) and farm/urls_<job>.json (out.N.get: where box N's zip can be
downloaded; an http(s) link or a local file path). For each box it downloads the zip, unpacks the PNGs into the
render folder, opens every frame it owes (a truncated or corrupt PNG fails here, not in the edit) and checks its
size if --size is given.

  box 3: 66 of 66 frames verified, 412 MB -> SAFE TO STOP box 3
  box 5: 41 of 66 frames verified; missing or bad 25 -> do NOT stop; re-render 201,209,...

Stop a box only after its line says SAFE TO STOP: once a box is stopped its disk is gone. Then stop it at once: a
rented box bills by the minute whether it is rendering or not. farm/missing_<job>.txt gets every frame still owed,
ready for `pack.py <job>b --frames-file farm/missing_<job>.txt`.
Needs Pillow for the verify step (without it, frames are only checked for being there and not empty).
"""
import json
import os
import shutil
import sys
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("job")
ap.add_argument("dest")
ap.add_argument("boxes", nargs="*")
ap.add_argument("--size", default="")
a = ap.parse_args()
job, dest, boxes = a.job, a.dest, a.boxes
size = tuple(int(x) for x in a.size.lower().split("x")) if a.size else None
J = json.load(open(f"farm/job_{job}.json"))
U = json.load(open(f"farm/urls_{job}.json")) if os.path.exists(f"farm/urls_{job}.json") else {"out": {}}
try:
    from PIL import Image
except ImportError:
    Image = None
    print("[farm] Pillow not installed: frames are checked for presence only")
os.makedirs(dest, exist_ok=True)
os.makedirs(f"farm/zips_{job}", exist_ok=True)


def frame_no(name):
    digits = "".join(ch for ch in os.path.splitext(os.path.basename(name))[0] if ch.isdigit())
    return int(digits) if digits else None


def good(path):
    if not os.path.exists(path) or os.path.getsize(path) < 1024:
        return False
    if Image is None:
        return True
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            im.load()
            return size is None or im.size == size
    except Exception:
        return False


owed_all, missing_all = [], []
for b in (boxes or sorted(J["frames"], key=int)):
    owed = [int(x) for x in J["frames"][b].split(",")]
    owed_all += owed
    src = (U.get("out", {}).get(b) or {}).get("get")
    zpath = f"farm/zips_{job}/b{b}.zip"
    if not src:
        print(f"box {b}: no download link in farm/urls_{job}.json")
    else:
        try:
            if os.path.exists(src):
                shutil.copyfile(src, zpath)
            else:
                with urllib.request.urlopen(src, timeout=600) as r, open(zpath, "wb") as fh:
                    shutil.copyfileobj(r, fh)
            with zipfile.ZipFile(zpath) as z:
                for name in z.namelist():
                    if name.lower().endswith(".png"):
                        with open(os.path.join(dest, os.path.basename(name)), "wb") as fh:
                            fh.write(z.read(name))
        except Exception as e:
            print(f"box {b}: download or unzip failed: {e}")
    have = {frame_no(n): os.path.join(dest, n) for n in os.listdir(dest) if n.lower().endswith(".png")}
    ok = [f for f in owed if f in have and good(have[f])]
    miss = [f for f in owed if f not in ok]
    missing_all += miss
    mb = os.path.getsize(zpath) // 1048576 if os.path.exists(zpath) else 0
    if miss:
        print(f"box {b}: {len(ok)} of {len(owed)} frames verified; missing or bad {len(miss)} -> do NOT stop; re-render {','.join(map(str, miss[:40]))}{' ...' if len(miss) > 40 else ''}")
    else:
        print(f"box {b}: {len(ok)} of {len(owed)} frames verified, {mb} MB -> SAFE TO STOP box {b}")
open(f"farm/missing_{job}.txt", "w").write(",".join(map(str, sorted(missing_all))))
print(f"[farm] frames verified: {len(owed_all) - len(missing_all)} of {len(owed_all)}; still owed: {len(missing_all)} (farm/missing_{job}.txt)")
sys.exit(1 if missing_all else 0)
