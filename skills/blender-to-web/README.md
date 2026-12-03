# Blender to Web

**Take a Blender model to a live web page, and keep it looking like the Blender render.**

Version 2. Version 1 was built round one small sculpture made for the browser (it is still here: `references/infinity.md`, and the runnable page in the repository's `examples/infinity-hero/`). This version adds what a film-quality model needs: the jet engine from the video went from 3.0 million triangles and Blender-only materials to a page where you drag it, recolour it and pull it apart, at 61 frames a second on a desktop graphics card.

## What it does

- **Measures the model section by section**, so the cut is decided from numbers.
- **Cuts only what cannot be seen**: faces nothing can reach, pieces under a millimetre and a half, over-segmented flats. The bolts stay.
- **Bakes the real materials** (wear, grime, heat tint) into textures, so the browser shows the same pixels as the film.
- **Keeps the model useful to a page**: one named piece per section, a colour stored for every part, shadows baked into the vertices, compressed with meshopt, and a manifest the page reads.
- **Proves it**: the original and the web version side by side, same camera, same light, before a page is built on it.
- **Gives the page builder the patterns that worked**: a film hero that starts on the frame before the action, a still that dissolves into live 3D from the same camera, view modes that do not stutter, a teardown, and a phone fallback.
- **Lists the mistakes we made**, so you can skip them.

It is a workflow with scripts, not a one-click converter. Fire, smoke and ray-traced bounce light do not exist in live 3D; film carries those.

## What to install

| | |
|---|---|
| [Claude Code](https://claude.com/claude-code) | or another coding agent that reads skills |
| [Blender](https://www.blender.org/download/) 5.x | written and tested on 5.2.1. Baking uses Cycles on your GPU if it has one |
| [Node.js](https://nodejs.org/) 20 or newer | for the glTF tools and the page |
| Python 3.10 or newer, with Pillow | `pip install pillow` |
| ffmpeg | to cut the hero film and stills |

**Install the skill:** from the repository root run `python install.py` (or copy this `blender-to-web` folder into `~/.claude/skills/` or your project's `.claude/skills/`), then once:

```
cd ~/.claude/skills/blender-to-web/scripts
npm install
```

If Blender is not on PATH, set the `BLENDER` environment variable to the full path of the Blender executable.

## The first prompt to type

```
Use the blender-to-web skill.

Model: ./out/model.blend, built for film: a detailed espresso machine with procedural steel materials.
Page: a launch page for a fictional coffee company. Visitors should watch the film, then play with the machine.
Bar: as close to the Blender render as a browser gets on a desktop with a real graphics card. Phones get film and stills.

First measure the model by section and show me the numbers. Then show me three mockups of the page and wait for my
pick. Then cut the model down holding the look, and show me the original and the web version side by side from the
same camera before any page is built on it. Tell me plainly what is lost. Publish nothing.
```

## Or run the scripts yourself

```
blender -b model.blend --factory-startup -P scripts/measure_sections.py -- measure.json
# copy web.example.json to web.json beside your model, and set the collections and triangle budgets from what you measured
blender -b model.blend --factory-startup -P scripts/build_web_glb.py -- web.json --tag heavy
blender -b model.blend --factory-startup -P scripts/build_web_glb.py -- web.json --tag light --scale 0.3 --px 1024 --normals 0
python scripts/finish.py web.json --source model.blend
```

`scripts/` here means the skill's own `scripts` folder, where you ran `npm install` (give full paths to it and to your files). You get `web_out/heavy.glb`, `web_out/light.glb`, `web_out/manifest.json` and `web_out/compare_*.jpg` (original | heavy | light). `example/` shows the result on a small test object.

## What is in here

| | |
|---|---|
| `SKILL.md` | the checklist and the routes. The agent reads this |
| `references/workflow.md` | choosing the route; the build sequence |
| `references/heavy-model.md` | the cut-down path step by step, with measured numbers |
| `references/page-patterns.md` | the hero, the dissolve, view modes, teardown, lighting, with code |
| `references/mistakes.md` | what went wrong for us and what to do instead |
| `references/prompts.md` | briefs for the model builder and the page builder |
| `scripts/` | measure, cut and bake, compress, prove, and read the hero camera |
| `web.example.json` | the contract between model and page |
| `example/` | the scripts' output on a toy model |

## Honest limits

- **Measured on one machine**: Windows, an RTX 5090, Chrome. The 61 fps figure is that desktop. Laptops with built-in graphics get the light file; phones get no 3D.
- **The heavy file is large** (ours was 77 MB). Fine on your own machine and for a demo. For a public page plan to halve it.
- **The scripts ship a static model.** Moving parts (a rig baked to bones and a clip) are described in `references/heavy-model.md`; the code for ours was specific to that nozzle and is not included.
- **Baked colour drifts a little**: pale brass, blotchier heat tint, fine streaks lost.
- **Only solid, Principled-shaded surfaces come through.** Glass, glow and mixed shaders are flagged with a warning, not converted.
- **Packaged scripts were run end to end on a small test model.** The engine numbers come from the build these scripts were generalised from.
- **No page template is included.** The patterns and briefs are; the page is yours to design.
