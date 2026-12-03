"""Cut a heavy, procedurally shaded Blender model down to a GLB a browser can run, and keep the look.

  blender -b SOURCE.blend --factory-startup -P build_web_glb.py -- web.json [--tag heavy] [--scale 1.0] [--px 2048]

Re-runnable and read-only on the source: it works on copies and saves its own files beside web.json:
  web_work/<tag>_raw.glb     the export, uncompressed (finish.py compresses and proves it)
  web_work/<tag>_web.blend   the cut-down scene, for looking at what was done
  web_work/tex_<tag>/        the baked textures
  web_work/<tag>_stats.json  what was cut, section by section

web.json "model" block (see web.example.json):
  root            name of the GLB's root node
  origin_object   optional: an object whose position becomes the GLB's origin (the model's own root empty)
  sections        {name: {"collection": "...", "triangles": N, "atlas_px": 1024}}  in the order the page will use.
                  Each becomes ONE named child node of the root: the page moves, hides and recolours sections by name.
  split_bake      optional {group: {"section": "...", "objects": ["name prefix", ...], "atlas_px": 2048}}: objects
                  that deserve their own texture (the hero surface the eye goes to)
  emissive        optional {material name: {"materials": ["source material", ...], "color": [r, g, b]}}: faces that
                  used those source materials get a second material the page can light up
  drop_objects, drop_materials   things that must not ship (text, logos, markings, helpers)
  priority        {"keep": ["name part", ...], "give": ["bolt", ...]}: who keeps triangles and who gives them up
                  when a section is over budget
  loose_max       loose pieces smaller than this (metres) are removed. Keep it SMALL (0.0015): a row of bolts is
                  made of small loose pieces, and a model without its bolts looks like a toy.
  cull            "section" (default: a face is removed only if no ray from it escapes its own section, so nothing
                  goes missing when the sections are pulled apart), "model" (escape the whole model: cuts more, for
                  a model that never comes apart) or "none"
  ao_distance     metres: how far ambient occlusion reaches (about 5% of the model's size)
  normals         true: also bake a tangent-space normal map from the source's bump and bevel nodes

--scale multiplies every section's triangle budget (one config, a heavy and a light file). --px overrides every
atlas size and --normals 0|1 overrides "normals": a light file is usually `--scale 0.3 --px 1024 --normals 0`.
Environment: BAKE_SAMPLES (default 6).

It stops with a message, instead of shipping something quietly wrong, if a section's collection is missing or
empty, or if origin_object or a split_bake section is misspelled. It warns (in the log and in <tag>_stats.json under
"warnings") about materials it cannot read fully: only the Principled BSDF's Base Color, Roughness and Metallic are
baked, so a material with no Principled BSDF, or one whose look comes from emission, transmission or a mix of
shaders, will not come through as it looks in Blender. Read the warnings and look at the comparison images.

Per section: apply modifiers -> drop loose pieces and unwanted faces -> remove faces no ray can reach -> decimate
only if still over budget -> write each part's colour as a vertex attribute (_PARTCOLOR) -> join each bake group into
ONE object -> unique UVs -> bake base colour, then roughness + metallic, from the source's own node trees ->
ambient occlusion into vertex colours (COLOR_0) -> one material per bake group -> one mesh per section -> export.

Moving parts are not handled here (see references/heavy-model.md, "Moving parts").
"""
import colorsys
import hashlib
import json
import math
import os
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    sys.exit(__doc__)
CFG_PATH = os.path.abspath(argv[0])


