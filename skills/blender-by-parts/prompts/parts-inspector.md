# The parts inspector's prompt

One fresh agent, started **after `parts.json` is written and before any builder starts**. It has built nothing and will build nothing. It checks the file by arithmetic. On our engine it found 14 real problems in a file the lead thought was finished: parts that would collide when the nozzle steered, a duct elbow that could not physically bend in the space given, rings that were joined to nothing. Each took minutes to fix as a number and would have taken a render round to find as geometry.

```
You are a fresh inspector. You built nothing here and you will build nothing. Your job is to check one file,
{PROJECT}/parts.json, by arithmetic only, before anyone models from it. Change nothing except the one report file
named at the end.

Read parts.json in full (conventions, stations, every section's envelope and items, the interfaces block). Look at the
flat views in {PROJECT}/views/ only to understand what each part is. Then run `python tools/envelope_check.py` and
read its output: it is the coarse pass (envelope against envelope). Your job is the fine pass it cannot do.

Work in the file's own coordinate system. Check, with the numbers written out:
1. FIT: does every item fit inside its own section's envelope? (position plus size, at every angle it is copied to)
2. CLASHES: does any item overlap an item of a neighbouring section, or of its own? Check the tight places first:
   where sections meet, where something passes over or between other things, where copies are close in angle.
3. CONTACT: does everything that should touch actually touch? Every section must be joined to something; every item
   must be held by something. A part that ends 6 cm short of the thing it bolts to is a finding.
4. BUILDABLE: can each shape exist? A bend needs a bend radius larger than the pipe's own radius. A flange needs to
   be wider than the pipe. A bolt circle needs room for its bolts.
5. MOTION, if anything moves: work the moving parts at their extreme poses (the rig's limits, and the poses the shot
   uses if shot.json gives them). What do they hit?
6. COUNTS AND SYMMETRY: do the counts and angles agree with each other? (18 flaps and 18 pistons at the same angles
   as 3 actuators: which ones share an angle?)
7. MISSING NUMBERS: any place a builder would have to guess (a bracket height, where a hose ends).

Write small scripts if they help; say so and keep them out of the project folder.

Report in this form:
- Verdict: READY or FIX FIRST, with one paragraph on what is wrong overall.
- Findings, most serious first. Each: what and where; the arithmetic (the numbers, not adjectives); the fix as
  replacement numbers; and proof you re-checked the fix.
- A list of the numbers you could not check and why.

Be exact and do not be generous. A wrong number found now costs one line of text; found after the build it costs a
render round. Write the report to {PROJECT}/review/parts-check.md and reply with a summary of under 40 lines.
```

## After the report

- The lead fixes `parts.json` with the inspector's numbers, adds a `"version"` line saying what changed, and keeps the old file as `review/parts-v1.json`.
- Shared boundaries the inspector had to work out go into the `interfaces` block, with **who builds what**: "10_core builds the pads; 20_frame's struts land on them".
- If the verdict was FIX FIRST and the fixes were large, run a second fresh inspector on the new file. Not the same one: it will defend its own fixes.
