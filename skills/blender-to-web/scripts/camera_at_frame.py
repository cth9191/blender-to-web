"""Read the scene camera at one frame, in the numbers the page needs to stand in the same place. Read-only.

  blender -b SHOT.blend --factory-startup -P camera_at_frame.py -- <frame> [origin object name] [look-at distance]

Prints a block to paste into web.json as "hero_camera": position and a look-at point (Blender coordinates, metres,
Z up, relative to the origin object if one is named: the same origin build_web_glb.py gives the GLB), lens and sensor.
The look-at point is the camera's own forward direction taken out to the focus distance, or to the distance you give,
or to the point on its axis nearest the origin.

It also prints what the page-side maths does NOT cover, so you find out here and not at the overlay check: a sensor
fit other than horizontal, lens shift, roll about the view axis, a non-16:9 frame.
"""
import json
import math
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not argv:
    sys.exit(__doc__)
frame = int(argv[0])
origin = bpy.data.objects.get(argv[1]) if len(argv) > 1 else None
if len(argv) > 1 and origin is None and not argv[1].replace(".", "").isdigit():
    sys.exit(f"no object named {argv[1]}")
dist_arg = next((float(a) for a in argv[1:] if a.replace(".", "").isdigit()), None)
scene = bpy.context.scene
scene.frame_set(frame)
bpy.context.view_layer.update()
cam = scene.camera
if cam is None:
    sys.exit("the scene has no active camera")
INV = origin.matrix_world.inverted() if origin else Matrix.Identity(4)
mw = INV @ cam.matrix_world
pos = mw.translation
fwd = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
up = (mw.to_3x3() @ Vector((0, 1, 0))).normalized()
d = dist_arg or (cam.data.dof.focus_distance if cam.data.dof.use_dof and cam.data.dof.focus_distance > 0 else max(-pos.dot(fwd), 0.001))
look = pos + fwd * d
rx, ry = scene.render.resolution_x, scene.render.resolution_y
notes = []
if cam.data.sensor_fit not in ("AUTO", "HORIZONTAL") or (cam.data.sensor_fit == "AUTO" and ry > rx):
    notes.append(f"sensor fit is {cam.data.sensor_fit} on a {rx}x{ry} frame: the page maths assumes the lens is measured across the width")
if abs(cam.data.shift_x) > 1e-6 or abs(cam.data.shift_y) > 1e-6:
    notes.append(f"lens shift ({cam.data.shift_x:.4f}, {cam.data.shift_y:.4f}): add the same shift with camera.setViewOffset")
level = Vector((0, 0, 1)) - fwd * fwd.z
roll = math.degrees(math.atan2(up.cross(level).dot(fwd), up.dot(level))) if level.length > 1e-6 else 0.0
if abs(roll) > 0.05:
    notes.append(f"the camera is rolled {roll:.2f} degrees about its view axis: lookAt alone will not reproduce it")
if abs(rx / ry - 16 / 9) > 0.01:
    notes.append(f"the frame is {rx}x{ry}, not 16:9: use {rx}/{ry} where the page maths says 16/9")
out = {"what": f"the scene camera at frame {frame} ({(frame - 1) / scene.render.fps:.3f} s)",
       "pos": [round(x, 4) for x in pos], "look_at": [round(x, 4) for x in look],
       "lens_mm": round(cam.data.lens, 3), "sensor_mm": round(cam.data.sensor_width, 3), "aspect": f"{rx}:{ry}",
       "relative_to": origin.name if origin else "world", "three": "Blender (x, y, z) -> three (x, z, -y)"}
print("[web] hero_camera:")
print(json.dumps(out, indent=1))
for n in notes:
    print("[web] NOTE:", n)