def opt(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


CFG = json.load(open(CFG_PATH, encoding="utf-8"))["model"]
TAG = opt("--tag", os.path.splitext(CFG.get("file", "model.glb"))[0])
SCALE = float(opt("--scale", "1"))
PX_ALL = opt("--px", "")
BASE = os.path.dirname(CFG_PATH)
WORK = os.path.join(BASE, "web_work"); os.makedirs(WORK, exist_ok=True)
TEX = os.path.join(WORK, "tex_" + TAG); os.makedirs(TEX, exist_ok=True)
T0 = time.time()


def log(*a):
    print("[web %6.1fs]" % (time.time() - T0), *a, flush=True)


scene = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
SECTIONS = {k: (v["collection"], int(v["triangles"] * SCALE), int(PX_ALL or v.get("atlas_px", 1024))) for k, v in CFG["sections"].items()}
ROOT = CFG.get("root", "MODEL")
origin_ob = bpy.data.objects.get(CFG.get("origin_object", ""))
if CFG.get("origin_object") and origin_ob is None:
    sys.exit(f"web.json: origin_object '{CFG['origin_object']}' is not in this file")
for _g, _spec in CFG.get("split_bake", {}).items():
    if _spec.get("section") not in CFG["sections"]:
        sys.exit(f"web.json: split_bake '{_g}' names section '{_spec.get('section')}', which is not in sections")
ORIGIN = origin_ob.matrix_world.copy() if origin_ob else Matrix.Identity(4)
ORIGIN_INV = ORIGIN.inverted()
DROP_OBJECTS = set(CFG.get("drop_objects", []))
DROP_MATERIALS = set(CFG.get("drop_materials", []))
LOOSE_MAX = float(CFG.get("loose_max", 0.0015))
CULL = CFG.get("cull", "section")
NORMALS = bool(int(opt("--normals", "1" if CFG.get("normals", False) else "0")))
WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)
    print("[web] WARNING:", msg, flush=True)
KEEP = [k.lower() for k in CFG.get("priority", {}).get("keep", [])]
GIVE = [k.lower() for k in CFG.get("priority", {}).get("give", ["bolt", "rivet", "nut", "washer", "weld", "screw"])]
EMISSIVE = CFG.get("emissive", {})
HOT_OF = {src: name for name, spec in EMISSIVE.items() for src in spec.get("materials", [])}


def prio(name):
    n = name.lower()
    if any(k in n for k in GIVE):
        return 0.45
    if any(k in n for k in KEEP):
        return 1.6
    return 1.0


# ----------------------------------------------------------------------------- cycles (baking needs it)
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
                break
        except Exception:
            continue
except Exception as e:
    log("no GPU for baking, using the CPU:", e)


def partcolor(name):
    """A stable bright colour from a part's name: the same part gets the same colour in every build."""
    h = int(hashlib.md5(name.encode()).hexdigest()[:6], 16) / 0xFFFFFF
    r, g, b = colorsys.hsv_to_rgb((h * 0.61803398875 * 7.0) % 1.0, 0.55 + 0.35 * ((h * 13) % 1.0), 0.75 + 0.25 * ((h * 29) % 1.0))
    return (r ** 2.2, g ** 2.2, b ** 2.2)


def default_mat():
    m = bpy.data.materials.get("web_default")
    if m is None:
        m = bpy.data.materials.new("web_default")
        if m.node_tree is None:
            m.use_nodes = True
    return m


# ----------------------------------------------------------------------------- copies with modifiers applied
stats = {"tag": TAG, "scale": SCALE, "sections": {}}
copies, src_names = {}, {}
keep = bpy.data.collections.new("WEB"); scene.collection.children.link(keep)
for sec, (cname, target, px) in SECTIONS.items():
    copies[sec] = []
    col = bpy.data.collections.get(cname)
    if col is None:
        sys.exit(f"web.json: section '{sec}' names collection '{cname}', which is not in this file")
    srcs = [o for o in col.all_objects if o.type == "MESH" and not o.hide_render and o.name not in DROP_OBJECTS]
    if not srcs:
        sys.exit(f"web.json: section '{sec}' (collection '{cname}') has no mesh objects to ship")
    st = stats["sections"][sec] = {"source_objects": len(srcs), "source_tris": 0, "target_tris": target}
    for o in srcs:
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        me.materials.clear()
        for s in o.material_slots:
            me.materials.append(s.material)
        if not any(me.materials):          # a join would hand its faces to a neighbour's material
            me.materials.clear(); me.materials.append(default_mat())
            warn(f"{o.name} has no material: baked as plain grey")
        st["source_tris"] += sum(len(p.vertices) - 2 for p in me.polygons)
        c = bpy.data.objects.new("w_" + o.name, me)
        c.matrix_world = o.matrix_world.copy()
        keep.objects.link(c)
        c["src"] = o.name; c["sec"] = sec
        # part identity for the page: one colour per source object, on every vertex, so it survives joining
        at = me.attributes.new("_PARTCOLOR", "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", np.tile(np.array(partcolor(o.name), np.float32), len(me.vertices)))
        copies[sec].append(c); src_names[c.name] = o.name
