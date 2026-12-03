"""Proof for a web GLB: a fresh import's counts, and the original beside the web model from the same cameras.

  # fresh import of a DECODED glb into an empty scene: triangles, draw calls, materials, node names
  blender -b --factory-startup -P proof.py -- stats <decoded.glb> <out.json>

  # original (the section collections of SOURCE.blend) and the web model, same three cameras, same plain studio light
  blender -b SOURCE.blend --factory-startup -P proof.py -- compare web.json <out folder> <tag>=<decoded.glb> [<tag2>=<decoded2.glb>]
      -> <out folder>/cmp_<view>_orig.png and cmp_<view>_<tag>.png  (finish.py puts them side by side)

Blender cannot import meshopt-compressed files: decode first (node gltf_tools.mjs decode). The check is on a FRESH
import of the file that ships, never on the scene that exported it: an export can drop things silently.
Materials listed as "emissive" are rendered switched off on the web side, so the cold surfaces are compared.
A plain studio light on both sides is the point: it shows what the model and its textures lost, apart from whatever
the page's own lighting does later.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
MODE = args[0]
scene = bpy.context.scene


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    junk = [o for o in new if any(c.name.startswith("glTF_not_exported") for c in o.users_collection)]   # importer helpers, not in the file
    for o in junk:
        bpy.data.objects.remove(o, do_unlink=True)
    return [o for o in new if o not in junk]


def gpu():
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        cp = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                cp.compute_device_type = kind
                cp.get_devices()
                if any(d.type == kind for d in cp.devices):
                    for d in cp.devices:
                        d.use = d.type == kind
                    scene.cycles.device = "GPU"
                    return
            except Exception:
                continue
    except Exception:
        pass


if MODE == "stats":
    glb, out = os.path.abspath(args[1]), os.path.abspath(args[2])
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    new = import_glb(glb)
    tris = prims = 0
    mats, rows = set(), []
    for o in new:
        if o.type != "MESH":
            continue
        me = o.data
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        used = {p.material_index for p in me.polygons}
        tris += t; prims += len(used)
        mats |= {me.materials[i].name for i in used if i < len(me.materials) and me.materials[i]}
        rows.append({"mesh": o.name, "parent": o.parent.name if o.parent else None, "triangles": t, "primitives": len(used),
                     "attributes": sorted(a.name for a in me.attributes if a.name.startswith("_")),
                     "color_attributes": [a.name for a in me.color_attributes], "uv_layers": [u.name for u in me.uv_layers]})
    roots = [o for o in new if o.parent is None]
    tree = {r.name: [c.name for c in r.children] for r in roots}
    res = {"file": glb, "triangles": tris, "draw_calls": prims, "materials": sorted(mats), "hierarchy": tree, "meshes": rows,
           "extras": {o.name: {k: o[k] for k in o.keys() if not k.startswith("_")} for o in new if o.type == "EMPTY" and len(o.keys())}}
    json.dump(res, open(out, "w"), indent=1)
    print(f"[web] fresh import: {tris:,} triangles, {prims} draw calls, {len(mats)} materials, nodes {tree}")

elif MODE == "compare":
    cfg = json.load(open(args[1], encoding="utf-8"))["model"]
    out = os.path.abspath(args[2]); os.makedirs(out, exist_ok=True)
    variants = [a.split("=", 1) for a in args[3:]]
    origin_ob = bpy.data.objects.get(cfg.get("origin_object", ""))
    ORIGIN = origin_ob.matrix_world.copy() if origin_ob else Matrix.Identity(4)
    keep = set()
    for sec in cfg["sections"].values():
        col = bpy.data.collections[sec["collection"]]
        keep |= {o for o in col.all_objects if o.type == "MESH" and o.name not in set(cfg.get("drop_objects", []))}
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o not in keep:
            o.hide_render = True
    pts = [o.matrix_world @ Vector(c) for o in keep for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    C, S = (lo + hi) / 2, (hi - lo).length

    gpu()
    scene.cycles.samples = 96; scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1100, 800, 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.use_motion_blur = False
    for attr, val in (("view_transform", "AgX"), ("look", "None"), ("exposure", 0.0)):
        try:
            setattr(scene.view_settings, attr, val)
        except Exception:
            pass
    w = bpy.data.worlds.new("studio"); scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.045, 0.047, 0.052, 1); bg.inputs[1].default_value = 1.0
    s = S / 3.0
    for name, off, energy, size, col in (("key", (1.5, -3.0, 2.6), 900, 2.5, (1, 1, 1)), ("fill", (-2.5, -2.0, 0.6), 250, 3.0, (0.85, 0.9, 1.0)),
                                         ("rim", (3.2, 2.5, 1.8), 600, 2.0, (1, 1, 1))):
        l = bpy.data.lights.new(name, "AREA"); l.energy, l.size, l.color = energy * s * s, size * s, col
        o = bpy.data.objects.new(name, l); scene.collection.objects.link(o)
        o.location = C + Vector(off) * s
        o.rotation_euler = (C - o.location).to_track_quat("-Z", "Y").to_euler()
    cams = {}
    for view, d, zoom in (("quarter", (0.9, -1.0, 0.4), 1.0), ("side", (0.0, -1.0, 0.05), 1.0), ("close", (1.0, -0.6, 0.3), 2.2)):
        c = bpy.data.cameras.new(view); c.lens = 60; c.clip_start, c.clip_end = S * 0.01, S * 100
        o = bpy.data.objects.new("cam_" + view, c); scene.collection.objects.link(o)
        dv = Vector(d).normalized()
        o.location = C + dv * (S * 1.15 / zoom) / (2 * math.tan(math.atan(12 / 60)))
        o.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
        cams[view] = o

    def shoot(tag):
        for view, cam in cams.items():
            scene.camera = cam
            scene.render.filepath = os.path.join(out, f"cmp_{view}_{tag}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[web] rendered {view} {tag}")

    shoot("orig")
    for o in keep:
        o.hide_render = True
    for tag, glb in variants:
        new = import_glb(os.path.abspath(glb))
        for o in new:
            if o.parent is None:
                o.matrix_world = ORIGIN @ o.matrix_world
            for slot in (o.material_slots if o.type == "MESH" else []):       # glowing materials off: the page drives them,
                b = next((n for n in slot.material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if slot.material and slot.material.node_tree else None
                if b is not None and "Emission Strength" in b.inputs:           # and the comparison is of the cold surface
                    b.inputs["Emission Strength"].default_value = 0.0
        shoot(tag)
        for o in new:
            o.hide_render = True
else:
    sys.exit(__doc__)
