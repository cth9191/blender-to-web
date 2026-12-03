# The toy example: a signal beacon

A small warning lamp on a post, 60 cm tall, in three sections, with a two-second shot. It exists so every tool in this skill can be run in a couple of minutes before there is a real object, and so the file formats can be read in something small.

| File | What |
|---|---|
| `parts.json` | three sections (`10_base`, `20_post`, `30_head`), each with an envelope, items and what it attaches to; two interfaces |
| `shot.json` | 48 frames at 1280x720, two curves (`lamp` switches on at 1.0 s, `orbit` moves the camera) |
| `parts/10_base.py`, `20_post.py`, `30_head.py` | one file per section: about 40 lines each, every number read from `parts.json` |
| `parts/90_shot.py` | the shot: room, two lights, the lamp's glow and a camera, all keyed from the curves |

Copy it into a new project with `python scripts/new_project.py <folder> --example`. That also brings `RULES.md` filled in for the beacon, as an example of what the lead writes; `SCORE.md` is left as the blank template, because the toy has no reference to be judged against.

## What was run on it (`proof/`)

| Proof | Command |
|---|---|
| `preview_q_front.jpg`, `preview_head.jpg` | `python tools/bl.py --log logs/all.log -- --views q_front,side,head --out previews/all/r1` (16,092 triangles, 30 objects, all three envelopes OK) |
| `assembly_check.txt` | `python tools/bl.py --log logs/assembly.log --extra tools/assembly_check.py -- --views none` (no open attachment, nothing floating) |
| `look_pass_standin.jpg` | `python tools/bl.py --log logs/look.log -- --mode shot --parts 05,90 --frames 1,36 --quality draft --out renders/look1` (the stand-in under the shot's light) |
| `shot_frame_36.jpg` | `python tools/bl.py --log logs/shot.log -- --mode shot --frames 1-48 --quality draft --out renders/round1` |
| `blind_pair.jpg`, `blind_whole_second.jpg` | the shot's frames beside a clay render of the same shot encoded to a video, to exercise both kinds of input: `python tools/blind_sheet.py --ours renders/round1 --theirs refs/other.mp4 --name round1 --times 0.5,1.5 --strip 0.9:1.2:1 --whole 4` |

Also run, with nothing to show as a picture: two builds started at the same moment (the second waited for the first: the lock), and the farm loop on one machine (`farm/pack.py` made a 23 KB package, `box_run.sh` rendered two workers' frames from the unpacked package, `farm/fetch.py` verified 8 of 8 frames and refused a set at the wrong size).

A beacon is not an engine. It proves the tools run and the formats hold together; it says nothing about how good a large build will look.
