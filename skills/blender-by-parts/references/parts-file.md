# The parts file

`parts.json` is the one file every agent agrees on. The lead writes it from the flat views before anyone models. Builders take every number from it, the kit measures against it, the assembly check reads it, and the web model is cut by its sections later. Where a picture disagrees with it, the file wins: generated flat views never agree with each other exactly, and "the picture" is not something two builders can both be right about.

A working example is `example/parts.json` (a small beacon, three sections). The engine this method was built on had 7 sections, about 60 items and an 11-entry interfaces block, in about 20 KB.

## The top of the file

```json
{
 "name": "what it is, in a line",
 "version": "v2, after the parts inspector: what changed (leave this out until the first fix)",
 "source": "which concept and flat views it was written from, and: where they disagree, THIS FILE wins",
 "units": "metres",
 "root": "BEACON",
 "axis": "Z",
 "origin_height": 0.0,
 "tolerance": 0.002,
 "conventions": {"root_space": "...", "angles": "...", "symmetry": "..."},
 "bounds": {"min": [-0.15, -0.15, 0.0], "max": [0.15, 0.15, 0.6]},
 "stations": {"floor": 0.0, "plate_top": 0.02, "post_top": 0.4},
 "parts": { ... },
 "interfaces": { ... },
 "shot_only_parts": { ... },
 "views": { ... }
}
```

| Key | What it is for |
|---|---|
| `units` | Metres, real size. Always. Shaders, bevels and depth of field all assume it. |
| `root` | Name of the empty every part is parented to. Other tools find the object by it. |
| `axis` | The main axis (`"X"`, `"Y"` or `"Z"`). `kit.lathe`, `ring`, `radial` and `polar` work round it. Pick the axis most of the object turns round: a jet engine is `X`, a lamp post is `Z`. |
| `origin_height` | How far the root sits above the floor (z = 0). |
| `tolerance` | Metres. How far a built part may leave its envelope, and how close two things must be to count as touching. |
| `conventions` | In words: where zero is, which way angles turn, and the symmetry (which things sit at which angles). The symmetry line is where clashes hide: write it out. |
| `bounds` | A box round the whole object in root space. Previews frame it. |
| `stations` | Named positions along the main axis. Items refer to them, and so do people: "the flange at `post_top`". |
| `shot_only_parts` | What parts 80-99 are (set, effects, camera). Built only in shot mode. |
| `views` | Extra preview cameras: `{"head": {"dir": [0.9, -1, 0.3], "zoom": 2.6, "focus": [0, 0, 0.5]}}`. |
| `materials` | Optional: add to or replace the kit's material library, as `kit.worn_metal` arguments. |

## A section

One entry per section; its key is the part's file name without `.py`. Number them in build order: 10-79 are the object, in steps of 5 or 10 so one can be added between.

```json
"20_post": {
 "what": "The post from the boss to the lamp head, with its flange, two clamp bands and the cable.",
 "envelope": {"min": [-0.055, -0.055, 0.05], "max": [0.055, 0.055, 0.4], "r_max": 0.055},
 "material": "gunmetal tube, steel_bare flange and clamps, rubber cable",
 "attaches_to": ["10_base"],
 "items": [
  {"id": "flange", "z": [0.05, 0.062], "r": [0.025, 0.05], "note": "sits on the boss top; 4 bolts at r 0.04, angles 45 + 90k"},
  {"id": "clamps", "count": 2, "z_centres": [0.18, 0.3], "height": 0.014, "r": [0.025, 0.033]}
 ]
}
```

