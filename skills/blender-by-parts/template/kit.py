"""The kit: the shared rules every part builds with. Builders read this docstring first and never edit the file.

Spaces
  Root space:  the object's own space. Units are metres, real size. Every part of the object is built in root space
               and then handed to kit.adopt(objs), which parents it to the root empty (named parts.json "root").
               The root sits at (0, 0, parts.json "origin_height") above the floor.
  World space: the floor is z = 0. Stands, sets, lights and cameras (parts 80-99) are built in world space.
  Main axis:   parts.json "axis" ("Z" by default). lathe, ring, radial, polar and at_angle all work round it.
               Angle 0 points along +X for a Z axis (+Z for an X or Y axis); positive angles turn toward +Y
               (toward +X for a Y axis). kit.polar(a, r, deg) gives the point, so nobody has to guess.

Numbers come from parts.json (kit.P). Timing comes from shot.json (kit.SHOT) when there is one: frame f is time
(f - 1) / FPS seconds.

What is here
  shapes     lathe, ring, cyl, box, mesh, pipe          (all return a mesh object, in its own space)
  placing    adopt, radial, at_angle, polar, bevel, join
  materials  mat(key) from LIBRARY, worn_metal(name, ...) for your own
  measuring  extent, tris, report(part)                 (end every build(ctx) with report)
  scene      new_scene, use_gpu, setup_render, studio, view_camera, render_frames   (build.py calls these)
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    path = os.path.join(HERE, name)
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}


P = _load("parts.json")
SHOT = _load("shot.json")
FPS = int(SHOT.get("fps", 24))
NF = int(SHOT.get("frames", 48))
W, H = int(SHOT.get("width", 1920)), int(SHOT.get("height", 1080))
TAU = math.tau
AXIS = str(P.get("axis", "Z")).upper()
_U = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}[AXIS]            # along the axis
_E0 = {"X": Vector((0, 0, 1)), "Y": Vector((0, 0, 1)), "Z": Vector((1, 0, 0))}[AXIS]           # angle 0
_E90 = {"X": Vector((0, 1, 0)), "Y": Vector((1, 0, 0)), "Z": Vector((0, 1, 0))}[AXIS]          # angle 90
_SIGN = -1.0 if AXIS == "X" else 1.0     # which way a Blender rotation about the axis must turn to match polar()


# ---------- time ----------
def frame_of(t):
    return int(round(t * FPS)) + 1


def time_of(frame):
    return (frame - 1) / FPS


def curve(name, frame):
    """Value of a shot.json curve at a frame. Curves are [[seconds, value], ...]; smooth between keys, held outside."""
    keys = SHOT["curves"][name]
    t = time_of(frame)
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            u = u * u * (3 - 2 * u)
            return v0 + (v1 - v0) * u
    return keys[-1][1]


def key_each_frame(setter, targets, frames=None):
    """Calls setter(frame) for every frame, then keys the listed (datablock, data_path) pairs. Keeps every frame a
    function of the frame number alone, so any frame renders the same on any machine."""
    for f in (frames or range(1, NF + 1)):
        setter(f)
        for block, path in targets:
            block.keyframe_insert(path, frame=f)


# ---------- colour ----------
def srgb(hex_colour, alpha=1.0):
    h = hex_colour.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (lin[0], lin[1], lin[2], alpha)


# ---------- collections and the root ----------
def col(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def root():
    name = P.get("root", "ROOT")
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_size = 0.1
        ob.location = (0.0, 0.0, float(P.get("origin_height", 0.0)))
        bpy.context.scene.collection.objects.link(ob)
    return ob


def adopt(objs, parent=None):
    """Parent root-space objects to the root (or to another root-space parent, such as a moving assembly's pivot)."""
    parent = parent or root()
    for ob in ([objs] if isinstance(objs, bpy.types.Object) else objs):
        if ob.parent is None:
            ob.parent = parent
    return objs


# ---------- mesh builders (all in the object's own space; move with obj.location / rotation) ----------
def _finish(name, bm, collection, material, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
        try:
            mesh.set_sharp_from_angle(angle=math.radians(35))
        except Exception:
            pass
    ob = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if material is not None:
        mesh.materials.append(material)
    return ob


def polar(a, r, deg):
    """Root-space point at position a along the main axis, radius r from it, angle deg (see the docstring)."""
    t = math.radians(deg)
    return _U * a + (_E0 * math.cos(t) + _E90 * math.sin(t)) * r


def lathe(name, profile, collection=None, material=None, seg=64, closed=False, sweep=360.0, start=0.0):
    """Surface of revolution about the main axis. profile = [(a, r), ...]: position along the axis, radius.
    closed=True joins the last point to the first (a solid ring section). sweep < 360 makes a partial shell
    starting at `start` degrees; its two cut ends are left OPEN (cap them with kit.mesh if they will be seen)."""
    bm = bmesh.new()
    full = abs(sweep - 360.0) < 1e-6
    n = seg if full else seg + 1
    rings = []
    for a, r in profile:
        if r <= 1e-9:
            rings.append([bm.verts.new(_U * a)])
            continue
        rings.append([bm.verts.new(polar(a, r, start + sweep * i / seg)) for i in range(n)])
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else [])
    for a, b in pairs:
        for i in range(seg):
            j = (i + 1) % n if full else i + 1
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    return _finish(name, bm, collection, material)


def ring(name, a0, a1, r_in, r_out, collection=None, material=None, seg=64):
    """A solid ring (flange, band, hoop, washer) between a0 and a1 along the main axis."""
    return lathe(name, [(a0, r_in), (a0, r_out), (a1, r_out), (a1, r_in)], collection, material, seg, closed=True)


def cyl(name, r, length, collection=None, material=None, seg=32, axis=None, caps=True, r2=None):
    """A cylinder (or a cone if r2 is given) from the origin along +axis (default: the main axis).
    Place it with obj.location / rotation_euler."""
    axis = (axis or AXIS).upper()
    bm = bmesh.new()
    r2 = r if r2 is None else r2
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r, radius2=r2, depth=length)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, length / 2))
    if axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    elif axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi / 2, 3, "X"))
    return _finish(name, bm, collection, material)


