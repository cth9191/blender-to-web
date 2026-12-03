"""90_shot: the shot (camera, light, room). Runs only in --mode shot. World space: the floor is z = 0.

Everything is a function of the frame number (curves in shot.json), so any frame renders the same on any machine."""
import math

import bpy
from mathutils import Vector


def build(ctx):
    kit, scene = ctx.kit, ctx.scene
    c = ctx.col()
    cam_spec = ctx.SHOT["camera"]

    floor = kit.box("90_floor", (6.0, 6.0, 0.02), c, kit.worn_metal("90_floor", base="#17181a", rough=0.55, metallic=0.0, wear="#3a3b3d", wear_amount=0.3, grime=0.6, scale=6.0), loc=(0, 0, -0.01))
    wall = kit.box("90_wall", (6.0, 0.05, 3.0), c, kit.worn_metal("90_wall", base="#101113", rough=0.8, metallic=0.0, wear="#2a2b2d", wear_amount=0.2, grime=0.6, scale=4.0), loc=(0, 1.6, 1.5))

    world = bpy.data.worlds.new("shot_world")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.012, 0.014, 0.018, 1)
    bg.inputs["Strength"].default_value = 1.0

    def area(name, loc, power, size, colour=(1, 1, 1)):
        li = bpy.data.lights.new(name, "AREA")
        li.energy, li.size, li.color = power, size, colour
        ob = bpy.data.objects.new(name, li)
        ob.location = loc
        ob.rotation_euler = (Vector(cam_spec["look_at"]) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        c.objects.link(ob)
        return li
    area("90_key", (0.9, -1.3, 1.5), 28.0, 0.5, (0.78, 0.86, 1.0))        # one cool shaft from high on the camera's right
    area("90_rim", (-0.8, 1.0, 0.9), 12.0, 0.4, (1.0, 0.9, 0.8))

    lamp = bpy.data.lights.new("90_lamp_glow", "POINT")                      # the lens is the key light once it is on
    lamp.color, lamp.shadow_soft_size = (1.0, 0.52, 0.14), 0.05
    lamp_ob = bpy.data.objects.new("90_lamp_glow", lamp)
    lamp_ob.location = ctx.shared.get("lens_centre", (0.0, 0.0, 0.5))
    c.objects.link(lamp_ob)

    cam = bpy.data.cameras.new("90_camera")
    cam.lens = cam_spec["lens_mm"]
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, cam_spec["radius"], 4.0
    cam_ob = bpy.data.objects.new("90_camera", cam)
    c.objects.link(cam_ob)
    scene.camera = cam_ob
    look = Vector(cam_spec["look_at"])

    def setter(f):
        ang = math.radians(cam_spec["start_deg"] + cam_spec["sweep_deg"] * kit.curve("orbit", f))
        cam_ob.location = (math.cos(ang) * cam_spec["radius"], math.sin(ang) * cam_spec["radius"], cam_spec["height"])
        cam_ob.rotation_euler = (look - cam_ob.location).to_track_quat("-Z", "Y").to_euler()
        lamp.energy = 6.0 * kit.curve("lamp", f)
    kit.key_each_frame(setter, [(cam_ob, "location"), (cam_ob, "rotation_euler"), (lamp, "energy")])
    scene.frame_set(1)
    kit.report(ctx.part)
