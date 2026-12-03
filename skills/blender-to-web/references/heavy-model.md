# The heavy-model path

For a model that was built for film: millions of triangles, hundreds of objects, materials made of Blender shader nodes. It will not export as it is. A browser cannot run a procedural node tree, and "decimate it until it fits" throws away exactly what made it look good.

What this was measured on: a jet engine of 3.0 million triangles, 252 objects and procedural worn-metal materials, inside a scene of 6.7 million triangles, 650 objects and 109 materials. It shipped as one 1.66 million-triangle file (77 MB, 8 draw calls, 61 fps on a desktop RTX 5090 at 1440x900) and a 328,000-triangle fallback (15 MB). The whole heavy build runs in about 8 minutes on one desktop GPU, with no rentals.

The scripts are in `scripts/`. They read one config, `web.json` (see `web.example.json`).

## 1. Measure by section

```
blender -b SOURCE.blend --factory-startup -P scripts/measure_sections.py -- measure.json
```

Per collection: triangles with modifiers applied, objects, materials, the heaviest objects. Then the materials (procedural or image-based) and every object moved by a driver, constraint, hook or simulation. Ours read: nozzle 727K, systems 630K, frame 546K, core 527K, tubes 329K, internals 240K.

The measure script lists every collection, including ones that will not ship (a set, lights), and counts only the objects directly in each collection; the build takes a section's nested collections too. A collection ships only if `web.json` names it under `sections`.

Two things to take from it. The section list becomes the GLB's node list: the page will move, hide and recolour sections by name, so the sections must be the pieces a person would name. And the heaviest objects are rarely the big shapes; they are bolts, welds and fittings in their hundreds, which is where the look lives too.

## 2. Budgets follow where the file is seen

Do not start from "a web model is 350K triangles". Start from the page:

| Where | How many on screen | What we shipped |
|---|---|---|
| Teardown: one object fills the stage | 1 | heavy, 1.66 million triangles |
| Two engines in the aircraft | 2 | light, 328K each. Two heavy ones cost about 25 ms a frame (about 12 ms each): over the 16.7 ms a frame allows |
| Laptops with built-in graphics | 1 | light |
| Phones | 0 | film and stills. The 3D is never downloaded |

One config makes both: `--scale` multiplies every section's triangle budget, `--px` sets every texture's size and `--normals 0|1` turns the normal map off or on. A light file needs all three (`--scale 0.3 --px 1024 --normals 0`): with fewer triangles but the same textures it is barely smaller. Our heavy file was 77 MB and the light one 15 MB.

## 3. Cut only what cannot be seen

In this order, and stop when under budget:

1. **Faces no ray can reach.** From each face's centre, cast 48 rays spread over the sphere. If every one hits something, nothing can ever see that face: insides of closed parts, backs of plates against walls, geometry buried in other geometry. Test each **section on its own** (`"cull": "section"`), so nothing goes missing when the sections are pulled apart. This removed 476,000 faces from our heavy engine with no visible change. **`"cull": "model"` is only for a model that never comes apart**: it removes faces hidden by other sections, which become holes the moment a teardown separates them, and the assembled comparison images cannot show those holes. Either way, a face seen only through a narrow slot can be missed by 48 rays: look into the slots in the comparison images.
2. **Loose pieces under about 1.5 mm.** Not 3 mm or 4 mm: see the 350K mistake.
3. **Flat over-segmentation.** Dissolve edges between faces that are within 0.6 degrees of flat.
4. **Things that must not ship**: placards, stencils, markings, helpers (`drop_objects`, `drop_materials`).
5. **Decimate, last and lightly, and only sections still over budget.** Weighted: small dense hardware gives triangles up first, structure and hero surfaces keep them (`priority`).

In our heavy file only three of six sections were decimated at all. The light file is what happens when decimation does most of the work: `example/compare_close.jpg` shows a deck's rim going wavy on a toy; on the engine it was bolts and brass fittings vanishing.

