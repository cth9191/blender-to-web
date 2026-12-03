"""What will the render cost? Run this BEFORE renting anything.

  python farm/estimate.py --frames 528 --seconds 75 --boxes 8 --rate 98 [--startup 150] [--mix 120:25,408:75]

--seconds   seconds per frame, timed on ONE frame at final quality (python tools/bl.py ... --quality final --frames N).
            Time the most expensive kind of frame, not the cheapest: the bill follows the slow ones.
--mix       instead of --seconds when frames differ a lot: count:seconds pairs, e.g. 120 cold frames at 25 s and
            408 lit frames at 75 s
--rate      what one box costs per hour, in whatever the provider charges (credits, dollars)
--startup   seconds each box spends before its first frame is done: boot, download, scene build, kernel compile
            (measured on one rented GPU box: about 47 s scene build plus 89 s first frame)

Prints the wall-clock time and the cost with a 25% margin. If the cost is over what the owner agreed to, stop and ask.
"""
import argparse

ap = argparse.ArgumentParser()
ap.add_argument("--frames", type=int, default=0)
ap.add_argument("--seconds", type=float, default=0)
ap.add_argument("--mix", default="")
ap.add_argument("--boxes", type=int, required=True)
ap.add_argument("--rate", type=float, required=True)
ap.add_argument("--startup", type=float, default=150)
a = ap.parse_args()

if a.mix:
    pairs = [(int(c), float(s)) for c, s in (p.split(":") for p in a.mix.split(","))]
    frames, work = sum(c for c, _ in pairs), sum(c * s for c, s in pairs)
else:
    frames, work = a.frames, a.frames * a.seconds
per_box = work / a.boxes + a.startup
box_hours = a.boxes * per_box / 3600
cost = box_hours * a.rate
print(f"{frames} frames, {work / 3600:.2f} GPU-hours of rendering")
print(f"{a.boxes} boxes: about {per_box / 60:.0f} minutes each, {box_hours:.2f} box-hours")
print(f"cost at {a.rate:g} per box-hour: about {cost:.0f}; allow {cost * 1.25:.0f} (25% margin for slow frames and a dead box)")
print(f"on one machine at the same speed: about {work / 3600:.1f} hours")
