# Prompts and briefs

The lead writes `web.json` first, then starts two builders at once: one for the model, one for the page. Each is a fresh agent that writes only in its own folder. Fill the braces.

## The first prompt (to the lead)

```
Use the blender-to-web skill.

Model: {path to the .blend}, built for film: {what it is}.
Page: {what the page is for: who it is announcing to, what a visitor should do}.
Bar: as close to the Blender render as a browser gets on a desktop with a real graphics card. Phones get film and stills.

First measure the model by section and show me the numbers. Then show me three mockups of the page and wait for my
pick. Then write web.json, cut the model down holding the look (remove only what cannot be seen, bake each section's
real materials, one named piece per section, a colour per part), and show me the original and the web version side
by side from the same camera before any page is built on it. Tell me plainly what is lost.

No rentals or paid generation without my yes. Nothing is published, deployed or committed.
```

## Brief: the web-model builder

```
You are the web-model builder. Folder: {PROJECT} (write only under model/, plus the final copies into
{SITE}/public/assets/). Read web.json first: it is the contract with the page builder (node names, budgets, what is
emissive, what must not ship). Read the blender-to-web skill's SKILL.md and references/heavy-model.md.

Source: {SOURCE.blend} (read-only; work on copies). Measured: {the lines from measure_sections.py}.
Run Blender with no window: "{BLENDER}" -b <file> --factory-startup -P <script>.

Deliver, as scripts that can be re-run, not hand edits (start from the skill's scripts/):
1. {heavy}.glb: at most {N} triangles, the section nodes exactly as web.json names them. It must still look like the
   source at the size it will be seen ({how large on screen}): {the things the eye goes to, by name}. Cut where it
   does not show first: faces nothing can see, loose pieces under about 1.5 mm, over-segmented flats. Decimate last
   and lightly. Keep the bolts and fittings.
2. Materials the browser understands: each section's real procedural materials baked to its own unique-UV texture
   set (base colour; roughness and metallic), {4K on: sections}; {the hero surface} gets its own texture. Join each
   bake group into one object before baking. Ambient occlusion in vertex colours (COLOR_0). A per-part colour as the
   vertex attribute _PARTCOLOR. {emissive: which source materials become which named glowing material}.
3. {light}.glb: the same nodes and material names at about {N} triangles, as the fallback and for anywhere two are
   drawn.
4. {Moving parts, if any: what must move, driven by what, as one skinned mesh and a named clip; or "static at pose X"}.
5. manifest.json and meshopt compression, through the skill's finish.py.
6. Proof: fresh-import counts for each file, and the original beside each web file from the same three cameras under
   the same plain studio light.

Rules: no text, logos or markings anywhere. Do not touch the source project. Do not start any rental or paid
generation. Any bake that will take more than about 20 minutes: time it, stop and tell me, do not grind through it.
If the budget and the look cannot both be met, hold the look on {what matters most} and tell me what you cut.
Reply with: triangles and draw calls per file and per section, file sizes, the comparison image paths, what was cut,
and where it still differs from the source.
```

## Brief: the page builder

```
You are the page builder. Folder: {PROJECT} (write only under site/). Read web.json first: it is the contract (the
page's sections, asset and node names, section colours, the hero camera, which file is used where). Look at the
mockups in mockups/: they are the visual target, especially {the picked ones}. Read the blender-to-web skill's
SKILL.md, references/page-patterns.md and references/mistakes.md. If a frontend design skill is available, use it
for the typography and layout pass.

What it is: {the page's premise and job, in the owner's words}.

Build: Vite + three.js, every dependency local (no CDN at runtime), fonts local with their licence. `npm run dev`
and `npm run build` must both work.
1. Hero: {still on the frame before the action; the main control plays the cut that starts on that frame; what
   happens on the hit; how it ends}. Media is in site/public/media/.
2. Live section: {the model from the hero's camera; the still dissolves into it; drag; view modes; callouts anchored
   to 3D points from the manifest's section boxes}.
3. Teardown: {sections slide apart along the long axis in order; labels; colour toggle; spec card on click; drag}.
4. {The ordinary sections that give the page its job}.
5. Look: {palette, one accent, type}. Light the model as a product on a dark stage: a soft studio environment for
   reflections, a key and a rim, exposure set by eye against model/web_out/compare_*.jpg.
6. Behaviour: one canvas and one renderer for every 3D section; stop rendering off screen and when the tab is
   hidden; honour reduced motion; phones and coarse pointers get film and stills and never download the 3D; a clear
   message if WebGL fails.

The real GLBs are being made at the same time and will appear in site/public/assets/ with manifest.json. Until they
exist, build against a stand-in you generate in code with the same node names, and make the loader switch to the
real files with no code change beyond the decoder (meshopt). Do not report frame rates measured on the stand-in.

Check before reporting: run the dev server, open the page, and look at {the states}; no console errors; note the
frame rate, draw calls and triangles the renderer reports on the REAL files, the device, and the page weight.
Do not publish, deploy or commit anything. Reply with: what is built, how to run it, measured numbers, and what is
weakest or still on the stand-in.
```

