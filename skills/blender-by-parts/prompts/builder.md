# The builder's prompt and the section brief

Two pieces: a fixed prompt every builder gets, and a short brief per section that the lead writes. One builder per section, all started at the same time, each a fresh agent.

## 1. The prompt (same for every builder; fill the braces)

```
You are the builder for section {NN} of a Blender project built entirely from Python, with no window. Other builders
are working on other sections at the same time.

Your brief is {PROJECT}/briefs/{NN_name}.md. Read it in full and do what it says. Read first, in this order:
{PROJECT}/RULES.md, your section in {PROJECT}/parts.json and every section it touches (and the "interfaces" block),
then the docstrings at the top of kit.py and build.py.

Before you start:
- You write ONE file: {PROJECT}/parts/{NN_name}.py, plus your preview images and logs under previews/{NN}/ and logs/.
  Never edit kit.py, build.py, parts.json, shot.json, a brief, or another builder's part. If the kit lacks something,
  write it inside your own file and tell me in your report.
- parts.json is the source of truth for every number. If your brief and parts.json differ, parts.json wins.
- Run Blender only through `python tools/bl.py --log logs/{NN}_rN.log -- <build.py arguments>` from the project
  folder. It waits for its turn on the GPU and prints the lines that matter. Never open Blender's window, never touch
  its preferences or add-ons. For a close-up of your own part add `--focus x,y,z --zoom N` (a root-space point and
  how many times closer): do not edit parts.json to add a view.
- {BLENDER_NOTES: where the Blender API notes for this version are, if the project has any}. If you are unsure whether
  an API name exists in this Blender, test it in a tiny run instead of guessing.
- Open every preview you render and look at it before deciding what to change. Compare it with {DESIGN_VIEWS} for the
  design and {FINISH_REFS} for the level of finish (finish only: never copy that design).
- Other builders' files may appear, change or fail while you work. If a neighbour's file breaks your run, preview
  without it. Never edit it.
- Three fix rounds at most after your first complete version. Then stop and report facts, including what is still
  weak. You do not get to pass your own work.
- Do not send, post, publish or commit anything. Do not write outside {PROJECT}.

Report: your file; the [report] lines; counts against parts.json; preview paths per round and what changed; seconds
per preview; anything you changed from the brief and why; what is weakest.
```

## 2. The section brief (the lead writes one per section; about 15 lines)

A brief does four things: says what the section is for the eye, lists what it **must have** with numbers, says what to **keep clear of**, and says what to **report**. Template:

```
# Brief: {NN_name} ({what it is, in five words})

Build parts/{NN_name}.py per parts.json -> {NN_name}. {One sentence on what this section is to the viewer: what it
should look like, and what it must not look like.}

Must have:
- {item}: {where it starts and ends, its sizes, how many, at which angles}
- {the joints: flanges, bolts, clamps, with counts}
- {what holds it to its neighbour, so it does not float}
- {the difference between copies: "each one slightly different: six identical tubes look fake"}
- {materials, by kit key}

Keep clear: {neighbour} reaches {number}; {neighbour}'s inner face is at {number}; {where the gaps are}.

Report: counts ({item} {n}, {item} {n}), the [report] line.
```

A real one, shortened, from an engine build (six bypass tubes round a core):

```
Build parts/30_tubes.py from parts.json. Six bypass tubes at 60-degree steps: each starts on its manifold stub,
runs straight from x 0.565 to 1.385 at radius 0.065, has two bolted flanges (8 bolts each), a six-fold bellows joint
with two tie rods, and three clamps with a T-bolt lug. A support bracket to the casing at two places, so the tubes
do not float. Make each tube slightly different: rotate the clamp lugs, vary the heat tint, dent one. Six identical
tubes look fake. Keep clear: the domes underneath reach r 0.365; the frame braces above have their inner face at
r 0.544. Report: counts (tubes 6, bellows 6, clamps 18, flanges 12) and the report line.
```

## What makes a brief work

- **Numbers a builder can check.** "A flange at x 0.62, r 0.085, 8 bolts", not "some flanges".
- **Say where the camera will be.** "The camera ends half a metre from this" changes how much detail a builder puts in.
- **Say what reads and what fails at that distance.** Reads: silhouette breaks, things in front of things, bolt circles catching light, hoses crossing, worn edges. Fails: long smooth cylinders, plain boxes, parts floating without brackets, everything one colour.
- **Name the shared things.** If a later part needs this part's pivot or anchor points, say which `ctx.shared[...]` key to leave them in.
- **If something cannot be built as drawn, say how to build it instead** (the parts inspector will have found these).
- **Do not paste the reference's design into a brief.** The reference sets the level of finish. The design comes from your own flat views and `parts.json`.

## The look builder (one extra brief, before the section builders)

If there is a shot, one builder gets the mood standing before anyone models detail. It owns the stand-in (`parts/05_standin.py` is already there), the set (`80_*.py`), effects if any (`85_*.py`) and the shot (`90_shot.py`: camera, lights, exposure, depth of field). Its brief gives the feel paragraph from `SCORE.md`, the timing curves in `shot.json`, the camera's rough path, and three frames to render and compare with the reference at draft quality. Its limits: every frame a function of the frame number, draft frames under about a minute, three fix rounds.
