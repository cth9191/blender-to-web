"""30_head: collar, deck, amber lens, cage and cap. Numbers from parts.json -> parts -> 30_head.

The lens glows by the shot.json "lamp" curve when there is one, so every frame depends on the frame number alone."""
import math


def build(ctx):
    kit = ctx.kit
    c = ctx.col()
    items = {i["id"]: i for i in ctx.P["parts"][ctx.part]["items"]}
    gun, steel, paint = kit.mat("gunmetal"), kit.mat("steel_bare"), kit.mat("paint_dark")

    co = items["collar"]
    collar = kit.bevel(kit.lathe("30_collar", [(co["z"][0], 0.0), (co["z"][0], co["r"][1]), (co["z"][1], co["r"][1]), (co["z"][1], 0.0)], c, gun), 0.002)

    d = items["deck"]
    deck = kit.bevel(kit.lathe("30_deck", [(d["z"][0], 0.0), (d["z"][0], d["r"]), (d["z"][1], d["r"]), (d["z"][1], 0.0)], c, gun), 0.0015)

    le = items["lens"]
    z0, z1, r = le["z"][0], le["z"][1], le["r"]
    wall_top = z1 - 0.045
    prof = [(z0, 0.0), (z0, r), (wall_top, r)]
    for i in range(1, 9):                                   # the rounded top: a quarter ellipse to the axis
        a = math.radians(90 * i / 8)
        prof.append((wall_top + (z1 - wall_top) * math.sin(a), r * math.cos(a)))
    lens_mat = kit.worn_metal("30_lens", base="#c96a12", rough=0.18, metallic=0.0, wear="#f0b060", wear_amount=0.1, grime=0.3,
                              emission="#ff8a1e", emission_strength=0.0)
    lens = kit.lathe("30_lens", prof, c, lens_mat, seg=48)
    ribs = [kit.ring(f"30_lens_rib_{i}", z0 + 0.012 + i * 0.014, z0 + 0.015 + i * 0.014, r - 0.001, r + 0.0025, c, lens_mat, seg=48) for i in range(4)]

    b = items["cage_bars"]
    bar = kit.pipe("30_cage_bar", [kit.polar(b["z"][0], b["at_r"], 22.5), kit.polar(b["z"][1], b["at_r"], 22.5)], b["r"], c, steel, smooth=False)
    bars = kit.radial(bar, b["count"])

    cr = items["cage_ring"]
    cage_ring = kit.bevel(kit.ring("30_cage_ring", cr["z"][0], cr["z"][1], cr["r"][0], cr["r"][1], c, steel), 0.001)

    cp = items["cap"]
    cap = kit.bevel(kit.lathe("30_cap", [(cp["z"][0], 0.0), (cp["z"][0], cp["r"][0]), (cp["z"][1], cp["r"][1]), (cp["z"][1], 0.0)], c, paint), 0.0015)

    kit.adopt([collar, deck, lens, cage_ring, cap] + ribs + bars)

    if ctx.SHOT.get("curves", {}).get("lamp"):
        bsdf = next(n for n in lens_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        sock = bsdf.inputs["Emission Strength"]

        def setter(f):
            sock.default_value = 12.0 * kit.curve("lamp", f)
        kit.key_each_frame(setter, [(sock, "default_value")])
    ctx.shared["lens_centre"] = (0.0, 0.0, (z0 + z1) / 2)
    kit.report(ctx.part)
