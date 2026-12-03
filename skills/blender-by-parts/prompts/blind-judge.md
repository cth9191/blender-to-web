# The blind judge's prompt

Two fresh agents each round, started separately, each given the same files and this prompt. They built nothing, saw no earlier round, and are not told which side is ours. Make the sheets with `tools/blind_sheet.py` first; the key file stays with the lead.

```
You are a fresh judge for a blind side-by-side of two {WHAT: e.g. "22-second CG shots of a machine being tested"}.
You build nothing and change nothing except the one report file named at the end. You have not seen either before.

One of the two, A or B, is an established professional's finished work. The other is a candidate trying to be in
the same league. You are NOT told which is which, and the two show different designs on purpose: do not mark either
down for not looking like the other. Judge the level of the work, not the subject. Both were brought to the same
delivery quality, and the same areas are blacked out on both.

The feel both are after: "{THE FEEL PARAGRAPH FROM SCORE.md, word for word}"

Open ONLY these files, all of them, in this order. Every file has A on the left and B on the right. Do not open,
list or search any other file or folder: other files would tell you which is which and spoil the test. Ignore any
hint about which is which from file names, folder names, your own session name or anything other than the pictures.

1) Large stills (for detail, materials and light):
{LIST OF pair_*.jpg, full paths}
2) The fast moment, frame by frame (time is printed on each row):
{LIST OF strip_*.jpg}
3) The whole shot at 4 frames a second, one file per second. Read them in order like a film strip and follow the
   motion from row to row and file to file:
{LIST OF sec_*.jpg}

Answer in this order:
1. GUT READ, before looking closely: which one looks like the more expensive piece of work, and by how much?
   Choose one: "same league" / "a step apart" / "not close".
2. OVERALL, 1-10 for A and for B.
3. Which one is the professional's, and how sure are you (0-100%)? Say what tipped you.
4. THE THREE THINGS THAT GIVE THE WEAKER ONE AWAY, most damaging first. Each must be something a 3D artist can act
   on: name the time(s), the thing, and the direction and rough amount of the fix.
5. Score A and B, 1-10 each, on:
{THE CRITERIA TABLE FROM SCORE.md, one line each with its question}
6. THE WHOLE SHOT, second by second: for each of A and B, name any stretch where it goes dead (nothing changes),
   breaks (a jump, a pop, something appearing or vanishing wrongly) or drops in quality. Give the times.
7. Anything in either that looks like a mistake (parts passing through each other, something floating, a flat disc
   where there should be depth, a straight edge in smoke or glow, banding, noise, flicker between rows).

Be blunt and specific. Do not be generous: a pass that the owner then rejects wastes more time than a fail. You are
judging frames, not a playing video: say at the end what you could not judge from frames.

Write your answers to {PROJECT}/review/{ROUND}-judge-{a|b}.md and reply with the same content in under 60 lines.
```

## The pass rule (copy it into SCORE.md before round 1; do not adjust it afterwards)

**Pass:** both judges say "same league" or better for ours, **and** rate ours within 1 point of the reference overall, **and** no criterion has ours more than 2 points under. A judge who picks ours as the professional's, or is under 65% sure which is which, counts as a pass from that judge.

## Running a round

1. Render draft frames of the whole shot (every 6th frame gives 4 a second at 24 fps, plus every 2nd frame through the fast moment).
2. `python tools/blind_sheet.py --ours renders/roundN --theirs refs/<reference> --name roundN --times ... --strip ... --whole 4`
3. Start two judges with the file list from `review/blind/roundN/`. Do not give them the key, the render folder, earlier answers or build notes.
4. Read the key. Log both answers in full, the scores, and whether the rule passed.
5. Fail: the two judges' "three things" are the next briefs. Send each to the builder who owns that file. Then a new round with **new** judges.
6. Pass: it means "ready to show the owner". Send them one video.

## Things that go wrong

- **It leaks.** A rules file named CLAUDE.md or AGENTS.md loads itself into the judges. Judges can see file paths and session names. Name nothing "ours", keep the key outside the sheet folder (the tool refuses otherwise), and tell judges to ignore hints (the prompt does).
- **Stills are not the shot.** A pass judged on a handful of stills was thrown out as not being a pass on the shot, and the round had to be run again. Give judges every second from round 1.
- **The test leans your way** when the reference is a compressed download and yours is a clean render. The shared JPEG pass narrows it; it does not close it. Say so when you report a pass.
- **Judges cannot see motion or hear.** How smooth a camera move is, the weight of a moving part, whether a hit reads as a jolt or a glitch, and all sound are for the owner.
- **Judges and the owner can disagree.** Ours kept marking a green flash and a white-out frame as errors; the owner had asked for both. The owner's eyes win.
- **One judge is noise.** A comparison judged by one agent moved by a point either way between identical rounds and cost five extra rounds. Use two, and never define a pass on a single judge.
- **Judges flag shot craft, not modelling.** In every round ours named light, lens, the big moment and the effects; never the model. Detail is won at the build; the rounds are for the shot.

## The build inspector (Check A), a different fresh agent

Not blind and not about feel: it checks the build against `parts.json`. Give it `SCORE.md`'s Check A table, the output of `tools/assembly_check.py`, clay previews from four sides, and the flat views. It lists each test as pass or fail with the evidence, traces how each section is held to the next, and lists five clear differences from the reference's design. Run it again on the final files: on our jet a third inspector, on the build that was actually rendered, found two real failures the first two could not have seen, because late fixes had broken a neighbour.
