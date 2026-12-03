"""The stand-in: every section as one plain solid filling its envelope. Runs only when listed (--parts 05).

It exists so the look (camera, light, mood, timing) can be settled before anyone models detail:

  python tools/bl.py --log logs/look1.log -- --mode shot --parts 05,80,90 --frames 1,24,48 --quality draft --out renders/look1

A section with "r_max" in its envelope becomes a solid of revolution round the main axis (hollow if it has "r_min");
any other section becomes a box. It is replaced by the real parts; nobody should spend time on it. Never show the
stand-in to the owner as "how it looks": show them the first real part previews instead.
"""


def build(ctx):
    kit, P = ctx.kit, ctx.P
    c = ctx.col()
    grey = kit.worn_metal("05_standin", base="#2c2f33", rough=0.6, wear="#6f7173", wear_amount=0.3, grime=0.5)
    ax = "XYZ".index(kit.AXIS)
    made = []
    for name, spec in sorted(P.get("parts", {}).items()):
        env = spec.get("envelope") or {}
        if "min" not in env or "max" not in env or not (name[:2].isdigit() and 10 <= int(name[:2]) < 80):
            continue
        lo, hi = env["min"], env["max"]
        if "r_max" in env:
            r0, r1 = env.get("r_min", 0.0), env["r_max"]
            if r0 > 0:
                ob = kit.ring("standin_" + name, lo[ax], hi[ax], r0, r1, c, grey, seg=48)
            else:
                ob = kit.lathe("standin_" + name, [(lo[ax], 0.0), (lo[ax], r1), (hi[ax], r1), (hi[ax], 0.0)], c, grey, seg=48)
        else:
            size = [hi[i] - lo[i] for i in range(3)]
            ob = kit.box("standin_" + name, size, c, grey, loc=[(hi[i] + lo[i]) / 2 for i in range(3)])
        kit.bevel(ob, width=0.01 * max(hi[i] - lo[i] for i in range(3)))
        made.append(ob)
    kit.adopt(made)
    ctx.shared["standin"] = made
    kit.report(ctx.part)