# everything else goes, so bakes and ambient occlusion see only what ships
for o in list(bpy.data.objects):
    if o.name not in keep.objects:
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(scene.collection.children):
    if c != keep:
        scene.collection.children.unlink(c)
log("copies made", {k: len(v) for k, v in copies.items()})


def tris_of(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ----------------------------------------------------------------------------- loose pieces, unwanted faces, flat over-segmentation
for sec, objs in copies.items():
    removed_islands = removed_faces = 0
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data)
        bad_mi = {i for i, m in enumerate(o.data.materials) if m and m.name in DROP_MATERIALS}
        kill = [f for f in bm.faces if f.material_index in bad_mi]
        removed_faces += len(kill)
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
        sx = o.matrix_world.to_scale()
        seen = set(); dead = []
        for f in bm.faces:
            if f.index in seen:
                continue
            stack = [f]; isl = []; seen.add(f.index)
            while stack:
                g = stack.pop(); isl.append(g)
                for e in g.edges:
                    for h in e.link_faces:
                        if h.index not in seen:
                            seen.add(h.index); stack.append(h)
            vs = {v for g in isl for v in g.verts}
            co = np.array([v.co[:] for v in vs]) * np.array(sx[:])
            if (co.max(0) - co.min(0)).max() < LOOSE_MAX:
                dead.extend(isl); removed_islands += 1
        if dead:
            bmesh.ops.delete(bm, geom=dead, context="FACES")
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.6), verts=bm.verts[:], edges=bm.edges[:], delimit={"MATERIAL", "SEAM", "SHARP"})
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(o.data); bm.free()
    st = stats["sections"][sec]
    st["loose_islands_removed"], st["unwanted_faces_removed"] = removed_islands, removed_faces
    st["after_cleanup_tris"] = sum(tris_of(o) for o in objs)
log("cleanup", {k: stats["sections"][k]["after_cleanup_tris"] for k in copies})


def decimate_to(objs, target):
    """Weighted: small dense hardware gives triangles up first, structure keeps them."""
    t = {o.name: tris_of(o) for o in objs}
    w = {o.name: (t[o.name] ** 0.75) * prio(src_names[o.name]) for o in objs}
    alloc = {}
    pool = list(objs); budget = target
    for _ in range(6):
        tw = sum(w[o.name] for o in pool) or 1
        over = [o for o in pool if budget * w[o.name] / tw >= t[o.name]]
        if not over:
            break
        for o in over:
            alloc[o.name] = t[o.name]; budget -= t[o.name]; pool.remove(o)
    tw = sum(w[o.name] for o in pool) or 1
    for o in pool:
        alloc[o.name] = max(60, budget * w[o.name] / tw)
    for o in objs:
        r = alloc[o.name] / max(1, t[o.name])
        if r >= 0.98 or t[o.name] < 120:
            continue
        m = o.modifiers.new("dec", "DECIMATE"); m.decimate_type = "COLLAPSE"; m.ratio = max(0.01, r); m.use_collapse_triangulate = True
        d = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(d), preserve_all_data_layers=True, depsgraph=d)
        o.modifiers.remove(m)
        old = o.data; o.data = me; bpy.data.meshes.remove(old)


# ----------------------------------------------------------------------------- cull what no ray can reach, then decimate only if needed
FIB = []
for i in range(48):          # 48 directions spread evenly over the sphere
    z = 1 - 2 * (i + 0.5) / 48; r = math.sqrt(max(0, 1 - z * z)); ph = i * math.pi * (3 - math.sqrt(5))
    FIB.append(Vector((r * math.cos(ph), r * math.sin(ph), z)))
allpts = [o.matrix_world @ Vector(c) for objs in copies.values() for o in objs for c in o.bound_box]
SIZE = max((Vector([max(p[i] for p in allpts) for i in range(3)]) - Vector([min(p[i] for p in allpts) for i in range(3)])).length, 1e-6) if allpts else 1.0


