"""Measure a Blender model section by section before deciding what to cut. Read-only.

  blender -b SOURCE.blend --factory-startup -P measure_sections.py -- [out.json] [--top 8]

A section is a collection. For each one it prints triangles (modifiers applied), objects, materials, and the heaviest
objects; then the materials (procedural or image-based) and anything that will not export as it is: drivers,
constraints, hooks, armatures, simulations. Start here: the budget for the web model is set per section from these
numbers, and the heaviest objects are where the triangles are hiding (it is usually bolts, not the big shapes).
"""
import json
import sys
from collections import Counter

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = next((a for a in argv if a.endswith(".json")), "")
top = int(argv[argv.index("--top") + 1]) if "--top" in argv else 8
dg = bpy.context.evaluated_depsgraph_get()


def tris(ob):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    t = sum(len(p.vertices) - 2 for p in me.polygons)
    ev.to_mesh_clear()
    return t


report = {"file": bpy.data.filepath, "blender": bpy.app.version_string, "sections": {}, "materials": {}, "will_not_export_as_is": []}
total = 0
print(f"[web] {bpy.data.filepath}")
for col in sorted(bpy.data.collections, key=lambda c: c.name):
    meshes = [o for o in col.objects if o.type == "MESH" and not o.hide_render]
    if not meshes:
        continue
    rows = sorted(((tris(o), o.name) for o in meshes), reverse=True)
    t = sum(r[0] for r in rows)
    total += t
    mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
    report["sections"][col.name] = {"triangles": t, "objects": len(meshes), "materials": mats, "heaviest": [{"object": n, "triangles": k} for k, n in rows[:top]]}
    print(f"[web] {col.name}: {t:,} triangles, {len(meshes)} objects, {len(mats)} materials")
    for k, n in rows[:top]:
        print(f"[web]     {k:>10,}  {n}")
    for o in col.objects:
        why = []
        if o.animation_data and o.animation_data.drivers:
            why.append(f"{len(o.animation_data.drivers)} drivers")
        if o.constraints:
            why.append("constraints: " + ",".join(sorted({c.type for c in o.constraints})))
        hard = [m.type for m in o.modifiers if m.type in ("HOOK", "ARMATURE", "CLOTH", "SOFT_BODY", "FLUID", "NODES", "PARTICLE_SYSTEM")]
        if hard:
            why.append("modifiers: " + ",".join(hard))
        if why:
            report["will_not_export_as_is"].append({"object": o.name, "section": col.name, "why": why})
for m in bpy.data.materials:
    if m.node_tree is None or not m.users:
        continue
    kinds = Counter(n.type for n in m.node_tree.nodes)
    images = [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    procedural = any(k.startswith("TEX_") and k != "TEX_IMAGE" for k in kinds) or "AMBIENT_OCCLUSION" in kinds or "BEVEL" in kinds
    report["materials"][m.name] = {"users": m.users, "procedural": procedural, "images": images, "has_principled": "BSDF_PRINCIPLED" in kinds}
n_proc = sum(1 for v in report["materials"].values() if v["procedural"])
report["total_triangles"] = total
print(f"[web] total: {total:,} triangles in {len(report['sections'])} sections; materials: {len(report['materials'])} ({n_proc} procedural: a browser cannot run these, they must be baked)")
if report["will_not_export_as_is"]:
    print(f"[web] {len(report['will_not_export_as_is'])} objects are moved by drivers, constraints or special modifiers: decide what happens to each (pose baked in, or rebuilt in the browser)")
if out:
    json.dump(report, open(out, "w"), indent=1)
    print("[web] wrote", out)
