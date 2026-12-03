# Rendering the final frames on rented GPUs

A film is hundreds of frames and a lit frame at final quality can take over a minute. One machine does that overnight; eight rented ones do it in about an hour. This works because the scene is code: every box rebuilds the same scene from a few hundred kilobytes of Python and renders its share.

The rule in one line: **time one frame first, zip code not models, verify each box's frames, then stop that box.**

## 1. Time one frame, then do the sum

```
python tools/bl.py --log logs/time_final.log -- --mode shot --frames 200 --quality final --out renders/time
python farm/estimate.py --mix 120:25,408:75 --boxes 8 --rate 98
```

Time the **expensive** kind of frame (the one with the effects on), not the first frame. If frames differ a lot, time one of each kind and use `--mix count:seconds,...`. `estimate.py` prints the wall-clock time and the cost with a 25% margin. Show the owner that number and get a yes before renting. Every rental, every time: an old go-ahead is not a go-ahead for this bill.

Our numbers, for scale (1080p, one RTX PRO 6000 card per box at 98 credits an hour, late 2026):

| Job | Frames | Seconds a frame | Boxes | Time | Cost |
|---|---|---|---|---|---|
| Jet film, 176 samples | 528 | lit about 75, cold about 25 | 8 | 66 min | 869 credits |
| Engine film re-render, 256 samples | 333 lit | 88 to 128 | 8 | 72 min | 952 credits |
| Draft round | 106 | about 10 | 2 | 9 min | about 20 credits |

A rented RTX PRO 6000 rendered at the same speed as a desktop RTX 5090 and gave the same picture (mean difference 0.2 levels of 255), so local and rented frames can be mixed in one shot.

## 2. Pack the code

```
python farm/pack.py final --frames 1-528 --workers 8 --quality final
```

`farm/pkg_final.zip` holds `kit.py`, `build.py`, `parts.json`, `shot.json`, `parts/*.py`, `box_run.sh` and the job file. Ours was about 360 KB. A saved `.blend` of the same scene is hundreds of megabytes, has to be uploaded once per box, and may not open in the box's Blender patch version. `pack.py` refuses `.blend` files and anything over 5 MB for that reason.

This only works if **every frame depends on the frame number alone**: no simulations, no caches, no image textures, nothing random without a fixed seed. That is rule 11 in `RULES.md`, and this is why it is there.

Frames are dealt round-robin (box 1 gets 1, 9, 17, ...) so each box gets cheap and expensive frames alike and they all finish together.

## 3. Rent, start, wait

The steps are the same on any provider. What we measured on Higgsfield's GPU rentals through its MCP:

- **Rent single-card boxes.** Four-card and eight-card boxes sat on "starting" and never came up; single-card boxes start in 10 to 90 seconds. The plan allowed 8 live rentals, so 8 cards was the real ceiling.
- **Pick the Blender image** (`kind: blender_studio`: Blender 5.2, 8 cores, OptiX works). It has no `zip`, `unzip` or `ffmpeg`, and no `/workspace`: use `/tmp`, Python's `zipfile`, and `curl`. That is all `box_run.sh` uses.
- **Getting files in and out.** Ask the provider for upload links in **one batch** (one for the package, one per box for its frames) and save them in `farm/urls_<job>.json` before packing, so the per-box links ride inside the package's job file. Upload links were single-use and a link in a tool result costs thousands of characters of context each, so do not ask twice and do not retype them (`farm/links_from_session.py` pulls them out of the session's own transcript). Only `.zip` uploads were accepted.
- **Start each box** with the three lines at the top of `box_run.sh`: download and unpack the package, then `nohup timeout 9000 bash box_run.sh N > box.log 2>&1 &`. Remote commands that ran longer than about 45 seconds timed out on the client side, so long work must be started in the background.
- **Wait on the `DONE` file**, not on process names. `pgrep -f blender` or `pkill -f` with a pattern that appears in your own command line matches the shell running it.
- **A persistent volume, if the provider has one**, is a second way home: boxes copy frames to it, stop, and one fresh box zips the folder and uploads once. On ours the volume synced when a box stopped, so boxes could not see each other's files while live.
- **A box can die mid-run** (one of eight did, 11 minutes in, frames lost, still billed). Keep each box's share small enough to redo and re-deal a dead box's frames to the others with `pack.py <job>b --frames-file farm/missing_<job>.txt`.
- The first frame on a box is slow (scene build about 47 s, then about 89 s while the GPU kernels compile). `estimate.py --startup` covers it.

## 4. Fetch, verify, stop

```
python farm/fetch.py final renders/final --size 1920x1080
```

For each box it downloads the zip, unpacks it, opens every frame that box owed and checks its size:

```
box 3: 66 of 66 frames verified, 412 MB -> SAFE TO STOP box 3
box 5: 41 of 66 frames verified; missing or bad 25 -> do NOT stop; re-render 201,209,...
```

Stop a box **only after** its line says SAFE TO STOP, because a stopped box's disk is gone. Then stop it **at once**, because it bills by the minute whether or not it is rendering. After the last one, list the account's rentals and confirm none is running. Write what each box cost in the log.

## 5. Before the boxes: try the whole loop on your own machine

`box_run.sh` reads `WORK`, `BLENDER` and `PY` from the environment, so the loop can be proved locally for nothing:

```
python farm/pack.py dry --frames 1-8 --workers 2 --quality draft
mkdir -p farm/box_dry && python -c "import zipfile;zipfile.ZipFile('farm/pkg_dry.zip').extractall('farm/box_dry')"
cd farm/box_dry
WORK="$PWD" BLENDER="<path to blender>" PY=python bash box_run.sh 1
WORK="$PWD" BLENDER="<path to blender>" PY=python bash box_run.sh 2
cd ../..
```

Run every worker you packed: here two. (`box_run.sh` does not read `blender_path.txt`; on a rented box Blender is on PATH, locally pass `BLENDER`.) Then write `farm/urls_dry.json` pointing at the local zips:

```json
{"out": {"1": {"get": "<full path>/farm/box_dry/out_1.zip"}, "2": {"get": "<full path>/farm/box_dry/out_2.zip"}}}
```

and run `python farm/fetch.py dry renders/dry`. It should end with every box SAFE TO STOP and exit 0. A box you did not run, or did not list, shows as "do NOT stop" and fetch exits 1: that is the check working. If the dry run fails, the rented run would have failed too, at a price.

## What the builders cannot use the boxes for

Builders' preview renders all wait in one queue for the one local GPU, and that queue was our bottleneck with five builders. Rented boxes could not take previews (access was through the provider's tool only, with single-use links). The cure is in the briefs: fewer, larger previews per builder, and staggered shot renders. Several builders rendering at once without the queue made frames 20 to 80 times slower.