def bvh_of(objs):
    bm_all = bmesh.new(); owners = []
    for o in objs:
        me = o.data.copy(); me.transform(o.matrix_world)
        n0 = len(bm_all.faces); bm_all.from_mesh(me); bpy.data.meshes.remove(me)
        owners.append((o, n0, len(bm_all.faces)))
    bm_all.faces.ensure_lookup_table()
    return bm_all, owners, BVHTree.FromBMesh(bm_all, epsilon=0.0)


whole = bvh_of([o for objs in copies.values() for o in objs]) if CULL == "model" else None
for sec, objs in copies.items():
    target = SECTIONS[sec][1]
    st = stats["sections"][sec]
    if sum(tris_of(o) for o in objs) > 2.6 * target:
        decimate_to(objs, int(2.6 * target))
        if whole:
            whole[0].free(); whole = bvh_of([o for ob in copies.values() for o in ob])
    hidden_total = tested = 0
    if CULL != "none":
        bm_all, owners, bvh = whole if whole else bvh_of(objs)
        eps, reach = SIZE * 1e-4, SIZE * 3
        for o, a, b in owners:
            if o not in objs:
                continue
            hid = []
            for fi in range(a, b):
                c = bm_all.faces[fi].calc_center_median(); tested += 1
                if not any(bvh.ray_cast(c + d * eps, d, reach)[0] is None for d in FIB):
                    hid.append(fi - a)
            if hid:
                bmo = bmesh.new(); bmo.from_mesh(o.data); bmo.faces.ensure_lookup_table()
                bmesh.ops.delete(bmo, geom=[bmo.faces[i] for i in hid], context="FACES")
                bmo.to_mesh(o.data); bmo.free(); hidden_total += len(hid)
        if not whole:
            bm_all.free()
        else:
            whole[0].free(); whole = bvh_of([o for ob in copies.values() for o in ob])
    st["hidden_faces_culled"] = hidden_total
    log(sec, "culled", hidden_total, "of", tested)
    decimate_to(objs, target)
    for _ in range(3):   # collapse overshoots a little: correct until within 2%
        now = sum(tris_of(o) for o in objs)
        if now <= target * 1.02:
            break
        decimate_to(objs, int(target * target / now))
    for o in list(objs):
        if len(o.data.polygons) == 0:
            objs.remove(o); bpy.data.objects.remove(o, do_unlink=True)
    for o in objs:
        # the clean-up above rebuilds each mesh, which drops any custom normals the source had (a bevel with hardened
        # normals, a weighted-normal modifier). Without them a bevelled flat face shades as a pillow. Face-weighted
        # normals put the flat faces back flat; they are baked into the mesh here so the bake and the export agree.
        o.data.set_sharp_from_angle(angle=math.radians(38))
        for p in o.data.polygons:
            p.use_smooth = True
        m = o.modifiers.new("wn", "WEIGHTED_NORMAL"); m.keep_sharp = True; m.weight = 50
        d = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(d), preserve_all_data_layers=True, depsgraph=d)
        o.modifiers.remove(m)
        old = o.data; o.data = me; bpy.data.meshes.remove(old)
    st["final_tris"] = sum(tris_of(o) for o in objs)
    st["decimated"] = st["final_tris"] < st["after_cleanup_tris"] - hidden_total - 2
    log(sec, "final tris", st["final_tris"], "(target %d)" % target)
if whole:
    whole[0].free()

# ----------------------------------------------------------------------------- bake groups
groups = {}   # group name -> [section, objects, px]
for sec, objs in copies.items():
    rest = list(objs)
    for g, spec in CFG.get("split_bake", {}).items():
        if spec["section"] != sec:
            continue
        own = [o for o in rest if src_names[o.name].startswith(tuple(spec["objects"]))]
        if own:
            groups[g] = [sec, own, int(PX_ALL or spec.get("atlas_px", SECTIONS[sec][2]))]
            rest = [o for o in rest if o not in own]
    if rest:
        groups[sec] = [sec, rest, SECTIONS[sec][2]]


def select_only(objs, active=None):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def out_node(nt):
    return next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")


def bsdf_of(nt):
    return next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)


FALLBACK = {"Base Color": (0.5, 0.5, 0.5, 1.0), "Roughness": 0.6, "Metallic": 0.0}


