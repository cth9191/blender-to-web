"""Assembly check by numbers. Runs inside Blender straight after build.py:

  python tools/bl.py --log logs/assembly.log --extra tools/assembly_check.py -- --views none

Sections are the collections build.py made from parts/10..79 (one per file). It prints:

  [part]     each section's measured extent, triangles and objects, and whether it is inside its envelope
  [overlap]  every pair of sections whose meshes pass through each other, how many triangle pairs, and where
             (the busiest spots, rounded to 5% of the object's size) so a seat resting on a beam can be told from
             a pipe through a casing
  [attach]   every "attaches_to" in parts.json: do the two sections actually touch, and if not, the gap
  [float]    every object that touches no other object (nearest neighbour farther than the tolerance)
  [check]    the totals

Settings (environment variables):
  POSES="1.0,2.5"     also repeat the overlap table with the scene set to these times in seconds (for rigs)
  FLOATING=0          skip the floating-object pass (it is the slow one on a model of millions of triangles)
  MAX_PAIRS=12        how many spots to print per overlap

An overlap between two sections that attach to each other is normal (a bolt in its hole, a tube in its clamp).
An overlap between sections that do not attach, an open attachment, or a floating object is something to explain
or fix. The numbers are for the lead to read: this script does not decide a pass.
"""
import json
import os
from collections import Counter

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(os.path.join(HERE, "parts.json"), encoding="utf-8"))
TOL = float(P.get("tolerance", 0.002))
POSES = [float(x) for x in os.environ.get("POSES", "").split(",") if x.strip()]
FLOATING = os.environ.get("FLOATING", "1") != "0"
MAX_SPOTS = int(os.environ.get("MAX_PAIRS", "12"))
FPS = bpy.context.scene.render.fps
SECTIONS = sorted(c.name for c in bpy.data.collections if c.name[:2].isdigit() and 10 <= int(c.name[:2]) < 80)
ROOT = bpy.data.objects.get(P.get("root", "ROOT"))
INV = ROOT.matrix_world.inverted() if ROOT else None


