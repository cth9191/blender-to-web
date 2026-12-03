# [Project name]: how a pass is decided

Written by the lead **before the first round**, and not changed to fit a result. If the bar has to move, the owner moves it, and the log says when and why.

## The bar

[One or two sentences. Example: "Put beside the reference shot, a viewer puts both in the same league." Or, with no reference: "A product designer would believe this is a photograph of a real object."]

Feel decides. Numbers steer fixes; they do not decide.

## The feel

[One short paragraph in plain words: weight, mood, light, motion. This paragraph is the ONLY description the blind judges get, so it must not say which side is ours or describe our design.]

## Check A: is it built right? (against our own numbers)

Source of truth: `parts.json`. Run by `tools/assembly_check.py` and by a fresh inspector who built nothing, **on the files that are actually rendered** (run it again after any late change: late fixes break neighbours).

| # | Test | Pass |
|---|---|---|
| A1 | Every section inside its envelope | `[part] ... envelope OK` for all |
| A2 | Counts (the ones `parts.json` gives) | exact |
| A3 | Assembly | no open attachment, no floating object, no overlap between sections that do not attach |
| A4 | Moving parts, if any | no part passes through another at the test poses (`POSES=...`) |
| A5 | Our own design | an inspector lists five clear differences from the reference's design; nothing traced |
| A6 | [Anything this object must have: a count, a feature, a cue] | present |

## Check B: the blind check (this is the pass)

Two fresh judges. They built nothing, saw no earlier round, and are not told which side is ours. Each gets only the files `tools/blind_sheet.py` wrote, and the feel paragraph above:
- large pairs at [times]
- the fast moment, frame by frame: [start to end]
- **the whole shot**, every second at 4 frames a second (a pass judged on a handful of stills is not a pass on the shot)

Each answers, in this order:
1. Gut read, before looking closely: which looks like the more expensive piece of work, and by how much? (same league / a step apart / not close)
2. Overall, 1-10 for A and for B.
3. Which is the professional's, and how sure (0-100%)?
4. The three things that give the weaker one away, most damaging first, each as something a builder can act on.
5. The criteria below, 1-10 for A and B.
6. Second by second: where does each one go dead, break or drop in quality?

| # | Criterion | What it is really asking |
|---|---|---|
| B1 | Detail | Does it reward a close look, or go plain when the camera gets near? |
| B2 | Materials | Used, heavy and real, or clean and plastic? |
| B3 | Light | Moody and readable, or just murky? |
| B4 | [Yours: the thing this shot is about] | |
| B5 | Air and lens | Does it feel shot through a camera? |
| B6 | Set | Does the room hold up, or does only the object look finished? |
| B7 | Motion | Does the big moment hit? Does anything move with weight? |

**Pass:** both judges say "same league" or better for ours, **and** rate ours within 1 point of the reference overall, **and** no criterion has ours more than 2 points under. A judge who picks ours as the professional's, or is under 65% sure which is which, counts as a pass from that judge.

**If scores stall for two rounds, change the approach, not the bar.** Look at what is in the frame before tuning anything.

## What this check cannot do, and who covers it

- Judges read frames, not a playing video, and they cannot hear. The owner watches it play and listens.
- Judges tend to be generous, and the test can leak (file names, session names). Name nothing "ours", and tell judges to ignore hints.
- If the reference is a compressed download and ours is a clean render, the test leans our way even after the shared JPEG pass. Say so in every report of a pass.
- A check that compares two of our own versions needs two or three judges; one judge is noise of about plus or minus 1 point.
- **A pass means "ready to show the owner", not "approved".** Their eyes are the last word.

## Guide numbers (not a gate)

[Optional: measurements of the reference that turn "too dark" into a number: brightness at key moments, the dominant colour, when the big moment happens. A row being off is a note, not a failure.]

## The loops

1. **Look first:** the stand-in, the set, the light and the camera at two or three moments, before any detail. The lead and one inspector agree the mood is there.
2. **Section loop (each builder):** preview beside the flat view and the reference, three fix rounds at most.
3. **Round loop (the lead):** draft frames of the whole shot, blind sheets, two fresh judges, fix what gives it away, repeat.
4. **Final:** every frame at final quality, then Check A and Check B once more on the result.

Every round goes in `BUILD-LOG.md` with the sheets, the answers, the numbers and what changed. Clock times come from the `date` command, never from memory.
