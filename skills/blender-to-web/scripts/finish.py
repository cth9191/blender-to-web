"""Compress, prove and describe the web GLBs. Plain Python: it calls node and Blender.

  python finish.py web.json [--tags heavy,light] [--source SOURCE.blend] [--no-render] [--copy-to site/public/assets]

For each tag it expects web_work/<tag>_raw.glb from build_web_glb.py, and makes, beside web.json:
  web_out/<tag>.glb              meshopt-compressed (textures to WebP), the file the page loads
  web_out/manifest.json          per file: bytes, triangles, draw calls, materials, textures, attributes; per section:
                                 triangles, bounding box and centre in the GLB's own space, order, part count.
                                 The page reads this instead of guessing where things are.
  web_out/compare_<view>.jpg     original | each web model, same camera, same plain light (needs --source)
  web_work/import_<tag>.json     counts from a fresh import of the decoded file

It stops with an error if a section named in web.json is missing from the file, if any primitive lacks the
_PARTCOLOR attribute, or if a section is more than 5% over its triangle budget.

Needs: node with `npm install` done in this folder; Blender (BLENDER environment variable, or on PATH); Pillow for the
side-by-side images.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("config")
ap.add_argument("--tags", default="")
ap.add_argument("--source", default="")
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--copy-to", default="")
a = ap.parse_args()
CFG_PATH = os.path.abspath(a.config)
BASE = os.path.dirname(CFG_PATH)
CFG = json.load(open(CFG_PATH, encoding="utf-8"))["model"]
WORK, OUT = os.path.join(BASE, "web_work"), os.path.join(BASE, "web_out")
os.makedirs(OUT, exist_ok=True)
ROOT, SECS = CFG.get("root", "MODEL"), list(CFG["sections"])
tags = [t for t in a.tags.split(",") if t] or [os.path.basename(p)[:-8] for p in sorted(glob.glob(os.path.join(WORK, "*_raw.glb")))]
if not tags:
    sys.exit("no web_work/*_raw.glb: run build_web_glb.py first")


def find_blender():
    cands = [os.environ.get("BLENDER"), shutil.which("blender")]
    for pat in (r"C:\Program Files\Blender Foundation\*\blender.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Blender Foundation", "*", "blender.exe"),
                "/Applications/Blender.app/Contents/MacOS/Blender", "/usr/bin/blender", "/snap/bin/blender"):
        cands += sorted(glob.glob(pat), reverse=True)
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit("Blender not found: set BLENDER to the full path of the blender executable")


def run(cmd, log=None):
    print(">", " ".join(os.path.basename(c) if os.path.isabs(c) else c for c in cmd[:5]), "...", flush=True)
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if log:
        open(os.path.join(WORK, log), "w", encoding="utf-8").write(r.stdout + r.stderr)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        sys.exit("failed: " + " ".join(cmd[:4]))
    return r.stdout


if not os.path.isdir(os.path.join(HERE, "node_modules")):
    sys.exit(f"run `npm install` in {HERE} first (finish.py runs gltf_tools.mjs from its own folder)")
NODE = ["node", "--max-old-space-size=16000", "gltf_tools.mjs"]
print("[web] files:", ", ".join(t + "_raw.glb" for t in tags), "(every *_raw.glb in web_work unless --tags names them: delete stale ones)")
man = {"what": "Web GLBs cut from a Blender model by build_web_glb.py and finish.py.",
       "compression": {"method": "meshopt (EXT_meshopt_compression with KHR_mesh_quantization)",
                       "three": "import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'; gltfLoader.setMeshoptDecoder(MeshoptDecoder)",
                       "textures": "WebP inside the GLB (EXT_texture_webp). Base colour is sRGB. The second texture is roughness in green and metallic in blue."},
       "space": "glTF, Y up, metres. Blender (x, y, z) becomes glTF (x, z, -y).",
       "vertex_colours": "COLOR_0 is baked ambient occlusion only (grey, lifted so nothing is black). three's GLTFLoader multiplies it into the base colour; apply it once, not twice.",
       "partcolor": "Custom attribute _PARTCOLOR (vec3, linear RGB): one colour per part of the source model. In three it is geometry.attributes._partcolor.",
       "order": "sections_in_order (and each section node's extras.order) is the page order. The exporter writes the root's children alphabetically: never rely on child order.",
       "nodes": "Move, hide and recolour the SECTION nodes by name. The mesh under each one may carry a small transform of its own after compression: leave it alone.",
       "root": ROOT, "sections_in_order": SECS, "files": {}}
decoded = {}
for tag in tags:
    raw, comp, dec = os.path.join(WORK, tag + "_raw.glb"), os.path.join(OUT, tag + ".glb"), os.path.join(WORK, tag + "_decoded.glb")
    run(NODE + ["compress", raw, comp, "webp"])
    run(NODE + ["decode", comp, dec])
    st_dec = json.loads(run(NODE + ["stats", dec, ROOT, ",".join(SECS)]))       # the shipped data, decoded: what the page will get
    st = json.loads(run(NODE + ["stats", comp, ROOT, ",".join(SECS)]))
    build = json.load(open(os.path.join(WORK, tag + "_stats.json")))
    for s in SECS:
        d = st_dec["sections"][s]
        if d.get("missing"):
            sys.exit(f"{tag}: section '{s}' is missing from the file")
        if d["partcolor_primitives"] != d["draw_calls"]:
            sys.exit(f"{tag}: section '{s}' has primitives without _PARTCOLOR")
        budget = build["sections"][s]["target_tris"]
        if d["triangles"] > budget * 1.05:
            sys.exit(f"{tag}: section '{s}' has {d['triangles']} triangles, over its budget of {budget}")
        d["source_triangles"], d["source_objects"] = build["sections"][s]["source_tris"], build["sections"][s]["source_objects"]
        d["hidden_faces_culled"], d["decimated"] = build["sections"][s].get("hidden_faces_culled"), build["sections"][s].get("decimated")
    if "COLOR_0" not in st_dec["attributes"]:
        sys.exit(f"{tag}: no COLOR_0 (the baked ambient occlusion) in the file")
    if sorted(st_dec["root_children"]) != sorted(SECS):
        sys.exit(f"{tag}: the root's children are {st_dec['root_children']}, web.json says {SECS}")
    if build.get("warnings"):
        print(f"[web] {tag}: {len(build['warnings'])} warnings from the build (things that will not look as they do in Blender):")
        for wmsg in build["warnings"]:
            print("[web]    -", wmsg)
    st["warnings"] = build.get("warnings", [])
    st["sections"] = st_dec["sections"]                                           # boxes in real (unquantized) space
    st["bbox_min"], st["bbox_max"] = st_dec["bbox_min"], st_dec["bbox_max"]
    st["bytes"], st["bytes_uncompressed"] = os.path.getsize(comp), os.path.getsize(raw)
    st["source_triangles"] = build["source_tris"]
    man["files"][tag + ".glb"] = st
    decoded[tag] = dec
    print(f"[web] {tag}.glb: {st['bytes'] / 1e6:.2f} MB, {st['triangles']:,} triangles (source {build['source_tris']:,}), {st['draw_calls']} draw calls")
    if not a.no_render:
        run([find_blender(), "-b", "--factory-startup", "-P", "proof.py", "--", "stats", dec, os.path.join(WORK, f"import_{tag}.json")], log=f"import_{tag}.log")
        imp = json.load(open(os.path.join(WORK, f"import_{tag}.json")))
        if imp["triangles"] != st_dec["triangles"] or imp["draw_calls"] != st_dec["draw_calls"]:
            sys.exit(f"{tag}: a fresh import has {imp['triangles']} triangles in {imp['draw_calls']} draw calls, the file says {st_dec['triangles']} in {st_dec['draw_calls']}")
        st["fresh_import"] = {"triangles": imp["triangles"], "draw_calls": imp["draw_calls"], "hierarchy": imp["hierarchy"]}
json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
print("[web] wrote", os.path.join(OUT, "manifest.json"))

if a.source and not a.no_render:
    from PIL import Image
    run([find_blender(), "-b", os.path.abspath(a.source), "--factory-startup", "-P", "proof.py", "--", "compare", CFG_PATH, WORK] +
        [f"{t}={decoded[t]}" for t in tags], log="compare.log")
    for view in ("quarter", "side", "close"):
        ims = [Image.open(os.path.join(WORK, f"cmp_{view}_{t}.png")).convert("RGB") for t in ["orig"] + tags]
        sheet = Image.new("RGB", (sum(i.width for i in ims) + 8 * (len(ims) - 1), ims[0].height), (255, 255, 255))
        x = 0
        for i in ims:
            sheet.paste(i, (x, 0)); x += i.width + 8
        sheet.save(os.path.join(OUT, f"compare_{view}.jpg"), quality=90)
    print("[web] comparison images (original | " + " | ".join(tags) + "):", os.path.join(OUT, "compare_*.jpg"))

if a.copy_to:      # every check above has passed: copy under temporary names, then swap them in together, manifest last
    dst = os.path.abspath(a.copy_to); os.makedirs(dst, exist_ok=True)
    names = [t + ".glb" for t in tags] + ["manifest.json"]
    for n in names:
        shutil.copy2(os.path.join(OUT, n), os.path.join(dst, "." + n + ".incoming"))
    for n in names:
        os.replace(os.path.join(dst, "." + n + ".incoming"), os.path.join(dst, n))
    print("[web] copied to", dst)