def feed(nt, socket_name, to_socket):
    """Wire whatever drives a Principled input (a node tree or a plain value) into to_socket."""
    b = bsdf_of(nt)
    for l in list(to_socket.links):
        nt.links.remove(l)
    if b is None:
        v = FALLBACK[socket_name]
        em = next((n for n in nt.nodes if n.type == "EMISSION" and n.name != "__bake_em"), None)
        if socket_name == "Base Color" and em is not None:       # an emission-only material: keep its colour at least
            if em.inputs["Color"].is_linked:
                nt.links.new(em.inputs["Color"].links[0].from_socket, to_socket)
                return
            v = em.inputs["Color"].default_value
    else:
        sock = b.inputs[socket_name]
        if sock.is_linked:
            nt.links.new(sock.links[0].from_socket, to_socket)
            return
        v = sock.default_value
    if to_socket.type == "RGBA":
        to_socket.default_value = (v[0], v[1], v[2], 1) if hasattr(v, "__len__") else (v, v, v, 1)
    else:
        to_socket.default_value = v[0] if hasattr(v, "__len__") else v


def rewire(mat, img, kind):
    """Point the material's output at a plain emission of the thing being baked, so an EMIT bake reads it exactly."""
    nt = mat.node_tree
    em = nt.nodes.get("__bake_em") or nt.nodes.new("ShaderNodeEmission"); em.name = "__bake_em"
    tex = nt.nodes.get("__bake_tex") or nt.nodes.new("ShaderNodeTexImage"); tex.name = "__bake_tex"
    tex.image = img; nt.nodes.active = tex
    em.inputs["Strength"].default_value = 1.0
    if kind == "basecolor":
        feed(nt, "Base Color", em.inputs["Color"])
    else:   # one pass for both: red unused (1), green = roughness, blue = metallic (the glTF layout)
        cc = nt.nodes.get("__bake_cc") or nt.nodes.new("ShaderNodeCombineColor"); cc.name = "__bake_cc"
        cc.inputs[0].default_value = 1.0
        feed(nt, "Roughness", cc.inputs[1]); feed(nt, "Metallic", cc.inputs[2])
        for l in list(em.inputs["Color"].links):
            nt.links.remove(l)
        nt.links.new(cc.outputs[0], em.inputs["Color"])
    out = out_node(nt)
    for l in list(out.inputs["Surface"].links):
        nt.links.remove(l)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


orig_surface = {}


def remember(mat):
    if mat.name not in orig_surface:
        links = out_node(mat.node_tree).inputs["Surface"].links
        orig_surface[mat.name] = links[0].from_socket if links else None


def surface_restore(mat):
    nt = mat.node_tree
    out = out_node(nt)
    for l in list(out.inputs["Surface"].links):
        nt.links.remove(l)
    if orig_surface.get(mat.name):
        nt.links.new(orig_surface[mat.name], out.inputs["Surface"])
    nt.nodes.active = nt.nodes.get("__bake_tex")


def save_img(im, path, fmt):
    im.filepath_raw = path; im.file_format = fmt
    try:
        im.save(filepath=path, quality=92)
    except TypeError:
        im.save()


# Cycles bakes object by object over the whole image: a hundred objects at 4K takes many minutes a pass, one joined
# object takes seconds. Join each bake group first. A procedural material usually reads per-object inputs, which a
# join would change, so those are written into attributes first and the node trees are re-pointed at them:
#   Texture Coordinate > Object -> attribute 'objco'   (each part's own object-space position)
#   Texture Coordinate > Normal -> attribute 'objno'   (object-space normal)
#   Texture Coordinate > Generated (and any texture with nothing plugged into its Vector) -> attribute 'objgen'
#                                                        (each part's own 0-1 box, taken from its mesh after modifiers)
#   Object Info > Random        -> attribute 'objrand' (one value per part)
random.seed(7)
for objs_ in copies.values():
    for o in objs_:
        me = o.data; n = len(me.vertices)
        co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
        no = np.empty(n * 3, np.float32); me.vertex_normals.foreach_get("vector", no)
        c3 = co.reshape(-1, 3)
        lo3 = c3.min(0) if n else np.zeros(3, np.float32)
        span = np.maximum((c3.max(0) - lo3) if n else np.ones(3, np.float32), 1e-9)
        gen = ((c3 - lo3) / span).astype(np.float32).ravel()
        for name, arr in (("objco", co), ("objno", no), ("objgen", gen)):
            at = me.attributes.new(name, "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", arr)
        at = me.attributes.new("objrand", "FLOAT", "POINT"); at.data.foreach_set("value", np.full(n, random.random(), np.float32))