**Shading after the clean-up.** Rebuilding a mesh drops any custom normals the source had (a bevel with hardened normals, a weighted-normal modifier), and without them every bevelled flat face shades like a pillow. `build_web_glb.py` re-applies face-weighted normals after the cut. If a part still shades wrongly in the comparison, that is where to look.

## 4. Bake the real materials

The procedural materials are the look: wear on edges, grime in crevices, heat tint. Bake them to textures so the browser shows the same pixels as the film.

- **One unique-UV texture set per section** (a "bake group"): Smart UV Project over the joined section, so every face has its own place in the image. Tiling textures with box projection cannot hold wear that knows where the edges are.
- **Two bakes per group, both as emission**: re-point each material's output at an Emission node fed by whatever drives Base Color, bake EMIT; then feed it (1, roughness, metallic) and bake EMIT again. That reads the node tree's own result exactly, with no lighting mixed in, and gives glTF's layout directly (roughness in green, metallic in blue). A tangent-space normal bake from the bump and bevel nodes is optional (`"normals": true`); our heavy file had one, the light file did not.
- **Join each bake group into one object before baking.** Cycles bakes object by object across the whole image. With over a hundred objects a 4K pass took more than 10 minutes; joined, 7 to 15 seconds. This is the single change that kept the bake on one desktop and off rented machines.
- **Joining changes what a procedural shader sees**, so first write each object's own values into attributes and re-point the nodes: Texture Coordinate > Object becomes an attribute holding each vertex's object-space position, Normal likewise, Object Info > Random becomes one random value per part. `build_web_glb.py` does this for those three; a material that reads something else per object (location, colour, index) needs the same treatment added.
- **Give the hero surface its own texture** (`split_bake`): we gave the nozzle petals their own 4K map so their heat tint survived. `"objects"` entries are **name prefixes** (`"30_lens"` also takes `30_lens_rib_0`). Each split group is one more draw call.
- **What the bake reads, and what it does not.** Only the Principled BSDF's Base Color, Roughness and Metallic (and, with `normals`, the surface normal). Emission, transmission (glass), alpha and anything made by mixing shaders are not carried over. A material with no Principled BSDF at the top of its tree (one hidden inside a node group counts as none) bakes as its emission colour or plain grey; an object with no material bakes grey. Each case prints a warning and is listed in the manifest. Image-textured materials that rely on their own named UV maps are not handled: this path is for procedural materials. Texture coordinates other than Object, Generated and Normal, and per-object inputs other than Random, need the same attribute treatment added.
- **Glowing surfaces**: name the source materials under `emissive`. Their faces get a second material with the same textures and an emissive colour, for the page to drive; it defaults to on in the file, so the page must set its intensity (off where the object is cold). If the same glow lands in two bake groups the second is named `<name>__<group>`.
- **Sizes**: 4K on the sections the eye goes to, 2K elsewhere; WebP inside the GLB (26 MB of textures in our heavy file). The page scaled the 4K maps to 2K on load.

## 5. Ambient occlusion into vertex colours

Bake AO with the whole model present, into a byte colour attribute, exported as `COLOR_0`. Parts sit in each other's shadow with no lightmap and no extra texture. Lift it (we used 0.28 + 0.72 x AO) so nothing goes black. Three's GLTFLoader multiplies vertex colours into the base colour by itself: make sure the page does not also multiply it, and keep it on in the flat-colour view modes so they keep their contact shadows.

## 6. A colour per part

