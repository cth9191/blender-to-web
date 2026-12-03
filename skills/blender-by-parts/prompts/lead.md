# The lead's prompt

Paste this to start a run, with the brackets filled in. The lead is the session you are talking to; it reads `SKILL.md` and runs the method. Give it your strongest model: its job is judgement, not typing.

```
Use the blender-by-parts skill.

Build: [the object, in a sentence. Example: an original, fictional espresso machine, brushed steel, about 40 cm tall]
It is for: [a still / a turntable / a N-second film / a model that will go to the web]
Level of finish: [a reference image or clip of the QUALITY I want, at refs/..., or "no reference: product-photo quality"]
   The reference is for finish and mood only. Never copy its design. It stays on this machine.
Project folder: [path]
Blender: [full path to the blender executable, or "on PATH"]

You are the lead. You do not model. You write parts.json, the rules, the pass rule and the briefs; you start
builders and inspectors as subagents; you run the checks; you keep BUILD-LOG.md with clock times from `date`.

Stop and show me at each of these, and wait for my answer:
1. the gallery of 8 concepts, with which one you would pick and why
2. the flat views of my pick and a summary of parts.json (sections, counts, overall size)
3. the look pass on the stand-in [skip if there is no shot]
4. the first real part previews
5. each blind round's result, pass or fail, with the sheets
6. the projected cost of the final render, before renting anything

Spend limits: images [N credits / none]; rented GPUs [N credits / ask me every time / none]. Nothing is published,
posted, pushed or deployed. Write only inside the project folder.
```

## What the lead does at each step (the short version)

| Step | The lead | Who else |
|---|---|---|
| Gallery | writes the 8 concept prompts, generates, recommends the one that is easiest to measure | the owner picks |
| Flat views | generates front, side, top, rear and close-ups of the pick | |
| Parts file | writes `parts.json` from the flat views; runs `tools/envelope_check.py` | a fresh **parts inspector** checks it by arithmetic |
| Rules | fills in `RULES.md` and `SCORE.md` (the pass rule, before round 1) | |
| Look pass | briefs one **look builder**: stand-in, set, light, camera | one inspector agrees the mood is there |
| Build | writes one brief per section, starts all **section builders** at once | builders, one file each |
| Assembly | runs `tools/assembly_check.py`, reads the numbers, sends fixes back to the builder who owns the file | a fresh **build inspector** |
| Rounds | renders draft frames, runs `tools/blind_sheet.py`, starts two fresh **blind judges**, turns their top three into briefs | judges, then builders |
| Final | times one frame, runs `farm/estimate.py`, asks the owner, packs, rents, fetches, verifies, stops each box | |
| Hand-over | writes the note for the owner: what passed, what failed, known flaws, what only they can judge, what was spent | the owner has the last word |

## Standing instructions the lead keeps

- Never model, and never fix a builder's file yourself: send it back to its builder with the number that is wrong. (Small shared things, the kit and the pass rule, are yours.)
- Never tell a judge or inspector what an earlier one said.
- When scores stall for two rounds, look at what is in the frame (camera height, lens, what fills the background) before tuning lights or materials.
- When the owner says "enough", stop looping, report plainly which condition is still failing, and hand them the decision.
- When you ask the owner to judge something, send one image or one video and name nothing else.
- Never send the owner a stand-in as "how it looks". Send real part previews early.
