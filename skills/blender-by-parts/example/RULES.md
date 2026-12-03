# Signal beacon: rules for builders

A small warning lamp on a post, 60 cm tall, built only by Python in Blender with no window, and a two-second shot of it switching on in a dark room. It is the toy example for this skill: the bar is only that it builds, stays inside its numbers and reads as a real, used object in the previews. (A real project points to `SCORE.md` here for how a pass is decided.)

This file is called RULES.md, not CLAUDE.md or AGENTS.md, on purpose: those names load themselves into every agent in the folder, and blind judges must not read this.

## Files
- `parts.json`: every part with size, position, material, attachments and counts. **The source of truth.** Where a picture or a brief disagrees with it, it wins.
- `shot.json`: the shot: 48 frames at 1280x720, the `lamp` and `orbit` curves, the camera.
- `kit.py`, `build.py`: shared. Read both docstrings first. Do not edit them. If the kit lacks something, write it in your own part and tell the lead.
- `parts/NN_name.py`: one file per section, with `build(ctx)` inside. **Write only your own file.**
- There are no flat views and no reference in this toy. In a real project they are in `views/` and `refs/`.

## Run
```
python tools/bl.py --log logs/<NN>_r1.log -- --parts <NN> --views q_front,side --out previews/<NN>/r1
python tools/bl.py --log logs/<NN>_ctx.log -- --parts 10,20,<NN> --views q_front --out previews/<NN>/ctx
python tools/bl.py --log logs/<NN>_close.log -- --parts <NN> --views q_front --focus 0,0,0.5 --zoom 3 --out previews/<NN>/close
```
`tools/bl.py` finds Blender, waits for its turn on the GPU, writes Blender's output to the log and prints the lines that matter. Never start Blender's window, never touch its preferences or add-ons. Parts numbered 00-09 run only when listed in `--parts`; 80-99 only with `--mode shot`.

## Rules
1. **Script-built.** No downloads, no image textures, no asset files.
2. **Numbers first.** Every size, position and count comes from `parts.json`. Stay inside your envelope and off your neighbours; the `interfaces` block has the numbers where sections meet. End `build(ctx)` with `ctx.kit.report(ctx.part)` and read what it prints.
3. **Root space.** Z is up, z = 0 is the floor, the post is on the Z axis. Angle 0 is +X, positive toward +Y: `kit.polar(z, r, deg)`. Build there, then `kit.adopt(objs)`.
4. **Current Blender API.** `bpy.data` and `bmesh`, not `bpy.ops`. Find nodes by `type`. Unsure of a name: test it in a tiny run.
5. **Detail is the job.** The camera gets within about a metre; the `head` view gets closer. No large plain surface: bolts, bands, lugs, seams, ribs. Bevel hard edges (`kit.bevel`). Repeat with `kit.radial`; `kit.join` small repeated bits.
6. **Used and real.** Materials from `kit.mat(key)`; add your own with `kit.worn_metal("NN_name", ...)`.
7. **Nothing floats.** Every piece is held by something.
8. **Look at every preview you render.** Say what is wrong in plain terms, fix, render again. **Three fix rounds at most**, then stop and report.
9. **You do not pass your own work.** Report facts.
10. **Cost.** A part's preview here takes a second or two. Ask for few, useful previews.
11. **Frame-only.** Anything that moves is a function of the frame number (`kit.curve`, `kit.key_each_frame`).
12. **Names other parts rely on:** root `BEACON`; `ctx.shared["boss_top"]` (from 10_base), `ctx.shared["post_top"]` (from 20_post), `ctx.shared["lens_centre"]` (from 30_head, used by 90_shot for the lamp's light).

## Report back (to the lead)
Your file; the `[report]` lines; counts against `parts.json`; preview paths per round and what changed; seconds per preview; anything you changed from the brief and why; what is weakest.
