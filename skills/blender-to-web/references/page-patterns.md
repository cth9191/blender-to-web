# Page patterns that worked

From a launch page built round a film-quality model: a film hero, the same engines live below it, and a teardown. Vite and three.js, plain JavaScript, every dependency local. Code here is shortened from that page; treat it as the shape, not a library.

## The page has a job

The first version was a model viewer with headings. It became a real page when it got a premise (a fictional company announcing a test) and a goal (get engineers to apply), with ordinary sections as designed as the spectacle ones: navigation with one filled button, a timeline, a spec table with units, roles, news, a footer. Decide the job first and show mockups. If the company is invented, say so on the page.

## One stage, one canvas

One pinned stage holds the hero and the live 3D. One renderer and one canvas are shared by every 3D section. Text travels past with native scroll. Rendering stops when the stage is off screen or the tab is hidden:

```js
new IntersectionObserver(([e]) => { stageVisible = e.isIntersecting; sync(); }, { threshold: 0 }).observe(stage);
document.addEventListener('visibilitychange', sync);   // sync() starts or stops the render loop
```

## Film hero that starts on the frame before the action

Fire, smoke, haze and bounce light do not exist in live 3D. Film carries them, so the hero is film.

- **Idle is a still**, not a loop: the film frame a fraction of a second before the action (ours: 0.4 s before ignition). The first version idled on a quiet loop and then played the whole film from its slow start, so pressing the button was followed by a wait.
- **The main button plays a cut that starts on that exact frame**, so the cut from still to film is invisible and the first hit lands 0.375 s after the click. Sound starts only on that click. Keep Stop, Mute and Escape.
- **Make the moment land in the page, not just in the video**: at the hit's timestamp the stage shakes briefly, the page chrome flashes, the accent floods the button, and navigation and copy clear out in the first 150 ms so the picture is full-bleed. With reduced motion: just the film.
- **End on a still** (the last frame) with "Again" and the scroll cue.
- Give the still quiet life without video: a half-resolution canvas of drifting haze and dust over it, a pointer parallax of at most 0.4% of the frame.
- Encode two sizes (1080 and 720). Render the still again at 4K for large screens: at 1080 it read as low resolution next to live 3D.

### Making the hero media

The film is rendered in Blender (frames, then encoded). Three files come from it, and one frame number ties them together: **the hero frame**, the last frame before the action starts. Find it from the shot's own timing (the curve that starts the action), not by eye, then step back a few frames.

```
# the film from frames (24 fps), then the cut that STARTS on the hero frame (frame 111 is t = 110/24 = 4.583 s)
ffmpeg -framerate 24 -i renders/final/f%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p film.mp4
ffmpeg -ss 4.583 -i film.mp4 -c:v libx264 -crf 20 -pix_fmt yuv420p -movflags +faststart play_1080.mp4
ffmpeg -ss 4.583 -i film.mp4 -vf scale=1280:-2 -c:v libx264 -crf 23 -pix_fmt yuv420p -movflags +faststart play_720.mp4
# the idle still IS the hero frame's own render, and the end still is the last frame
#   poster_pre.jpg   <- renders/final/f0111.png        poster_after.jpg <- the last frame
ffmpeg -sseof -0.2 -i film.mp4 -frames:v 1 -update 1 -q:v 2 poster_after.jpg
```

Take the idle still from the rendered frame itself, not from the encoded video, and check it against the first frame of the cut: any difference shows as a jump on the click. Add the sound track to the cut if there is one. For large screens render that one frame again at 3840x2160 with the same samples and compare it with the 1080 frame (ours differed by a mean of 1.5 levels of 255). The hero camera for the dissolve below comes from the same frame: `scripts/camera_at_frame.py`.

Stills for phones (one per live section and view mode) are screenshots of the finished page taken by the proof script on a desktop, saved into the site, not Blender renders.

## The still comes alive: a dissolve into live 3D from the same camera

The thing a visitor took for a photo starts moving with their mouse. The live camera sits exactly where the film's camera was, so the picture does not jump, slide or change size; only its nature changes.

1. The hero still is a known film frame, so its camera is known: position, target and lens. Read them with `blender -b SHOT.blend --factory-startup -P scripts/camera_at_frame.py -- <frame> <origin object>` and put them in `web.json`. The script warns about what the maths below does not cover (lens shift, roll, a sensor fit other than horizontal, a frame that is not 16:9).
2. Convert Blender to three: `(x, y, z)` becomes `(x, z, -y)`.
3. Match the field of view **and** the still's cover crop at any window size:

```js
// film camera: lens in mm on a 36 mm wide sensor, 16:9 frame
const hf = 2 * Math.atan(18 / lens);                       // the film frame's horizontal field of view
// the still is drawn "cover": a window narrower than 16:9 crops its sides, a wider one crops top and bottom
camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(hf / 2) / Math.max(aspect, 16 / 9)));
```

4. Draw the live view at 50% over the still and nudge until fixed features line up. Fix what is left with a small constant correction instead of leaving it: ours was 1% on the lens and about 1 to 2 pixels of offset (`camera.setViewOffset`, scaled by the cover-crop factor `Math.max(w / 1920, h / 1080)`), ending within 1 pixel at 1440x900.
5. As the visitor scrolls out of the hero, hold the still pinned and fade it out over the live view. The room in the photo fades to the dark stage in the same move.
6. Only when the dissolve is complete does the camera start its scroll move, and pointer lean and drag switch on.
7. Any parallax or zoom on the still must be back at exactly zero before the dissolve starts.
8. The model must already be loaded: start loading after the hero still has painted, at low priority. If the visitor arrives early, hold the still and show a thin progress line.
9. Reduced motion: a plain cut. Phones: stills.

