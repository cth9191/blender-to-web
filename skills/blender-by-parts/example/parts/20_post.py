"""20_post: the post, its flange, two clamp bands and the cable. Numbers from parts.json -> parts -> 20_post."""


def build(ctx):
    kit = ctx.kit
    c = ctx.col()
    items = {i["id"]: i for i in ctx.P["parts"][ctx.part]["items"]}
    gun, steel, rubber = kit.mat("gunmetal"), kit.mat("steel_bare"), kit.mat("rubber")

    t = items["tube"]
    tube = kit.lathe("20_tube", [(t["z"][0], 0.0), (t["z"][0], t["r"]), (t["z"][1], t["r"]), (t["z"][1], 0.0)], c, gun, seg=48)

    f = items["flange"]
    flange = kit.bevel(kit.ring("20_flange", f["z"][0], f["z"][1], f["r"][0] - 0.002, f["r"][1], c, steel), 0.0015)
    bolt = kit.cyl("20_flange_bolt", 0.0055, 0.006, c, steel, seg=6)
    bolt.location = kit.polar(f["z"][1], 0.04, 45.0)
    bolts = kit.join(kit.radial(bolt, 4), "20_flange_bolts")

    k = items["clamps"]
    clamps = []
    for n, zc in enumerate(k["z_centres"]):
        band = kit.bevel(kit.ring(f"20_clamp_{n}", zc - k["height"] / 2, zc + k["height"] / 2, k["r"][0] - 0.001, k["r"][1], c, steel), 0.001)
        lug = kit.bevel(kit.box(f"20_clamp_lug_{n}", (0.014, 0.012, k["height"]), c, steel, loc=kit.polar(zc, 0.038, 0.0)), 0.001)
        nut = kit.cyl(f"20_clamp_nut_{n}", 0.004, 0.02, c, steel, seg=6, axis="Y")
        nut.location = kit.polar(zc, 0.039, 0.0) + kit.polar(0.0, 0.01, -90.0)
        clamps += [band, kit.join([lug, nut], f"20_clamp_hardware_{n}")]

    cb = items["cable"]
    z0, z1 = cb["z"]
    ang = cb["angle"]
    mids = sorted(k["z_centres"])
    path = [kit.polar(z0, cb["at_r"], ang), kit.polar((z0 + mids[0]) / 2, 0.042, ang), kit.polar(mids[0], cb["at_r"] + 0.003, ang),
            kit.polar((mids[0] + mids[1]) / 2, 0.042, ang), kit.polar(mids[1], cb["at_r"] + 0.003, ang),
            kit.polar((mids[1] + z1) / 2, 0.041, ang), kit.polar(z1, cb["at_r"], ang)]
    cable = kit.pipe("20_cable", path, cb["r"], c, rubber)

    kit.adopt([tube, flange, bolts, cable] + clamps)
    ctx.shared["post_top"] = t["z"][1]
    kit.report(ctx.part)