def world_mesh(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = ev.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    tris = [tuple(lt.vertices) for lt in me.loop_triangles]
    ev.to_mesh_clear()
    return verts, tris


def gather():
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    objs = {}                      # name -> (section, verts, tris)
    for sec in SECTIONS:
        for ob in bpy.data.collections[sec].all_objects:
            if ob.type == "MESH" and not ob.hide_render:
                v, t = world_mesh(ob, dg)
                if t:
                    objs[ob.name] = (sec, v, t)
    return objs


def section_data(objs):
    data = {s: ([], []) for s in SECTIONS}
    for sec, v, t in objs.values():
        V, T = data[sec]
        base = len(V)
        V.extend(v)
        T.extend(tuple(base + i for i in tri) for tri in t)
    return data


def tree_of(v, t):
    return BVHTree.FromPolygons(v, t, epsilon=0.0)


def min_gap(va, tree_b, cap=20000):
    step = max(1, len(va) // cap)
    best = 1e9
    for p in va[::step]:
        hit = tree_b.find_nearest(p)
        if hit[0] is not None:
            best = min(best, hit[3])
    return best


def attached(a, b):
    for x, y in ((a, b), (b, a)):
        att = (P.get("parts", {}).get(x) or {}).get("attaches_to") or []
        if y in [s.split(":")[0].strip() for s in ([att] if isinstance(att, str) else att)]:
            return True
    return False


def overlap_table(data, tag=""):
    trees = {n: tree_of(v, t) for n, (v, t) in data.items() if t}
    size = max((Vector(P["bounds"]["max"]) - Vector(P["bounds"]["min"])).length, 1e-6) if P.get("bounds") else None
    if size is None:
        allv = [p for v, _ in data.values() for p in v]
        size = max((Vector((max(p.x for p in allv), max(p.y for p in allv), max(p.z for p in allv))) -
                    Vector((min(p.x for p in allv), min(p.y for p in allv), min(p.z for p in allv)))).length, 1e-6) if allv else 1.0
    q = size * 0.05
    unexpected = 0
    names = sorted(trees)
    found = False
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pairs = trees[a].overlap(trees[b])
            if not pairs:
                continue
            found = True
            va, ta = data[a]
            vb, tb = data[b]
            spots = Counter()
            for ia, ib in pairs:
                # the smaller triangle of the pair says where they meet (a long wall triangle's centre can be far away)
                pa, pb = [va[i] for i in ta[ia]], [vb[i] for i in tb[ib]]
                sa = max((pa[0] - pa[1]).length, (pa[1] - pa[2]).length, (pa[2] - pa[0]).length)
                sb = max((pb[0] - pb[1]).length, (pb[1] - pb[2]).length, (pb[2] - pb[0]).length)
                tri = pa if sa <= sb else pb
                c = (tri[0] + tri[1] + tri[2]) / 3
                spots[(round(c.x / q) * q, round(c.y / q) * q, round(c.z / q) * q)] += 1
            top = ", ".join(f"({x:.3f},{y:.3f},{z:.3f}) x{n}" for (x, y, z), n in spots.most_common(MAX_SPOTS))
            ok = attached(a, b)
            unexpected += 0 if ok else 1
            print(f"[overlap{tag}] {a} x {b}: {len(pairs)} triangle pairs in {len(spots)} places ({'they attach: expected' if ok else 'NOT attached in parts.json: explain or fix'}); most: {top}")
    if not found:
        print(f"[overlap{tag}] none")
    return trees, unexpected


print("=== sections ===")
objs = gather()
data = section_data(objs)
out_env = 0
for sec in SECTIONS:
    v, t = data[sec]
    if not v:
        print(f"[part] {sec}: EMPTY")
        continue
    lv = [INV @ p for p in v] if INV else v
    e = {"min": [round(min(p[i] for p in lv), 4) for i in range(3)], "max": [round(max(p[i] for p in lv), 4) for i in range(3)]}
    spec = (P.get("parts", {}).get(sec) or {}).get("envelope")
    bad = []
    for i, ax in enumerate("xyz"):
        if spec and "min" in spec and e["min"][i] < spec["min"][i] - TOL:
            bad.append(f"{ax} min {e['min'][i]} < {spec['min'][i]}")
        if spec and "max" in spec and e["max"][i] > spec["max"][i] + TOL:
            bad.append(f"{ax} max {e['max'][i]} > {spec['max'][i]}")
    out_env += 1 if bad else 0
    n_obj = sum(1 for s, _, _ in objs.values() if s == sec)
    print(f"[part] {sec}: min {e['min']} max {e['max']}  tris {len(t)}  objects {n_obj}  envelope " +
          ("none given" if not spec else "OK" if not bad else "OUT: " + "; ".join(bad)))

print("=== section against section ===")
trees, unexpected = overlap_table(data)

print("=== attachments ===")
open_att = 0
for a in SECTIONS:
    att = (P.get("parts", {}).get(a) or {}).get("attaches_to") or []
    for b in ([att] if isinstance(att, str) else att):
        b = b.split(":")[0].strip()
        if a not in trees or b not in trees:
            print(f"[attach] {a} -> {b}: one of them is not built"); open_att += 1
            continue
        if trees[a].overlap(trees[b]):
            print(f"[attach] {a} -> {b}: touching (meshes meet)")
            continue
        g = min(min_gap(data[a][0], trees[b]), min_gap(data[b][0], trees[a]))
        if g <= TOL:
            print(f"[attach] {a} -> {b}: touching (gap {g:.4f} m, inside the {TOL} m tolerance)")
        else:
            print(f"[attach] {a} -> {b}: OPEN, gap {g:.4f} m"); open_att += 1

floating = 0
if FLOATING:
    print("=== floating objects ===")
    names = sorted(objs)
    boxes, otrees = {}, {}
    for n in names:
        _, v, t = objs[n]
        boxes[n] = (Vector((min(p.x for p in v), min(p.y for p in v), min(p.z for p in v))) - Vector((TOL,) * 3),
                    Vector((max(p.x for p in v), max(p.y for p in v), max(p.z for p in v))) + Vector((TOL,) * 3))
    for n in names:
        sec, v, t = objs[n]
        lo, hi = boxes[n]
        near = [m for m in names if m != n and all(boxes[m][0][i] <= hi[i] and boxes[m][1][i] >= lo[i] for i in range(3))]
        touching = False
        best = 1e9
        for m in near:
            for k in (n, m):
                if k not in otrees:
                    otrees[k] = tree_of(objs[k][1], objs[k][2])
            if otrees[n].overlap(otrees[m]):
                touching = True
                break
            best = min(best, min_gap(v, otrees[m], cap=2000))
            if best <= TOL:
                touching = True
                break
        if not touching:
            floating += 1
            print(f"[float] {n} ({sec}): touches nothing; nearest other object " + (f"{best:.4f} m away" if best < 1e8 else "is not even close"))
    if not floating:
        print("[float] none")

scene = bpy.context.scene
for tsec in POSES:
    scene.frame_set(int(round(tsec * FPS)) + 1)
    bpy.context.view_layer.update()
    print(f"=== section against section at {tsec} s (frame {scene.frame_current}) ===")
    _, extra = overlap_table(section_data(gather()), tag=f"@{tsec}s")
    unexpected = max(unexpected, extra)

print(f"[check] sections {len(SECTIONS)}; outside envelope {out_env}; overlaps between unattached sections {unexpected}; open attachments {open_att}; floating objects {floating if FLOATING else 'not checked'}")
print("=== done ===")
