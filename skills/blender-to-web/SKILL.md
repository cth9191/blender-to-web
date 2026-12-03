---
name: blender-to-web
description: Take a Blender model to a live web page - the export-to-Three.js handoff, cutting a heavy procedural model down without losing its look (measure by section, cut only what cannot be seen, bake the real materials, per-part colour, named section nodes, meshopt), the page patterns that make it land (film hero, a still that dissolves into live 3D, view modes, teardown), fallbacks and proof. Use for a Blender-backed 3D hero or product page, a model that must come apart or be recoloured in the browser, or "put this Blender model on a website". Not for building the model itself (that is blender-by-parts or general Blender work).
---

# Blender to Web

Turn a Blender model into a working browser experience. This skill is the handoff to the browser: it does not replace Blender modelling, rigging or rendering guidance. Use Blender specialist skills when those tasks need them.

Two routes share one checklist:

- **A light, purpose-built asset** (a sculpture of repeated tiles, a small product): model it for the browser from the start. The checklist below is enough. A complete worked example (1,792 instanced tiles with springs, a light pulse and a scroll story) is described in [references/infinity.md](references/infinity.md) and runs from the repository's `examples/infinity-hero/`; guide-driven fibres are in [references/fibers.md](references/fibers.md). Its adapter is specific to that sculpture: do not feed it an unrelated asset and expect a generic viewer.
- **A heavy, detailed model with procedural materials** (millions of triangles, Blender-only shaders, built for film): it does not export as it is. Follow the heavy-model path as well.

## Start with what the page is for, and what must respond

Settle the page's job before any technique: what is it announcing or selling, and what should a visitor do? Show mockups and get a pick. A page with a job reads as real; a model viewer does not.

Then decide what must respond to the visitor: whole-object rotation, separate moving parts, sections that pull apart, skeletal joints, soft deformation, or playback of a fixed animation. Read [the workflow](references/workflow.md) for the route. A GLB does not carry Blender's simulation engine, its node materials, its constraints or its ray-traced light into a website. State which behaviour is exported and which is implemented in the browser, and say plainly what is lost.

Resolve the concept, visual reference, product story, target viewport and phone behaviour from the brief. A concept image can set composition, silhouette and materials before modelling; it is not proof that the 3D will match it.

## Write the contract first

One file, `web.json` (see `web.example.json`), written before the model or the page is built, lets a model builder and a page builder work at the same time:

- the model: root node name, one **named node per section**, listed in page order, triangle budgets, what is emissive, what must not ship. A collection left out of `sections` does not ship (a set, lights, a camera rig).
- the page: its sections, section colours, the hero camera (position, target, lens: `scripts/camera_at_frame.py` reads it from the shot's .blend at the hero frame), which file is used where
- where files land

The page builder starts on a stand-in generated in code with the same node names, and switches to the real file with no code change. The page reads `manifest.json` (written by `scripts/finish.py`) for every count and position instead of guessing. Any number shown on the page comes from the manifest, not from memory.

## Preserve the durable source

Keep deterministic Blender Python, the editable .blend, the runtime export, material roles, part IDs and rest transforms. Record the exact Blender version and export settings. Model repeated elements as linked geometry where appropriate. Export stable part names and ordering when browser code uses them. Everything that makes the web model is a script that can be run again, never a hand edit.

Inspect a **fresh import of the actual exported asset** from fixed views, then inspect the actual browser result yourself. Cycles lighting and simulation are not reproduced by glTF or Three.js.

## The heavy-model path

Full detail, numbers and the scripts: [references/heavy-model.md](references/heavy-model.md). In order:

1. **Measure by section** (`scripts/measure_sections.py`): triangles, objects and materials per collection, heaviest objects, and what will not export as it is.
2. **Set budgets by where each file is seen**, not by habit. One heavy file for the place a single object fills the screen; a light one wherever two or more are drawn.
3. **Cut only what cannot be seen**: faces no ray can reach, loose pieces under about 1.5 mm, flat over-segmentation, markings. Decimate last and lightly. Keep the bolts.
4. **Bake the procedural materials** to one unique-UV texture set per section (base colour; roughness and metallic), read straight from the source's own node trees, with **each bake group joined into one object first**.
5. **Ambient occlusion into vertex colours**, so parts sit in each other's shadow with no lightmaps.
6. **A per-part colour attribute** (`_PARTCOLOR`), so the page can show every part in its own colour after the meshes are merged.
7. **One named node per section**, with its order and part count as extras.
8. **meshopt** compression, textures to WebP, and a manifest.
9. **Proof**: fresh import counts, and the original beside the web model from the same cameras under the same plain light.

```
blender -b SOURCE.blend --factory-startup -P scripts/measure_sections.py -- measure.json
blender -b SOURCE.blend --factory-startup -P scripts/build_web_glb.py -- web.json --tag heavy
blender -b SOURCE.blend --factory-startup -P scripts/build_web_glb.py -- web.json --tag light --scale 0.3 --px 1024 --normals 0
python scripts/finish.py web.json --source SOURCE.blend
```

Run them from the skill's `scripts/` folder (after `npm install` there), or from a copy of it; `web.json` and the outputs live beside your model, not in the skill.

**Read the build's warnings and look at `web_out/compare_*.jpg` before anyone builds a page on the file.** Every check can pass on a model that has quietly lost something: the script bakes each material's Principled base colour, roughness and metallic and nothing else, and it says so in a warning when a material has more to it. The checks count; only the picture shows.

## Browser finish

Separate pointer intent: hover affects a local region, drag rotates after a movement threshold, click toggles only if no drag occurred. Keep rest transforms and bounded motion; for springs use a fixed simulation step with elapsed-time caps. For a moving assembly, transform the pointer ray into local coordinates.

Choose instancing, skeletal animation, shaders or a solver according to the asset. Preserve pause, offscreen and hidden-page suspension, context-loss cleanup and a fallback. Phones, coarse pointers, reduced motion and data saving get film and stills, and never download the 3D.

Compose the website around the object. If it stays pinned while scrolling, give the text clear spatial progression. Keep outgoing text out of keyboard focus and away from fixed navigation.

The patterns that worked on a film-quality model, with code: [references/page-patterns.md](references/page-patterns.md).

- a **film hero** that starts on the frame just before the action, so the main button has no wait
- a **still that dissolves into live 3D** from the same camera
- **view modes** (metal, by section, blueprint, by part) built and compiled ahead of time
- a **teardown** along the object's axis, sections strictly end to end
- the **heavy model only where one object is on screen**
- lit as a **product on a dark stage**, not with a dim map of its own room

## Verify, and look yourself

Verify the states the project actually implements: idle, hover, drag, each view mode, expanded, reset, paused, scroll, fallback, reduced motion, no WebGL. Measure draw calls, triangles, payload, frame time, and name the device and GPU. A fast result on a desktop GPU is not evidence for a phone or built-in graphics.

**Passing state checks is not the same as looking right.** Open the page in a browser and look at it yourself before showing anyone: a builder's 28 passing checks did not catch an engine that was black on black. And while the look is still being decided, skip the full regression: make the change, load the page, show it.

What went wrong for us, so it need not for you: [references/mistakes.md](references/mistakes.md).

Deliver source, export, poster, runnable page, verified states and limitations. Publishing, hosting and paid generation remain separate actions the owner directs. Preserve dependency licences.

## Read more

- [references/workflow.md](references/workflow.md): choosing the route; the build sequence; tool choice
- [references/heavy-model.md](references/heavy-model.md): the cut-down path, step by step, with measured numbers
- [references/page-patterns.md](references/page-patterns.md): the hero, the dissolve, view modes, teardown, lighting, loading, fallbacks
- [references/mistakes.md](references/mistakes.md): the 350K cut, the dim environment map, the dropped scroll sequence, and others
- [references/prompts.md](references/prompts.md): briefs for the model builder and the page builder, and the earlier concept, asset and hero recipes
- [references/infinity.md](references/infinity.md), [references/fibers.md](references/fibers.md): the light route's worked examples
- `scripts/`: `measure_sections.py`, `build_web_glb.py`, `gltf_tools.mjs`, `proof.py`, `finish.py`