done_mats = set()
for objs_ in copies.values():
    for o in objs_:
        for m in o.data.materials:
            if not m or m.name in done_mats or m.node_tree is None:
                continue
            done_mats.add(m.name); nt = m.node_tree
            for nd in list(nt.nodes):
                if nd.type == "TEX_COORD":
                    for outn, attn in (("Object", "objco"), ("Normal", "objno"), ("Generated", "objgen")):
                        if nd.outputs[outn].is_linked:
                            at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = attn; at.attribute_type = "GEOMETRY"
                            for l in list(nd.outputs[outn].links):
                                nt.links.new(at.outputs["Vector"], l.to_socket)
                if nd.type in ("TEX_NOISE", "TEX_VORONOI", "TEX_WAVE", "TEX_MAGIC", "TEX_GRADIENT", "TEX_CHECKER", "TEX_BRICK") and not nd.inputs["Vector"].is_linked:
                    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "objgen"; at.attribute_type = "GEOMETRY"
                    nt.links.new(at.outputs["Vector"], nd.inputs["Vector"])       # an unplugged texture reads Generated coordinates
                if nd.type == "OBJECT_INFO" and nd.outputs["Random"].is_linked:
                    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "objrand"; at.attribute_type = "GEOMETRY"
                    for l in list(nd.outputs["Random"].links):
                        nt.links.new(at.outputs["Fac"], l.to_socket)
for g in list(groups):
    sec, objs, px = groups[g]
    if len(objs) > 1:
        select_only(objs)
        with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
            bpy.ops.object.join()
    j = objs[0]; j.name = "bake_" + g; j["sec"] = sec; j["group"] = g
    groups[g] = [sec, [j], px]
copies = {sec: [o for o in bpy.data.objects if o.get("sec") == sec and o.type == "MESH"] for sec in copies}
log("joined for bake", list(groups))

scene.cycles.samples = int(os.environ.get("BAKE_SAMPLES", "6"))
scene.render.bake.use_clear = True
tex_files = {}
for g in list(groups):
    sec, objs, px = groups[g]
    for o in objs:
        uvs = o.data.uv_layers
        if uvs.get("atlas") is None:
            a_ = uvs.new(name="atlas"); uvs.active = a_
    select_only(objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    t = time.time()
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=2.5 / px, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    log("uv", g, "%.1fs" % (time.time() - t))
    mats = {m for o in objs for m in o.data.materials if m and m.node_tree}
    for m in mats:
        remember(m)
        kinds = [n.type for n in m.node_tree.nodes]
        if m.name != "web_default" and "BSDF_PRINCIPLED" not in kinds:
            warn(f"material '{m.name}' has no Principled BSDF at the top level of its tree: baked as " + ("its emission colour" if "EMISSION" in kinds else "plain grey"))
        elif kinds.count("BSDF_PRINCIPLED") > 1 or "MIX_SHADER" in kinds or "ADD_SHADER" in kinds:
            warn(f"material '{m.name}' mixes shaders: only the first Principled BSDF's colour, roughness and metallic are baked")
        b_ = bsdf_of(m.node_tree)
        if b_ is not None and m.name not in HOT_OF:
            for sock in ("Emission Strength", "Transmission Weight"):
                if sock in b_.inputs and (b_.inputs[sock].is_linked or b_.inputs[sock].default_value > 0.01):
                    warn(f"material '{m.name}' uses {sock.split()[0].lower()}: not carried over (list it under 'emissive' if the page should light it)")
    margin = max(6, px // 256)
    images = {}
    for kind, space in (("basecolor", "sRGB"), ("orm", "Non-Color")):
        im = bpy.data.images.new(f"{g}_{kind}", px, px, alpha=False); im.colorspace_settings.name = space
        for m in mats:
            rewire(m, im, kind)
        select_only(objs); t = time.time()
        bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True, target="IMAGE_TEXTURES")
        log("baked", g, kind, px, "%.1fs" % (time.time() - t))
        images[kind] = im
    if NORMALS:   # the source's bump and bevel-node normals, tangent space
        ni = bpy.data.images.new(g + "_normal", px, px, alpha=False); ni.colorspace_settings.name = "Non-Color"
        ni.generated_color = (0.5, 0.5, 1.0, 1.0)
        for m in mats:
            m.node_tree.nodes["__bake_tex"].image = ni; surface_restore(m)
        select_only(objs); t = time.time()
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=margin, use_clear=False, target="IMAGE_TEXTURES")
        log("baked", g, "normal", px, "%.1fs" % (time.time() - t))
        images["normal"] = ni
    ext = "png" if NORMALS else "jpg"
    for kind, im in images.items():
        path = os.path.join(TEX, f"{g}_{kind}.{ext}")
        save_img(im, path, "PNG" if ext == "png" else "JPEG")
        tex_files[f"{g}_{kind}"] = path
    groups[g] = [sec, objs, px, images]