- **`envelope`**: the space this section must stay inside, in root space: `min` and `max` corners, plus optional `r_max` (largest radius from the main axis) and `r_min` (smallest) for sections that wrap round others. A section must satisfy all of them: inside the box **and** between the two radii. It is what lets seven builders work at once without meeting. `kit.report` prints OK or OUT against it at the end of every build (it checks the box and `r_max`).
- **Sections that nest or share space on purpose** are normal: a shell round a core, a sign bolted to the side of a post. Give the outer one an `r_min` where you can. Where two envelopes must overlap (a small part mounted on a bigger one), leave the big one's envelope alone, make the small one's envelope tight round itself, list it in `attaches_to`, and write the shared space into `interfaces` with numbers: who occupies what. `envelope_check.py` will print "share space" for that pair. That line is a place to look, not a failure; the parts inspector checks the items inside it.
- **`attaches_to`**: the sections this one is physically joined to. The assembly check expects these pairs to touch, and treats any other pair passing through each other as something to explain.
- **`items`**: every piece a builder must make, each with an `id`, positions and sizes as numbers, a `count` and angles where it repeats, and a `note` for what numbers cannot say. Field names inside an item are free (`x`, `z`, `r`, `at_r`): builders read them, the tools do not. Be consistent within a file.
- **`what`** and **`material`**: one line each.

How fine should a section be? One builder, one file, about an hour of work: a part of the object that could be lifted out in one piece. Our engine: core casings, internals, frame, tubes, systems (pipes and boxes), nozzle, stand.

## The interfaces block

The numbers at every place two sections meet, and **who builds what**:

```json
"interfaces": {
 "base_to_post": "The boss top is flat at z 0.05 out to r 0.06. The post flange (r 0.05) sits on it. 10_base builds the boss; 20_post builds the flange and its four bolts.",
 "mount_pads": "Six pads at 30 + 60k, each 24 degrees wide (NOT full rings: the tube elbows pass between them). 10_core builds the pads; 20_frame's struts land on them."
}
```

Most real clashes are here. Two builders each assume the other one makes the bracket, or both do. If a later part needs a point from an earlier part at build time (a pivot, anchor points), say which `ctx.shared[...]` key the earlier part leaves it in.

## Writing it from the flat views

The views are pictures of proportions, not drawings with dimensions. You supply one real size and read the rest as ratios.

- **Choose one real dimension** (the object is 2.4 m long; the lamp is 60 cm tall). Everything else scales from it.
- **Read lengths off the side view**: measure positions in pixels along the main axis, divide by the object's pixel length, multiply by the real length. Read radii and widths the same way from the view that shows them square-on (front or top).
- **Round to numbers a person would design with** (0.065, not 0.06473). Round neighbours so they still meet.
- **Count what repeats** (bolts, ribs, tubes, flaps) in the clearest view and write the count and the angles. If two views show different counts, choose the one that divides evenly into the symmetry and say so in a `note`.
- **Side view wins for lengths, front view for what sits at which angle, close-ups for small hardware.** Say which you used where they disagree.
- **Do not copy noise.** A generated view has wobbles and things that could not exist. The file describes the object you intend, not the pixels.

Then, in order:

1. Fix the overall size first (one real number: its length or height), then the stations along the main axis.
2. Lay out the sections and give each an envelope. Envelopes of neighbours meet; they do not need gaps.
3. List items section by section, largest first. Count things in the views (bolts, ribs, tubes) and write the count.
4. Write the symmetry line: what sits at which angles. Check that things at the same angle do not want the same space.
5. Write the interfaces.
6. Where the views disagree, pick one and say so in a `note`.
7. Run `python tools/envelope_check.py`, then hand the file to the parts inspector (`prompts/parts-inspector.md`).

## What the inspector's fixes look like

From the engine's report, to show the kind of thing arithmetic finds:

- A ring sat ahead of a pivot, so when the nozzle tilted 12.65 degrees its front corner swung in to within 0.0004 m of a drum and through that drum's stiffener by 0.020 m. Fix: move the ring 0.12 m aft, onto the part it should have been welded to anyway.
- A tube of radius 0.065 had to rise 0.065 in a right-angle bend: the bend radius equals the tube radius, so the inside wall pinches to nothing. Fix: a reducing elbow, and the brief tells the builder how to sweep it.
- Eighteen pistons at the same angles as three actuators put a piston directly under each actuator, 0.055 m apart where 0.067 was needed. Fix: turn the pistons by half a step.

Each fix is a changed number, a line in `interfaces`, and a `"version"` note at the top of the file.