## Follow-up briefs that were worth sending

**When the page looks wrong but the comparison image looks right** (it is the page, not the model):

```
The teardown is too dark: the object is a black shape on black. The model is not the reason: compare_quarter.jpg
shows it close to the original under a plain studio light. Light it like a product on a dark stage: a soft bright
studio environment for reflections, a strong warm key from the upper front, a cool rim from behind, a low fill, and
exposure set so painted parts read mid-grey and small hardware glints, as in the comparison image. Check the baked
ambient occlusion is applied once and that base colour is sRGB and the other maps are not.
```

**The still comes alive:**

```
Make the hero still and the live view one shot. The still is film frame {N}; its camera is in web.json. Start the
live camera exactly there (position, target, field of view, and the same cover crop as the still at the current
window size). Check it by drawing the live view at 50% over the still; fix what is left with a small constant
correction. As the visitor scrolls out of the hero, hold the still pinned and dissolve it into the live view; only
after the dissolve do the camera move, pointer lean and drag start. Load the model after the hero has painted.
Reduced motion: a plain cut. Report how close the alignment is in pixels, and one screenshot at mid-dissolve.
```

**Make it glide:**

```
Find the real cause of the slowdown before patching. Build every view mode's materials once and reuse them; a
switch only swaps material references. Compile every mode's programs and upload the textures while the visitor is
still on the hero. Hold 60 fps in every mode before and after twenty switches on this machine; if a mode cannot, say
why and what it costs, and give it a cheaper path.
```

## Recipes for a light, purpose-built hero

From the first project (the infinity sculpture). The saved image prompts and the sculpture brief for that project are in the repository under `examples/infinity-hero/outputs/` (`hero-concepts/prompts.md`, `landing-page-mockups/prompts.md`, `infinity-sculpture/contract.md`).

These are distilled starting prompts, not verbatim prompts from that session.

### Concept

Create a website hero concept for [product/story]. Center it on [sculpture] with a clear silhouette at [target viewport]. Its intended interaction is [idle/hover/click/drag]. Explore [material roles and palette], leaving deliberate room for [headline/CTA placement]. Make the concept plausible to build in Blender and render interactively. Include a still-image composition for [mobile behavior]. Treat the approved concept as the visual contract, not as proof of implementation.

### Blender asset

Build [approved sculpture] using reproducible Blender Python, keeping an editable .blend and an efficient GLB. Define parts, stable IDs, rest transforms and material roles that the browser will need. Reuse shared geometry for repeated pieces. Check silhouette and camera in a graybox, then finish bevels, normals, materials and lighting. Fresh-import the export, compare authored/imported metrics and inspect fixed views. Record Blender version and rendering backend. Target [device and measured budget], not arbitrary maximum detail.

### Living browser hero

Use $blender-to-web to turn [asset] into a live hero. Implement [specific interaction] using [appropriate representation], preserving immutable rest poses and distinguishing hover, click and drag. Recreate lighting deliberately and compare browser captures to the visual reference. Include pause, lifecycle cleanup and [fallback behavior]. Verify the actual runtime on [devices/viewports] and report frame timing and payload with device context.

### Evolve this workflow

Use $blender-to-web and the infinity example in its repository to create [new concept]. Reuse the export/runtime/verification method, while designing the new geometry and motion contract for this concept. First identify what can be reused and what must change. Preserve a working baseline; verify the new exported asset and the interactive result. Do not imply Blender constraints or physics transfer unless demonstrated.
