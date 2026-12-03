# What we learned building it this way

From three runs in one day: an original jet engine (7 section builders, 252 parts and about 3 million triangles, about 7 hours unattended), a twin-engine jet round it with a 22-second film (6 builders, 34 agents in all of which 28 were inspectors or judges, about 9 hours), and the web page made from the model. These are measurements and mistakes from those runs, not general truths.

## The method

- **Detail is won at the build, the rounds are for the shot.** Across every blind round the judges named light, lens, the big moment and the effects. They never named the modelling. A fresh builder per section, each with numbers, produced detail from round 1.
- **The parts inspector paid for itself before anything was built.** 14 real clashes found in a text file, fixed in minutes.
- **Parallel builders finish fast.** Seven section builders, all done in 59 minutes. The limit was the one GPU they shared for previews, not the agents.
- **Late fixes break neighbours.** A third build inspector, on the final files, found a plug that no longer reached a socket another builder had added, and a framing failure after a lens change. Re-run the build check on what is actually rendered.
- **Pin a flaw to its file by leaving one part out.** Render the same frame with `--parts` listing everything except the suspect. Two minutes.
- **A blind pass is not approval.** It means "ready to show the owner".

## Looking and judging

- **When scores stall, look at what is in the frame before tuning.** Our camera sat 13 to 16 degrees down with a long lens, so the whole background was floor. Lowering it to just above wing level moved the "set" score from 4.5 to 7 and "cold light" from 5 to 7.5 in one round, with no change to the set or the lights.
- **Do not chase a brightness number against the judges' eyes.** Lifting the dark areas to match a measured value produced what a judge called "one flat salmon tone".
- **A "must beat our own earlier shot" check with one judge is noise** (plus or minus a point) and leans toward the tighter close-up. It failed seven rounds running by half a point. Define such a check over two or three judges or leave it out.
- **Judges read frames.** They cannot see how smooth a move is or hear anything. One model that watches video gave a usable motion review of a 22-second clip; it could not hear either. A sound mix always needs a person's ears. Measure it against the picture and the reference in the meantime (when the sound starts and stops against the picture, how much of its energy is bass a phone cannot play), and say plainly that nobody has heard it.
- **Send the owner one thing.** Given a list of files, the owner could not tell which to look at.
- **Send real previews early.** Shown the grey stand-in beside the reference mid-run, the owner's reaction was that the reference looked far more detailed. It was the stand-in.

## Effects and cost

- **A volume is expensive, slices are cheap, and slices face one camera.** A flame as an emission volume cost about 15 seconds a draft frame; 45 see-through slices facing the lens with the same shader cost under 2. But slices are built for one camera direction: seen from behind they failed four different ways. For a new angle, start the effect as a real volume and pay for it.
- **Volumes only in bounded boxes.** A haze box round the shot area, a smoke box low over the floor. Never a world volume.
- **Stagger renders.** Several builders rendering at once on one GPU made frames 20 to 80 times slower. `tools/bl.py` is the queue.
- **Budget re-renders at the slow frames' price.** The frames right after the big moment were the slowest (128 seconds against 24 for a cold frame). A re-render of "just the lit frames" cost more than the whole first render.

## Running unattended

- **Write clock times from `date`, never from memory.** Three log entries had to be corrected.
- **A rules file named CLAUDE.md or AGENTS.md loads into every agent in the folder**, including the blind judges. Name it RULES.md.
- **When the owner says "enough", stop.** A stop rule and the owner can disagree. Report the failed condition plainly and hand them the decision.
- **Ask before a spend the goal did not name**, even inside the cap. We re-rendered 333 frames after a pass to fix an edge in the glow. It was inside the limit and it was the right fix; the owner had not been asked.
- **The reference stays local.** It was used only for side-by-side judging and for the level of finish. Nothing of it was copied, traced, uploaded or packed, and the design was checked as our own (an inspector listed the differences).

## What it cost (one project, late 2026)

| | Time | Credits |
|---|---|---|
| Engine and its 22 s film (8 concept images, 6 flat views, 8 sound clips, two full renders) | about 7 hours unattended | 1,836 |
| Jet and its 22 s film | about 9 hours | 929 |
| Web page (frames for a section that was later dropped) | about 3.5 hours | 124 |

It is not an afternoon. It is a day of machine time that needs a person at about six checkpoints.
