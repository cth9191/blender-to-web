"""Builds the object from its parts (and, in shot mode, the set and the shot), then previews, renders or saves.

Run it through the runner, which finds Blender and lets one render at a time use the GPU:

  python tools/bl.py --log logs/base_r1.log -- --parts 10 --views q_front,side --out previews/10/r1
  python tools/bl.py --log logs/shot.log -- --mode shot --frames 1,25,48 --quality draft --out renders/look1

or straight from Blender, from this folder:

  blender -b --factory-startup --python-exit-code 1 -P build.py -- --parts 10 --views q_front --out previews/10/r1

  --parts 10,30        only these parts (prefix match on the file name). Default: every object part (10-79);
                       shot mode adds 80-99. Parts 00-09 (stand-ins, tests) run only when listed.
  --mode preview|shot  preview: neutral studio light, square stills from kit.VIEWS. shot: the project's own camera
                       and light (parts 80-99), frames from --frames.
  --views a,b | none   preview views (kit.VIEWS plus parts.json "views"). none = build and report only.
  --focus x,y,z        centre the preview views on this root-space point instead of the whole object
  --zoom N             and go N times closer (a builder's close-up on a small part: --focus 0,0.05,0.24 --zoom 4)
  --frames 1,25,40-48  shot frames. --skip-done leaves out frames already in --out.
  --pose t             seconds: set the frame to that time of the shot before a preview (needs shot.json)
  --quality draft|review|final      --res 768 (preview size)      --samples N (preview samples, default 48)
  --clay               every material replaced by grey clay. In shot mode that includes the set and anything that
                       glows: a part that must keep its look sets ob["keep_material"] = True on those objects
  --wire               grey surfaces with their mesh edges drawn
  --colors object|section   every object (or every section) its own flat colour
  --turntable N        preview mode: N frames of the camera circling the object, 1280x720
  --save x.blend       save the scene (after building, before rendering)

Each part is parts/NN_name.py with build(ctx). Parts run in number order. A part builds into the collection named
after its file without ".py" (ctx.col()), and ends with ctx.kit.report(ctx.part).
ctx.shared is a dict parts use to hand things to later parts (a pivot, a list of anchor points).
"""
import argparse
import colorsys
import hashlib
import importlib.util
import math
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402


class Ctx:
    def __init__(self, scene, mode):
        self.scene, self.kit, self.mode = scene, kit, mode
        self.P, self.SHOT = kit.P, kit.SHOT
        self.shared = {}
        self.part = ""

    def col(self, name=None):
        return kit.col(name or self.part)


def flat_colour(name):
    h = int(hashlib.md5(name.encode()).hexdigest()[:6], 16) / 0xFFFFFF
    r, g, b = colorsys.hsv_to_rgb((h * 0.61803398875 * 7.0) % 1.0, 0.55 + 0.35 * ((h * 13) % 1.0), 0.75 + 0.25 * ((h * 29) % 1.0))
    m = bpy.data.materials.new("colour_" + name)
    tree, bsdf, _ = kit._bsdf(m)
    bsdf.inputs["Base Color"].default_value = (r ** 2.2, g ** 2.2, b ** 2.2, 1)
    bsdf.inputs["Roughness"].default_value = 0.6
    return m