for objs_ in copies.values():
    for o in objs_:
        for u in [u for u in o.data.uv_layers if u.name != "atlas"]:
            o.data.uv_layers.remove(u)
        if o.data.uv_layers.get("atlas"):
            o.data.uv_layers["atlas"].active = True; o.data.uv_layers["atlas"].active_render = True

# ----------------------------------------------------------------------------- ambient occlusion into vertex colours (COLOR_0), whole model present
world = scene.world or bpy.data.worlds.new("w"); scene.world = world
world.light_settings.distance = float(CFG.get("ao_distance", SIZE * 0.05))
allobjs = [o for objs in copies.values() for o in objs]
for o in allobjs:
    for a in list(o.data.color_attributes):
        o.data.color_attributes.remove(a)
    ca = o.data.color_attributes.new("AO", "BYTE_COLOR", "CORNER")
    o.data.color_attributes.active_color = ca
    o.data.attributes.default_color_name = "AO"
    o.data.attributes.active_color_name = "AO"
scene.cycles.samples = 64
select_only(allobjs)
t = time.time()
bpy.ops.object.bake(type="AO", target="VERTEX_COLORS", use_clear=True)
log("ambient occlusion baked into vertex colours %.1fs" % (time.time() - t))
for o in allobjs:   # lift it: shadows stay, nothing goes black
    a = o.data.color_attributes["AO"]
    buf = np.empty(len(a.data) * 4, np.float32); a.data.foreach_get("color", buf); buf = buf.reshape(-1, 4)
    v = 0.28 + 0.72 * buf[:, 0]; buf[:, 0] = buf[:, 1] = buf[:, 2] = v; buf[:, 3] = 1
    a.data.foreach_set("color", buf.ravel())