def box(name, size, collection=None, material=None, loc=(0, 0, 0)):
    """A box of size (sx, sy, sz) centred on loc."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size)
    ob = _finish(name, bm, collection, material, smooth=False)
    ob.location = loc
    return ob


def mesh(name, verts, faces, collection=None, material=None, smooth=False):
    """A mesh from raw vertices and faces."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    return _finish(name, bm, collection, material, smooth)


def pipe(name, points, radius, collection=None, material=None, seg=12, smooth=True, cyclic=False):
    """A round tube through the points (hoses, cables, rods, rails). smooth=True curves through them; False gives
    straight runs. One radius only: for a tube that changes radius, sweep your own rings in your part."""
    cu = bpy.data.curves.new(name + "_path", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = max(1, seg // 4 - 1)
    cu.use_fill_caps = True
    cu.resolution_u = 12 if smooth else 1
    sp = cu.splines.new("BEZIER" if smooth else "POLY")
    pts = [Vector(p) for p in points]
    if smooth:
        sp.bezier_points.add(len(pts) - 1)
        for bp, p in zip(sp.bezier_points, pts):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp.points.add(len(pts) - 1)
        for sp_p, p in zip(sp.points, pts):
            sp_p.co = (p.x, p.y, p.z, 1.0)
    sp.use_cyclic_u = cyclic
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    me.name = name
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    if material is not None:
        me.materials.append(material)
    return ob


def _turn(deg):
    return Matrix.Rotation(_SIGN * math.radians(deg), 4, AXIS)


def radial(ob, count, phase=0.0, include_first=True):
    """Copies a root-space object round the main axis: `count` copies at 360/count steps, sharing one mesh.
    Copy i sits at +360 * i / count degrees in polar()'s sense, plus `phase`. The original becomes copy 0.
    Returns all of them. Children of `ob` are not copied: join first, or copy each."""
    out = [ob] if include_first else []
    base = ob.matrix_basis.copy()
    for i in range(1, count):
        dup = bpy.data.objects.new(f"{ob.name}.{i:02d}", ob.data)
        dup.matrix_basis = _turn(phase + 360.0 * i / count) @ base
        for c in (ob.users_collection or [bpy.context.scene.collection]):
            c.objects.link(dup)
        for m in ob.modifiers:
            if m.type == "BEVEL":
                bevel(dup, m.width, m.segments)
        out.append(dup)
    if phase:
        ob.matrix_basis = _turn(phase) @ base
    return out


def at_angle(ob, deg):
    """Turns a root-space object round the main axis by deg, in polar()'s sense."""
    ob.matrix_basis = _turn(deg) @ ob.matrix_basis
    return ob


def bevel(ob, width=0.002, segments=2):
    """A bevel on hard edges, so they catch light. Use on anything with sharp edges the camera gets near."""
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = width, segments, "ANGLE", math.radians(40)
    try:
        m.harden_normals = True
    except Exception:
        pass
    return ob


def join(objs, name):
    """Joins objects into one mesh object (keeps materials, applies modifiers). Use it to keep the object count sane
    for small repeated details: forty loose bolts become one object."""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    bm = bmesh.new()
    mats = []
    for ob in objs:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.transform(ob.matrix_basis)
        remap = []
        for mt in me.materials:
            if mt not in mats:
                mats.append(mt)
            remap.append(mats.index(mt))
        start = len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[start:]:
            f.material_index = remap[f.material_index] if remap else 0
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for mt in mats:
        out.materials.append(mt)
    new = bpy.data.objects.new(name, out)
    for c in (objs[0].users_collection or [bpy.context.scene.collection]):
        c.objects.link(new)
    parent = objs[0].parent
    for ob in objs:
        bpy.data.objects.remove(ob)
    new.parent = parent
    return new


# ---------- materials ----------
def _bsdf(mat):
    if mat.node_tree is None:          # Blender 4.x: a new material has no node tree until asked
        mat.use_nodes = True
    tree = mat.node_tree
    bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None) or tree.nodes.new("ShaderNodeOutputMaterial")
    if bsdf is None:
        bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
        tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return tree, bsdf, out


def worn_metal(name, base="#3a3d40", rough=0.45, metallic=1.0, wear="#9a9b98", wear_amount=0.5, grime=0.6,
               tint=None, tint_amount=0.0, scale=18.0, edge=0.004, crevice=0.04, emission=None, emission_strength=0.0):
    """A procedural used surface: colour and roughness variation, bright worn edges, dark grime in crevices.
    tint adds a second colour in soft patches (heat tint near a flame, sun fade, oil). metallic=0 gives paint,
    rubber or plastic. scale, edge and crevice are in metres and suit an object about 1 to 3 m across: for a
    watch-size object multiply scale by about 50 and divide edge and crevice by the same.
    Anything thinner than about `edge` is all edge to this shader and comes out the wear colour: for thin plates,
    painted lines and lettering-size detail pass wear_amount=0 or a smaller edge."""
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    tree, bsdf, _ = _bsdf(mat)
    N, L = tree.nodes, tree.links
    tex = N.new("ShaderNodeTexCoord")
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    L.new(tex.outputs["Object"], noise.inputs["Vector"])
    big = N.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = scale * 0.12
    big.inputs["Detail"].default_value = 3.0
    L.new(tex.outputs["Object"], big.inputs["Vector"])
    # base colour: dark/light variation
    ramp = N.new("ShaderNodeValToRGB")
    b = srgb(base)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.3, (b[0] * 0.55, b[1] * 0.55, b[2] * 0.55, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.75, (b[0] * 1.25, b[1] * 1.25, b[2] * 1.25, 1)
    L.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    colour = ramp.outputs["Color"]
    if tint and tint_amount > 0:
        mix_t = N.new("ShaderNodeMixRGB")
        mix_t.blend_type = "MIX"
        mix_t.inputs["Color2"].default_value = srgb(tint)
        tr = N.new("ShaderNodeValToRGB")
        tr.color_ramp.elements[0].position, tr.color_ramp.elements[1].position = 0.42, 0.68
        L.new(big.outputs["Fac"], tr.inputs["Fac"])
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = tint_amount
        L.new(tr.outputs["Color"], mul.inputs[0])
        L.new(mul.outputs[0], mix_t.inputs["Fac"])
        L.new(colour, mix_t.inputs["Color1"])
        colour = mix_t.outputs["Color"]
    # grime in crevices
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = crevice
    ao.samples = 4
    g = N.new("ShaderNodeMixRGB")
    g.blend_type = "MULTIPLY"
    g.inputs["Fac"].default_value = grime
    L.new(colour, g.inputs["Color1"])
    L.new(ao.outputs["Color"], g.inputs["Color2"])
    colour = g.outputs["Color"]
    # worn edges: where a rounded normal differs from the real one there is an edge (works on coarse meshes too)
    geo = N.new("ShaderNodeNewGeometry")
    bev = N.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = edge
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(bev.outputs["Normal"], dot.inputs[0])
    L.new(geo.outputs["Normal"], dot.inputs[1])
    er = N.new("ShaderNodeMapRange")
    er.inputs["From Min"].default_value, er.inputs["From Max"].default_value = 0.995, 0.93
    er.inputs["To Min"].default_value, er.inputs["To Max"].default_value = 0.0, 1.0
    L.new(dot.outputs["Value"], er.inputs["Value"])
    em = N.new("ShaderNodeMath")
    em.operation = "MULTIPLY"
    L.new(er.outputs["Result"], em.inputs[0])
    L.new(noise.outputs["Fac"], em.inputs[1])
    ea = N.new("ShaderNodeMath")
    ea.operation = "MULTIPLY"
    ea.inputs[1].default_value = wear_amount * 2.0
    ea.use_clamp = True
    L.new(em.outputs[0], ea.inputs[0])
    w = N.new("ShaderNodeMixRGB")
    w.inputs["Color2"].default_value = srgb(wear)
    L.new(ea.outputs[0], w.inputs["Fac"])
    L.new(colour, w.inputs["Color1"])
    L.new(w.outputs["Color"], bsdf.inputs["Base Color"])
    # roughness variation
    rr = N.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = max(0.05, rough - 0.18), min(1.0, rough + 0.22)
    L.new(big.outputs["Fac"], rr.inputs["Value"])
    L.new(rr.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = metallic
    # fine bump
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = edge * 0.5
    L.new(noise.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = srgb(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


LIBRARY = {
    # key: worn_metal arguments. A part may add its own with worn_metal("NN_name", ...), prefixed with its part number.
    # A project may add or replace entries in parts.json under "materials".
    "gunmetal": dict(base="#34373a", rough=0.5, wear="#8c8d8a", wear_amount=0.5, grime=0.7),
    "steel_dark": dict(base="#26282a", rough=0.6, wear="#77787a", wear_amount=0.35, grime=0.8),
    "steel_bare": dict(base="#8b8d8f", rough=0.32, wear="#c9cac8", wear_amount=0.3, grime=0.5),
    "paint_dark": dict(base="#1f2428", rough=0.62, metallic=0.2, wear="#8f9092", wear_amount=0.7, grime=0.8),
    "heat_tinted": dict(base="#5a5148", rough=0.38, wear="#a89f93", wear_amount=0.3, grime=0.5, tint="#5b3f86", tint_amount=0.55),
    "scorched": dict(base="#3a2e27", rough=0.55, wear="#8a7566", wear_amount=0.3, grime=0.7, tint="#1f3f6e", tint_amount=0.4),
    "brass": dict(base="#8f6a2c", rough=0.35, wear="#d9b46a", wear_amount=0.5, grime=0.7),
    "chrome": dict(base="#b9bcc0", rough=0.12, wear="#e6e7e8", wear_amount=0.1, grime=0.3),
    "rubber": dict(base="#151617", rough=0.8, metallic=0.0, wear="#3a3b3c", wear_amount=0.2, grime=0.5),
    "braid": dict(base="#5d6063", rough=0.42, wear="#b0b2b3", wear_amount=0.6, grime=0.8, scale=140.0),
    "hazard_yellow": dict(base="#b8860b", rough=0.6, metallic=0.0, wear="#3a3a3a", wear_amount=0.8, grime=0.8),
    "clay": dict(base="#8a8a8a", rough=0.8, metallic=0.0, wear="#8a8a8a", wear_amount=0.0, grime=0.5),
}
LIBRARY.update(P.get("materials", {}))


def mat(key):
    """A shared material from LIBRARY by key."""
    return worn_metal("kit_" + key, **LIBRARY[key])


# ---------- measuring ----------
def _eval_points(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    inv = root().matrix_world.inverted()
    for ob in objs:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            yield w, inv @ w
        ev.to_mesh_clear()


def extent(objs):
    """Root-space extent of objects: min and max corner, and the largest radius from the main axis."""
    lo, hi, r, n = [1e9] * 3, [-1e9] * 3, 0.0, 0
    for _, e in _eval_points(objs):
        for i in range(3):
            lo[i], hi[i] = min(lo[i], e[i]), max(hi[i], e[i])
        r = max(r, (e - _U * e.dot(_U)).length)
        n += 1
    if not n:
        return {"min": None, "max": None, "r_max": None, "verts": 0}
    return {"min": [round(x, 4) for x in lo], "max": [round(x, 4) for x in hi], "r_max": round(r, 4), "verts": n}


def tris(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    total = 0
    for ob in objs:
        if ob.type == "MESH":
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            total += sum(len(p.vertices) - 2 for p in me.polygons)
            ev.to_mesh_clear()
    return total


def tolerance():
    return float(P.get("tolerance", 0.002))


def envelope_misses(e, spec, tol=None):
    """Which sides of an envelope a measured extent breaks, as text. An envelope is
    {"min": [x, y, z], "max": [x, y, z]} in root space, with optional "r_max" (radius from the main axis)."""
    tol = tolerance() if tol is None else tol
    bad = []
    if not spec or e.get("min") is None:
        return bad
    for i, ax in enumerate("xyz"):
        if "min" in spec and e["min"][i] < spec["min"][i] - tol:
            bad.append(f"{ax} min {e['min'][i]:.4f} < {spec['min'][i]}")
        if "max" in spec and e["max"][i] > spec["max"][i] + tol:
            bad.append(f"{ax} max {e['max'][i]:.4f} > {spec['max'][i]}")
    if "r_max" in spec and e["r_max"] > spec["r_max"] + tol:
        bad.append(f"r_max {e['r_max']:.4f} > {spec['r_max']}")
    return bad


def report(collection_name):
    """Prints a part's measured extent beside its parts.json envelope. Call it at the end of build(ctx) and read
    what it prints: OUT means the part has left the space the parts file gave it."""
    c = bpy.data.collections.get(collection_name)
    objs = list(c.all_objects) if c else []
    e = extent(objs)
    e["objects"], e["tris"] = len(objs), tris(objs)
    spec = (P.get("parts", {}).get(collection_name) or {}).get("envelope")
    print(f"[report] {collection_name}: {json.dumps(e)}")
    if spec:
        bad = envelope_misses(e, spec)
        print(f"[report] {collection_name}: envelope {json.dumps(spec)} -> {'OK' if not bad else 'OUT: ' + '; '.join(bad)} (tolerance {tolerance()} m)")
    return e


def bounds():
    """Root-space box round the whole object: parts.json "bounds" if given, else the union of the part envelopes."""
    b = P.get("bounds")
    if b:
        return Vector(b["min"]), Vector(b["max"])
    lo, hi = [1e9] * 3, [-1e9] * 3
    for spec in P.get("parts", {}).values():
        env = spec.get("envelope") or {}
        if "min" in env and "max" in env:
            for i in range(3):
                lo[i], hi[i] = min(lo[i], env["min"][i]), max(hi[i], env["max"][i])
    if lo[0] > hi[0]:
        lo, hi = [-0.5, -0.5, 0.0], [0.5, 0.5, 1.0]
    return Vector(lo), Vector(hi)


# ---------- scene, render, preview ----------
def new_scene():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for block in list(coll):
            coll.remove(block)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W, H, 100
    scene.render.fps, scene.render.fps_base = FPS, 1.0
    scene.frame_start, scene.frame_end = 1, NF
    scene.unit_settings.system = "METRIC"
    return scene


def use_gpu(scene):
    """Cycles on the first GPU backend this machine has (NVIDIA OptiX or CUDA, AMD HIP, Intel oneAPI, Apple Metal),
    else the CPU. Returns the device names it will use."""
    scene.render.engine = "CYCLES"
    names = []
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                found = [d for d in prefs.devices if d.type == kind]
                if found:
                    for d in prefs.devices:
                        d.use = d.type == kind
                    names = [d.name for d in found]
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                continue
    except Exception:
        pass
    if not names:
        scene.cycles.device = "CPU"
    return names


QUALITY = {
    # name: (resolution %, samples, adaptive threshold). shot.json "quality" may add or replace entries.
    "draft": (50, 48, 0.1),      # half size: layout, light, colour
    "review": (100, 96, 0.05),   # full size, fast: judging detail and the round sheets
    "final": (100, 256, 0.02),   # delivery; time one frame before any long render
}
QUALITY.update({k: tuple(v) for k, v in SHOT.get("quality", {}).items()})


def setup_render(scene, quality="draft", view="AgX"):
    pct, samples, threshold = QUALITY[quality]
    scene.render.resolution_percentage = pct
    c = scene.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, threshold
    c.use_denoising = True
    for attr, val in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"), ("denoising_use_gpu", True)):
        try:
            setattr(c, attr, val)
        except Exception:
            pass
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces = 8, 3, 4, 8, 1
    c.sample_clamp_indirect = 10.0
    c.caustics_reflective = c.caustics_refractive = False
    c.use_animated_seed = True
    scene.render.use_persistent_data = True
    try:
        scene.view_settings.view_transform = view
    except Exception:
        pass
    try:
        scene.render.image_settings.media_type = "IMAGE"      # Blender 5.x
    except Exception:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False


def render_frames(scene, frames, out_dir, prefix="f"):
    import time
    os.makedirs(out_dir, exist_ok=True)
    done = []
    for f in frames:
        scene.frame_set(f)
        path = os.path.join(out_dir, f"{prefix}{f:04d}.png")
        scene.render.filepath = path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        done.append((f, path, round(time.time() - t0, 1)))
    return done


VIEWS = {
    # name: (direction the camera sits in from the object's centre, orthographic?, zoom: 1 = whole object)
    "front": ((0, -1, 0), True, 1.0),
    "back": ((0, 1, 0), True, 1.0),
    "side": ((1, 0, 0), True, 1.0),
    "top": ((0, 0, 1), True, 1.0),
    "q_front": ((0.9, -1.0, 0.45), False, 1.0),
    "q_back": ((-0.9, 1.0, 0.45), False, 1.0),
    "q_low": ((1.0, -0.8, -0.08), False, 1.0),
}
# a project adds its own close-ups in parts.json: "views": {"name": {"dir": [x, y, z], "ortho": false, "zoom": 2.5, "focus": [x, y, z]}}
_FOCUS = {}
for _name, _v in P.get("views", {}).items():
    VIEWS[_name] = (tuple(_v["dir"]), bool(_v.get("ortho", False)), float(_v.get("zoom", 1.0)))
    if "focus" in _v:
        _FOCUS[_name] = _v["focus"]


def _centre_and_size():
    lo, hi = bounds()
    centre = root().matrix_world @ ((lo + hi) / 2)
    return centre, max((hi - lo).length, 1e-3)


def studio(scene):
    """Neutral preview light, scaled to the object: for judging shape and materials, not the shot."""
    world = bpy.data.worlds.new("preview_world")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    tree = world.node_tree
    bg = next((n for n in tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = tree.nodes.new("ShaderNodeBackground")
        out = next((n for n in tree.nodes if n.type == "OUTPUT_WORLD"), None) or tree.nodes.new("ShaderNodeOutputWorld")
        tree.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.35, 0.36, 0.38, 1)
    bg.inputs["Strength"].default_value = 0.6
    centre, size = _centre_and_size()
    s = size / 3.0
    for name, off, power, width in (("key", (2.5, -4.0, 3.0), 1800, 4.0), ("fill", (-3.5, -2.0, 1.0), 500, 5.0),
                                    ("rim", (1.0, 4.0, 2.5), 1200, 3.0), ("top", (0.0, 0.0, 4.5), 700, 5.0)):
        li = bpy.data.lights.new("preview_" + name, "AREA")
        li.energy, li.size = power * s * s, width * s
        ob = bpy.data.objects.new("preview_" + name, li)
        ob.location = centre + Vector(off) * s
        ob.rotation_euler = (centre - ob.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(ob)


def view_camera(scene, view, focus=None, zoom=None):
    """Points a preview camera at the object for one of VIEWS. focus = root-space point to centre on."""
    direction, ortho, z = VIEWS[view]
    zoom = zoom or z
    centre, size = _centre_and_size()
    focus = focus or _FOCUS.get(view)
    if focus:
        centre = root().matrix_world @ Vector(focus)
    span = size * 1.12 / zoom
    cam = bpy.data.cameras.new("preview_" + view)
    ob = bpy.data.objects.new("preview_" + view, cam)
    scene.collection.objects.link(ob)
    d = Vector(direction).normalized()
    if ortho:
        cam.type, cam.ortho_scale = "ORTHO", span
        ob.location = centre + d * size * 6
    else:
        cam.lens = 70
        ob.location = centre + d * span / (2 * math.tan(math.atan(18 / 70)))
    if view == "top" or abs(d.z) > 0.999:
        ob.rotation_euler = Vector((0, 0, -1 if d.z > 0 else 1)).to_track_quat("-Z", "Y").to_euler()
    else:
        ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.clip_start, cam.clip_end = size * 0.01, size * 100
    scene.camera = ob
    return ob