def parse_frames(text):
    frames = []
    for tok in [t for t in text.split(",") if t.strip()]:
        if "-" in tok:
            lo, hi = tok.split("-")
            frames += list(range(int(lo), int(hi) + 1))
        else:
            frames.append(int(tok))
    return frames


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="")
    ap.add_argument("--mode", default="preview", choices=["preview", "shot"])
    ap.add_argument("--views", default="q_front,side")
    ap.add_argument("--frames", default="")
    ap.add_argument("--skip-done", action="store_true")
    ap.add_argument("--pose", type=float, default=None)
    ap.add_argument("--quality", default="draft")
    ap.add_argument("--res", type=int, default=768)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--view-transform", default="AgX")
    ap.add_argument("--out", default="previews")
    ap.add_argument("--prefix", default="f")
    ap.add_argument("--clay", action="store_true")
    ap.add_argument("--wire", action="store_true")
    ap.add_argument("--colors", default="", choices=["", "object", "section"])
    ap.add_argument("--save", default="")
    ap.add_argument("--turntable", type=int, default=0)
    ap.add_argument("--focus", default="")
    ap.add_argument("--zoom", type=float, default=0.0)
    a = ap.parse_args(argv)

    t0 = time.time()
    scene = kit.new_scene()
    devices = kit.use_gpu(scene)
    kit.setup_render(scene, a.quality, a.view_transform)
    kit.root()
    ctx = Ctx(scene, a.mode)
    wanted = [p.strip() for p in a.parts.split(",") if p.strip()]
    for fn in sorted(os.listdir(os.path.join(HERE, "parts"))):
        if not (fn[:2].isdigit() and fn.endswith(".py")):
            continue
        num = int(fn[:2])
        if wanted:
            if not any(fn.startswith(w) for w in wanted):
                continue
        elif num < 10 or (num >= 80 and a.mode != "shot"):
            continue              # 00-09 only when listed; 80-99 only in shot mode
        spec = importlib.util.spec_from_file_location(fn[:-3], os.path.join(HERE, "parts", fn))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        ctx.part = fn[:-3]
        t1 = time.time()
        mod.build(ctx)
        print(f"[build] {fn}: {time.time() - t1:.1f}s")
    meshes = [ob for ob in bpy.data.objects if ob.type == "MESH"]
    print(f"[build] built in {time.time() - t0:.1f}s; device: {devices or 'CPU'}; objects: {len(bpy.data.objects)}; triangles: {kit.tris(meshes)}")

    if a.clay:
        clay = kit.mat("clay")
        for ob in meshes:
            if not ob.get("keep_material"):
                ob.data.materials.clear()
                ob.data.materials.append(clay)
    if a.wire:
        wm = bpy.data.materials.new("wire_pass")
        tree, bsdf, _ = kit._bsdf(wm)
        wf = tree.nodes.new("ShaderNodeWireframe")
        wf.use_pixel_size = True
        wf.inputs["Size"].default_value = 0.7
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.inputs["Color1"].default_value = (0.42, 0.44, 0.47, 1)
        mix.inputs["Color2"].default_value = (0.01, 0.012, 0.015, 1)
        tree.links.new(wf.outputs["Fac"], mix.inputs["Fac"])
        tree.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.7
        for ob in meshes:
            ob.data.materials.clear()
            ob.data.materials.append(wm)
    if a.colors:
        made = {}
        for ob in meshes:
            if ob.get("keep_material"):
                continue
            key = ob.name if a.colors == "object" else (ob.users_collection[0].name if ob.users_collection else "none")
            if key not in made:
                made[key] = flat_colour(key)
            if ob.data.users > 1:          # linked copies share a mesh: give each its own so it can take its own colour
                ob.data = ob.data.copy()
            ob.data.materials.clear()
            ob.data.materials.append(made[key])
        print(f"[build] colours: {len(made)} ({a.colors})")
    if a.save:
        path = a.save if os.path.isabs(a.save) else os.path.join(HERE, a.save)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path)
        print("[build] saved", a.save)

    out = a.out if os.path.isabs(a.out) else os.path.join(HERE, a.out)
    os.makedirs(out, exist_ok=True)
    if a.mode == "preview":
        views = [] if a.views.strip().lower() in ("", "none") else [x.strip() for x in a.views.split(",") if x.strip()]
        if not views and not a.turntable:
            return
        kit.studio(scene)
        scene.render.resolution_x = scene.render.resolution_y = a.res
        scene.render.resolution_percentage = 100
        scene.cycles.samples = a.samples
        if a.pose is not None:
            scene.frame_set(kit.frame_of(a.pose))
        if a.turntable:
            from mathutils import Vector
            scene.render.resolution_x, scene.render.resolution_y = 1280, 720
            cam = kit.view_camera(scene, "q_front")
            centre, size = kit._centre_and_size()
            # far enough back that the whole object fits the height of a 16:9 frame from every side
            dist = size * 1.12 / (2 * (36 * 9 / 16 / 2) / cam.data.lens)
            height = dist * 0.26
            radius = math.sqrt(max(dist * dist - height * height, 1e-9))
            for i in range(a.turntable):
                ang = math.radians(-48.0) + math.tau * i / a.turntable
                cam.location = centre + Vector((math.cos(ang) * radius, math.sin(ang) * radius, height))
                cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
                scene.render.filepath = os.path.join(out, f"turn_{i + 1:04d}.png")
                bpy.ops.render.render(write_still=True)
            print(f"[turntable] {a.turntable} frames -> {os.path.relpath(out, HERE)}")
            return
        focus = [float(x) for x in a.focus.split(",")] if a.focus else None
        for v in views:
            kit.view_camera(scene, v, focus=focus, zoom=a.zoom or None)
            scene.render.filepath = os.path.join(out, f"{v}.png")
            t1 = time.time()
            bpy.ops.render.render(write_still=True)
            print(f"[preview] {v}: {time.time() - t1:.1f}s -> {os.path.relpath(scene.render.filepath, HERE)}")
    elif a.frames:
        frames = parse_frames(a.frames)
        if a.skip_done:
            frames = [f for f in frames if not os.path.exists(os.path.join(out, f"{a.prefix}{f:04d}.png"))]
        for f, path, secs in kit.render_frames(scene, frames, out, a.prefix):
            print(f"[render] frame {f}: {secs}s -> {os.path.relpath(path, HERE)}")


main()