# ----------------------------------------------------------------------------- final materials: plain metal/roughness, what a browser understands
def make_mat(name, images, glow=None):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexImage"); tc.image = images["basecolor"]
    to = nt.nodes.new("ShaderNodeTexImage"); to.image = images["orm"]
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    va = nt.nodes.new("ShaderNodeVertexColor"); va.layer_name = "AO"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1.0
    nt.links.new(tc.outputs["Color"], mx.inputs[6]); nt.links.new(va.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    nt.links.new(to.outputs["Color"], sp.inputs["Color"])
    nt.links.new(sp.outputs["Green"], b.inputs["Roughness"]); nt.links.new(sp.outputs["Blue"], b.inputs["Metallic"])
    if images.get("normal") is not None:
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = images["normal"]
        nm_ = nt.nodes.new("ShaderNodeNormalMap"); nm_.space = "TANGENT"
        nt.links.new(tn.outputs["Color"], nm_.inputs["Color"]); nt.links.new(nm_.outputs["Normal"], b.inputs["Normal"])
    if glow:
        b.inputs["Emission Color"].default_value = (glow[0], glow[1], glow[2], 1.0)
        b.inputs["Emission Strength"].default_value = 1.0
    nt.links.new(b.outputs["BSDF"], o.inputs["Surface"])
    m.use_backface_culling = False
    return m


final_mats = {}
for g, (sec, objs, px, images) in groups.items():
    gm = make_mat(g, images)
    final_mats[g] = gm.name
    for o in objs:
        old = list(o.data.materials)
        mi = np.empty(len(o.data.polygons), np.int32); o.data.polygons.foreach_get("material_index", mi)   # before clear(): it resets indices
        o.data.materials.clear(); o.data.materials.append(gm)
        new_index = np.zeros(len(o.data.polygons), np.int32)
        for hot_name in sorted({HOT_OF[m.name] for m in old if m and m.name in HOT_OF}):
            # one glowing material per bake group that needs it (each group has its own textures)
            name = hot_name if hot_name not in final_mats else f"{hot_name}__{g}"
            hm = make_mat(name, images, glow=EMISSIVE[hot_name].get("color", [1.0, 0.5, 0.2]))
            final_mats[name] = hm.name
            o.data.materials.append(hm)
            idx = [i for i, m in enumerate(old) if m and HOT_OF.get(m.name) == hot_name]
            new_index[np.isin(mi, idx)] = len(o.data.materials) - 1
        o.data.polygons.foreach_set("material_index", new_index)

# ----------------------------------------------------------------------------- hierarchy in the GLB's own space: root -> one node per section -> one mesh
root = bpy.data.objects.new(ROOT, None); keep.objects.link(root)
for objs in copies.values():
    for o in objs:
        o.matrix_world = ORIGIN_INV @ o.matrix_world


def join(objs, name):
    if len(objs) > 1:
        select_only(objs)
        with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
            bpy.ops.object.join()
    j = objs[0]; j.name = name; j.data.name = name
    j.data.transform(j.matrix_world); j.matrix_world = Matrix.Identity(4)     # geometry is in the root's space: the page moves the section node
    for k in ("src", "sec", "group"):          # working notes, not for the file
        if k in j:
            del j[k]
    return j


for i, (sec, objs) in enumerate(copies.items()):
    e = bpy.data.objects.new(sec, None); keep.objects.link(e); e.parent = root
    e["order"] = i; e["parts"] = stats["sections"][sec]["source_objects"]
    if objs:
        j = join(objs, sec + "_mesh"); j.parent = e

for o in [o for o in keep.objects if o.type == "MESH"]:          # the bake helpers stay out of the file that ships
    for name in ("objco", "objno", "objrand", "objgen"):
        at = o.data.attributes.get(name)
        if at:
            o.data.attributes.remove(at)
stats["materials"] = final_mats
stats["normals"] = NORMALS
stats["warnings"] = WARNINGS
stats["textures"] = {k: os.path.relpath(v, BASE) for k, v in tex_files.items()}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, TAG + "_web.blend"), check_existing=False)

# ----------------------------------------------------------------------------- export
outp = os.path.join(WORK, TAG + "_raw.glb")
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    if o is not None:
        o.select_set(False)


def sel_tree(o):
    o.select_set(True)
    for c in o.children:
        sel_tree(c)


sel_tree(root)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.data.validate(clean_customdata=False)
props = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
kw = dict(filepath=outp, export_format="GLB", use_selection=True, export_extras=True, export_yup=True, export_apply=False,
          export_image_format=("AUTO" if NORMALS else "JPEG"), export_jpeg_quality=88, export_vertex_color="ACTIVE", export_all_vertex_colors=False,
          export_normals=True, export_tangents=NORMALS, export_texcoords=True, export_materials="EXPORT", export_animations=False,
          export_morph=False, export_lights=False, export_cameras=False, export_attributes=True)      # export_attributes: carries _PARTCOLOR
kw = {k: v for k, v in kw.items() if k in props or k == "filepath"}
bpy.ops.export_scene.gltf(**kw)
stats["raw_glb"] = os.path.relpath(outp, BASE); stats["raw_bytes"] = os.path.getsize(outp)
stats["total_tris"] = sum(s["final_tris"] for s in stats["sections"].values())
stats["source_tris"] = sum(s["source_tris"] for s in stats["sections"].values())
json.dump(stats, open(os.path.join(WORK, TAG + "_stats.json"), "w"), indent=1)
log("exported", outp, stats["raw_bytes"], "bytes;", stats["source_tris"], "->", stats["total_tris"], "triangles")