## View modes, built once and compiled ahead of time

Metal (the baked textures), By section (flat colours from `web.json`), Blueprint (clay on a dark blue field), By part (every part its own colour, from `_PARTCOLOR`).

```js
// once, after the model loads
const SECTIONS = manifest.sections_in_order;                     // never the child order in the file
const sectionOf = (o) => { let n = o; while (n && !SECTIONS.includes(n.name)) n = n.parent; return n?.name; };
model.traverse((o) => { if (o.isMesh) o.userData.realMat = o.material; });      // the baked "metal" look
const flat = Object.fromEntries(SECTIONS.map((s) => [s, new THREE.MeshStandardMaterial({
  color: sectionColors[s], roughness: 0.6, metalness: 0, vertexColors: true })]));   // colours from web.json
const clay = new THREE.MeshStandardMaterial({ color: 0xc9d4e0, roughness: 0.85, metalness: 0, vertexColors: true });
// "blueprint" = clay on a dark blue background (scene.background = 0x090d16), floor and light pool hidden

// built once; a switch only swaps material references
function setView(v) {
  model.traverse((o) => {
    if (!o.isMesh) return;
    o.material = v === 'metal' ? o.userData.realMat
               : v === 'section' ? flat[sectionOf(o)]
               : v === 'blueprint' ? clay : partMat;
  });
}

// "By part": the attribute arrives lower-cased from GLTFLoader
const partMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.6, metalness: 0, vertexColors: true });
partMat.onBeforeCompile = (sh) => {
  sh.vertexShader = 'attribute vec3 _partcolor;\nvarying vec3 vPartCol;\n'
    + sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvPartCol = _partcolor;');
  sh.fragmentShader = 'varying vec3 vPartCol;\n'
    + sh.fragmentShader.replace('vec4 diffuseColor = vec4( diffuse, opacity );', 'vec4 diffuseColor = vec4( diffuse * vPartCol, opacity );');
};
```

- Show the "By part" button only if the file carries the attribute.
- Keep `vertexColors: true` on the flat materials: the baked ambient occlusion keeps parts readable.
- **Compile every mode while the visitor is still on the hero**: set each mode, `renderer.compile(scene, camera)` (or `compileAsync`), and draw one frame of each so textures upload. Without this the first switch to a mode hitched for 1.6 seconds.
- Measure before and after twenty switches. If the frame rate falls, find the cause before patching: ours was not a leak (the program count stayed constant), it was two heavy models costing more than a frame allows.

## Heavy model only where one object is on screen

```js
const phone  = matchMedia('(pointer: coarse)').matches || matchMedia('(max-width: 819px)').matches;   // never loads three.js
const weak   = (navigator.hardwareConcurrency || 8) < 8 || (navigator.deviceMemory || 8) < 8 || !renderer.capabilities.isWebGL2;
const file   = weak ? 'light.glb' : 'heavy.glb';     // teardown: one object fills the stage
const twinFile = 'light.glb';                        // anywhere two or more are drawn, share geometry and textures
```

The teardown ran the 1.66 million-triangle file at a steady 61 fps on a desktop RTX 5090. Two of them cost about 25 ms a frame in every mode, so the two-engine section uses the light file, which still reads well at that size. Measured on one machine: say so, and test what you ship on.

Phones and small screens get the film and a still per section and mode, with the same copy. Software rendering and WebGL failure get a clear message and the stills, not a blank box.

## Teardown

- Slide the section nodes apart **along the object's long axis in manifest order**, strictly end to end, each fully clear of its neighbours with a gap of about 8% of its own length. Check it: project each section's box to the screen and assert that neighbours do not overlap. Sliding by centre distance tangled ours (one section sat inside another).
- Fit the camera to projected bounds: assembled about 60% of the stage width, exploded about 90%.
- A slow idle turn of a few degrees, so it reads as an object. A short light-up when the model first appears, not a pop.
- Click a section for a small spec card; drag turns it, with a movement threshold (6 px) so a click is not a drag.
- Labels are HTML over the canvas, anchored to each section's centre from the manifest.
- An emissive material is off here. If its base colour is hot orange it will read as a flat prop: override it to dark metal and heat it only as a deliberate effect.

## Light it as a product on a dark stage

- **Reflections from a soft, bright studio environment** (three's `RoomEnvironment` through `PMREMGenerator`), not a map of the model's own dark room.
- A strong warm key from the upper front, a cool rim from behind, a low fill, a soft pool of light on the floor, a darker vignette.
- ACES tone mapping (three also has AgX), exposure set by eye (ours 1.15) until painted parts read mid-grey and bolts glint, as they do in `compare_*.jpg`. Those images are Blender's AgX: match what reads, not the pixels.
- Emissive materials from the model arrive switched on. Set their `emissiveIntensity` yourself: 0 where the object is cold.
- Base colour textures in sRGB; roughness, metallic and normal maps not. Ambient occlusion applied once.
- 2x anti-aliasing on a post-processing buffer. 4x froze Chrome for seconds.

## Loading

- The heavy file is tens of megabytes. Stream it with a real progress line.
- Never block the hero's film or still on it.
- Share one geometry and one set of textures between copies of the same model.

## Proof, and when to skip it

A script that drives a real browser through every state (idle, play, each mode, a section click, drag, reset, 390 px wide, reduced motion, no WebGL), saves a screenshot of each and fails on console errors is worth having: ours ran 28 checks. Run it before calling the page done. While the owner is still choosing the look, skip it: make the edit, load the page at desktop and phone width with no console errors, and show them. And whatever the checks say, look at the page yourself.
