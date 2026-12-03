"""First arithmetic on parts.json, before anything is built. Plain Python, no Blender.

  python tools/envelope_check.py [parts.json]

For every pair of sections: do their envelopes share space? For every "attaches_to": do the two envelopes meet
(gap no larger than the tolerance)? It also lists every section with no envelope, no attachment or no items.

An envelope is {"min": [x, y, z], "max": [x, y, z]} in root space, with optional "r_min" / "r_max" (radius from the
main axis) for parts that sit round an axis, such as a shell round a core. Two envelopes share space only if their
boxes overlap AND their radius ranges overlap.

This is the coarse pass. It cannot see inside an envelope: the parts inspector still has to work each item's own
numbers (does this flange clear that pipe, does this elbow have room to bend). A shared envelope here is a place
to look, not always a fault: sections that nest on purpose will show up.
"""
import json
import os
import sys

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "parts.json")
P = json.load(open(path, encoding="utf-8"))
tol = float(P.get("tolerance", 0.002))
parts = P.get("parts", {})


def box_gap(a, b):
    """Largest per-axis separation between two boxes: negative means they overlap by that much on every axis."""
    return max(max(a["min"][i] - b["max"][i], b["min"][i] - a["max"][i]) for i in range(3))


def radial_gap(a, b):
    a0, a1 = a.get("r_min", 0.0), a.get("r_max", float("inf"))
    b0, b1 = b.get("r_min", 0.0), b.get("r_max", float("inf"))
    return max(a0 - b1, b0 - a1)


def gap(a, b):
    return max(box_gap(a, b), radial_gap(a, b))


problems = 0
names = sorted(parts)
for n in names:
    s = parts[n]
    env = s.get("envelope")
    if not env or "min" not in env or "max" not in env:
        print(f"[envelope] {n}: NO ENVELOPE"); problems += 1
        continue
    if any(env["min"][i] >= env["max"][i] for i in range(3)):
        print(f"[envelope] {n}: envelope has no size on some axis: {env}"); problems += 1
    if not s.get("items"):
        print(f"[envelope] {n}: no items listed")
    if not s.get("attaches_to"):
        print(f"[envelope] {n}: attaches to nothing (fine for the one part that stands on the floor)")

have = [n for n in names if parts[n].get("envelope", {}).get("min")]
print("=== envelopes that share space ===")
shared = 0
for i, a in enumerate(have):
    for b in have[i + 1:]:
        g = gap(parts[a]["envelope"], parts[b]["envelope"])
        if g < -tol:
            shared += 1
            print(f"[envelope] {a} x {b}: share space, {-g:.4f} m deep at the tightest axis. Check their items against each other.")
if not shared:
    print("[envelope] none")

print("=== attachments ===")
for a in names:
    att = parts[a].get("attaches_to") or []
    for b in ([att] if isinstance(att, str) else att):
        b = b.split(":")[0].strip()
        if b not in parts:
            print(f"[envelope] {a} -> {b}: no such section"); problems += 1
            continue
        if a not in have or b not in have:
            continue
        g = gap(parts[a]["envelope"], parts[b]["envelope"])
        if g > tol:
            print(f"[envelope] {a} -> {b}: envelopes are {g:.4f} m apart: nothing can touch. FIX"); problems += 1
        else:
            print(f"[envelope] {a} -> {b}: envelopes meet ({'touching' if g > -tol else 'overlapping'})")
print(f"[envelope] {len(names)} sections, {shared} pairs sharing space, {problems} problems that must be fixed")
sys.exit(1 if problems else 0)
