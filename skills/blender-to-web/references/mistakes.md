# Mistakes to avoid

Each of these happened on one project, in one evening. What it looked like, why, and what to do instead.

## A 350K cut that lost the bolts

**What happened.** The lead set a budget of 350,000 triangles for a 3.0 million-triangle engine, as "what a web model is". The builder met it: loose pieces under 3 to 4 mm removed, everything decimated, small 1K textures. Side by side with the original it looked bad: bolts and brass fittings gone, materials flat, one decimation artefact.

**Why.** Small loose pieces are the bolts. A row of bolts catching light is what makes a machine look real, and it is the first thing a size threshold and a decimator delete. And triangles alone do not carry a look.

**Instead.** Set the budget from where the file is seen (one object filling the screen can be over a million triangles on a desktop GPU). Cut what cannot be seen before anything else. Keep the loose-piece threshold near 1.5 mm. Bake the real materials to unique-UV textures. Ours became 1.66 million triangles with per-section bakes, and the 350K-class file stayed as the fallback. Always render the original beside the web file from the same camera before building a page on it.

## A dim environment map

**What happened.** We rendered environment maps of the model's own hangar so reflections would match the film. In the browser the engine was black on black: metal reflecting a dark room is dark.

**Why.** A film frame has its lights, exposure and bounce. A browser has the environment map and a few lights. A dark, moody map gives a metal object nothing to reflect.

**Instead.** A soft bright studio environment for reflections, a key and a rim, exposure set by eye against the plain-light comparison image. Keep the room map as a faint backdrop if you want the place, or drop it.

## A scroll-scrubbed sequence that was dropped

**What happened.** To make one section look exactly like Blender, we rendered 112 frames on rented GPUs (124 credits) and played them forward and back with the scroll, with labels tracked through the real camera. It worked, on phones too. The owner watched it and said it was not high fidelity enough, and the section was rebuilt as live 3D with view modes. The frames were removed.

**Why.** Scrubbed video frames are a picture of the thing. Next to a section where the thing itself can be dragged, they feel like less, however good the pixels are.

**Instead.** Mock the interaction and get the owner's reaction before spending on rendered frames. Use Blender frames where nothing responds (the hero film). Use live 3D where a hand is on it. The technique is sound when you need it; do not reach for it first.

## Passing checks, wrong picture

**What happened.** The page builder reported 28 state checks passed and no console errors. The lead opened the page: the teardown was a black shape on black, one section showed as a flat orange drum, and the exploded sections were tangled inside each other.

**Instead.** State checks prove behaviour. Someone has to look. Open the page in a browser yourself before showing the owner, and send the builder back with what you saw and a reference image to match.

## Proof on a stand-in

**What happened.** The page was built against a stand-in while the real model was being cut down, as planned. Its first report gave 60 fps and 40,000 triangles. That says nothing about the real file.

**Instead.** Building against a stand-in with the same node names is right. Reporting its frame rate is not. Measure again on the real file and say which file a number came from.

## Two heavy models at once

**What happened.** The two-engine section ran at 60 fps at first and 32 to 42 fps after switching view modes, with a 1.6 s hitch on the first switch to one mode. It looked like a leak. It was not: two 1.66 million-triangle models cost about 25 ms a frame in every mode, and the first-use hitch was shader compilation.

**Instead.** The heavy file only where one object is on screen. Every mode's materials built once and compiled ahead of time. Find the cause before patching.

## A number on the page that nobody owned

**What happened.** The page said "588 parts per engine" in three places. The real count was 252. The 588 came from an earlier check that covered both engines and rig objects, and it had been typed into a brief.

**Instead.** Every number on the page comes from the manifest or the parts file, and is checked against it before recording or release.

## Smaller ones

- **Ambient occlusion applied twice** (once by the loader from vertex colours, once by the page) crushes everything.
- **An emissive material at full strength in a cold view** reads as a prop. Emissive intensity is the page's to drive; default it to off where the object is cold.
- **4x anti-aliasing on a post-processing buffer** froze Chrome for seconds. 2x.
- **Sorting sections by centre position** for the teardown order: nested sections all have the same centre. Write the order in the contract.
- **A full regression after every small change** while the owner was still choosing the look made a ten-minute edit take an hour. Show first, prove at the end.
- **Baking object by object** at 4K took over 10 minutes a pass. Join each bake group first.
- **Changing scope mid-run** (a second, heavier model; a new bake) doubled a builder's hour. When the bar moves, say what is now the main deliverable and what became the fallback.
- **The file is large.** 77 MB is fine on one desk and for a recording. For a public page plan for about half, with GPU-compressed textures, and load it only when its section approaches.