Merging by section destroys part identity: 252 objects become 8 draw calls. Before joining, write one colour per source object to every vertex of that object as a float vector attribute named `_PARTCOLOR` (glTF custom attributes must start with an underscore; turn on the exporter's attribute option). It survives joining, decimation, export and meshopt. The page reads it as `geometry.attributes._partcolor` and can show Blender's random-colour look, or pick parts, without any extra draw call. A stable hash of the object's name gives the same part the same colour in every build.

## 7. One named node per section

```
ROOT
 ├─ core      (extras: order 0, parts 54)   └─ core_mesh
 ├─ frame     (extras: order 2, parts 10)   └─ frame_mesh
 └─ nozzle    (extras: order 5, parts 145)  └─ nozzle_mesh
```

Each section's geometry is in the root's own space, so the page moves the **section node** and leaves the mesh under it alone (after meshopt that mesh node carries a small transform of its own from quantization). The order is the teardown order, and it lives in `extras.order` and in the manifest's `sections_in_order`: the exporter writes the root's children alphabetically, so never rely on child order. Do not sort sections by where their centres are: sections that nest round one axis all have their centre in the middle. Write the order down.

## 8. Compress, describe, prove

```
python scripts/finish.py web.json --source SOURCE.blend
```

- **meshopt** (`EXT_meshopt_compression` with quantization), textures to WebP. In three: `loader.setMeshoptDecoder(MeshoptDecoder)`. No Draco, no KTX2 needed.
- **`manifest.json`**: per file, bytes, triangles, draw calls, materials, textures, attributes; per section, triangles, bounding box and centre in the GLB's own space, order and part count. The page places labels and works out teardown offsets from it.
- **Fresh-import proof.** Blender cannot import meshopt, so the compressed file is decoded and that is imported into an empty scene and counted. `finish.py` stops if a section is missing, a primitive lacks `_PARTCOLOR`, `COLOR_0` is missing, a section is over budget, or the fresh import's triangles and draw calls differ from the file's. It prints the build's warnings again. It processes every `*_raw.glb` in `web_work` unless `--tags` names them: delete stale ones.
- **Side by side.** The original's section collections and each web file, rendered from the same three cameras under the same plain studio light, as `web_out/compare_<view>.jpg`. Plain light on purpose: it shows what the model and textures lost, separately from whatever the page's lighting does later. Glowing materials are rendered switched off, so cold surfaces are compared. When the page looks wrong and this image looks right, the page's lighting is the problem. The images are rendered with Blender's AgX view; use them for what reads and what is lost, not as a pixel target for the page's tone mapping.

Copy to the site only after every check has passed, under temporary names, then swap them in together with the manifest last (`--copy-to`), so a page being reloaded never sees half an update.

## Moving parts

`build_web_glb.py` ships a static model. What we did for an 18-petal nozzle driven by one controller in Blender, for when you need it:

- Sample the controller at a dozen values and record every moving object's matrix at each. An object whose matrix never changes is static.
- Make one armature with a bone per moving object (bind pose = the middle sample), plus a parent bone at any pivot the page should steer.
- Assign each object's vertices to its bone **before** joining for the bake, then join everything into one skinned mesh.
- Key the bones from the samples into one clip, and check the pose error after a fresh import (ours was 5e-6).
- Do not cull hidden faces on moving objects: what is hidden changes as they move.
- Blender drivers, constraints and hooks do not export; the baked clip and the bones are what the browser gets.

That gave one skinned mesh on 108 part bones and a 2-second clip the page plays forward and back, plus a pivot bone the page turns toward the pointer.

## What is still lost

Say it plainly, on the page's own terms and to the owner:

- No ray-traced bounce light: the inside of a cage is flatter than Cycles.
- Fire, smoke and haze do not exist in live 3D. Film carries them.
- Baked colours drift a little: our brass came out pale, the heat tint blotchier, fine brushed streaks mostly gone.
- Thin rods and anything that relied on a shader trick may bake plain.

## The toy proof

`example/` holds the result of running all of this on a 16,092-triangle test object (the toy beacon from the companion build skill, blender-by-parts): 11,881 triangles at `--scale 1` (hidden faces only, nothing decimated) and 5,415 at `--scale 0.3 --px 512`, 4 draw calls each, three named sections with 4, 8 and 17 part colours, and the comparison images. A second agent that had never seen the scripts ran them with its own config (whole-model cull, normal maps, an extra split group) and they ran first time; what it found wrong is fixed or written into this page. It proves the scripts run end to end on Blender 5.2.1. It does not prove timings or quality at engine scale; those numbers above are from the build these scripts were made from.
