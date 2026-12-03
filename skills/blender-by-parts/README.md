# Blender by parts

**Claude builds a detailed 3D object in Blender from one file of numbers, with a team of agents. Nobody models by hand.**

This is the method from the video: a jet engine of 252 separate parts and about 3 million triangles, then a jet round it and a 22-second film, built by a lead agent that never models, one builder agent per section, and fresh agents who check and judge the work blind.

It works on anything you can measure: a watch, a robot, a coffee machine, a vehicle.

## What it does

1. **Gallery.** Eight concept images. You pick one.
2. **Flat views and a parts file.** Front, side, top and rear of your pick, then `parts.json`: every part's size, position, material and count.
3. **A check before any building.** A fresh agent checks the parts file by arithmetic. On our engine it found 14 real clashes in a text file.
4. **A team build.** One builder agent per section, all at once, each writing one Python file that Blender runs with no window.
5. **Checks nobody can argue with.** By numbers: does anything float, overlap or leave its space? By eye, blind: fresh agents see your work beside a reference, labelled only A and B, and say which looks like the professional's.
6. **Final frames, on rented GPUs if you want.** Time one frame first, know the bill, zip the code (a few hundred kilobytes, not the model), verify each box's frames, stop each box.

You are asked to look and decide at about six points. The rest runs on its own.

## What to install

| | |
|---|---|
| [Claude Code](https://claude.com/claude-code) | with a plan that can run subagents |
| [Blender](https://www.blender.org/download/) 5.x | written and tested on 5.2.1. You never open its window |
| Python 3.10 or newer, with Pillow | `pip install pillow` |
| ffmpeg | only if your reference is a video |
| An image generator | for the gallery and flat views. Any will do |
| Optional: a GPU rental account | for the final frames of a film. We used Higgsfield's through its MCP |

**Install the skill:** from the repository root run `python install.py` (both skills into `~/.claude/skills/`; `--codex` or `--skills-dir PATH` for elsewhere). Or copy this `blender-by-parts` folder into `~/.claude/skills/` or your project's `.claude/skills/` yourself. Start a new session.

Blender skills for your Blender version help the builders (API changes, lighting, rendering). They are separate from this skill; install a Blender skill pack if you have one you trust.

## The first prompt to type

```
Use the blender-by-parts skill.

Build: an original, fictional espresso machine in brushed steel, about 40 cm tall, sitting on a workshop bench.
It is for: a 10-second turntable film.
Level of finish: product-photo quality, no reference.
Project folder: ./espresso
Blender: on PATH

You are the lead. You do not model. Stop and show me the gallery, the flat views and parts file summary, the first
real part previews, each blind round, and the cost before any rented GPU. No spending without my yes.
```

The longer version, with every checkpoint and spend limit, is in `prompts/lead.md`.

## Try the tools first (two minutes, no agents)

From the skill folder (the one this README is in). Put the test project somewhere of your own, not inside the skills folder:

```
python scripts/new_project.py ~/beacon-test --example
cd ~/beacon-test
python tools/envelope_check.py
python tools/bl.py --log logs/all.log -- --views q_front,side,head --out previews/all/r1
python tools/bl.py --log logs/assembly.log --extra tools/assembly_check.py -- --views none
```

That builds a small beacon from `parts.json` and three part files, renders three previews and checks the assembly by numbers. What the output should look like is in `example/proof/`.

**Check which Blender it used.** The first line `tools/bl.py` prints is the Blender it found. If you have more than one installed, or it finds none, write the full path of the one you want in a file called `blender_path.txt` in the project folder (or set `BLENDER`). The first render on a machine can take a few minutes while the GPU kernels compile; after that each of these takes seconds.

## What is in here

| | |
|---|---|
| `SKILL.md` | the method, step by step. Claude reads this |
| `prompts/` | the lead, a builder and a section brief, the parts inspector, the blind judge |
| `references/` | the parts file format, rented GPUs with measured costs, what we learned |
| `template/` | what every project starts from: `kit.py`, `build.py`, the tools, the farm scripts, `RULES.md`, `SCORE.md` |
| `example/` | the toy beacon, and proof images from running every tool on it |
| `scripts/new_project.py` | copies the template into a new folder |

## Honest limits

- **It is a day, not an afternoon.** Our engine took about 7 hours unattended, the jet and its film about 9.
- **The blind check reads frames.** It cannot watch motion or hear sound. Those are yours to judge.
- **A blind pass means "ready to show you".** It is not approval.
- **The kit's materials are worn metal, paint and rubber, tuned for objects about 1 to 3 metres across.** Other looks (skin, cloth, glass, plants) need their own shaders written by the builders.
- **Tested on Windows with an NVIDIA card.** The kit picks OptiX, CUDA, HIP, oneAPI or Metal, whichever it finds, but only the NVIDIA path has been run. The farm scripts have been run end to end on a local dry run in this packaged form; the versions they were made from rendered two films on eight rented boxes.
- **The reference you measure against is someone's work.** Use it for the level of finish only. Do not copy its design, do not upload it, and credit the artist when you show yours.
