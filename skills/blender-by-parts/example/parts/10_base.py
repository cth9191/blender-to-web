"""10_base: the base plate and boss. Numbers from parts.json -> parts -> 10_base."""


def build(ctx):
    kit = ctx.kit
    c = ctx.col()
    items = {i["id"]: i for i in ctx.P["parts"][ctx.part]["items"]}
    paint, steel, yellow = kit.mat("paint_dark"), kit.mat("steel_bare"), kit.mat("hazard_yellow")

    p = items["plate"]
    plate = kit.bevel(kit.lathe("10_plate", [(p["z"][0], 0.0), (p["z"][0], p["r"]), (p["z"][1], p["r"]), (p["z"][1], 0.0)], c, paint), 0.003)

    b = items["boss"]
    boss = kit.bevel(kit.lathe("10_boss", [(b["z"][0], 0.0), (b["z"][0], b["r"][0]), (b["z"][1], b["r"][1]), (b["z"][1], 0.0)], c, paint), 0.002)

    s = items["stripe"]
    stripe = kit.ring("10_stripe", s["z"][0], s["z"][1], s["r"][0], s["r"][1], c, yellow)

    k = items["base_bolts"]
    head = kit.cyl("10_bolt", k["r"], k["z"][1] - k["z"][0], c, steel, seg=6)        # six sides: a hex head
    head.location = kit.polar(k["z"][0], k["at_r"], 0.0)
    kit.bevel(head, 0.0008)
    washer = kit.cyl("10_washer", k["r"] * 1.45, 0.0015, c, steel, seg=24)
    washer.location = kit.polar(k["z"][0], k["at_r"], 0.0)
    bolts = kit.join(kit.radial(head, k["count"]) + kit.radial(washer, k["count"]), "10_base_bolts")

    kit.adopt([plate, boss, stripe, bolts])
    ctx.shared["boss_top"] = b["z"][1]
    kit.report(ctx.part)
