#!/bin/bash
# box_run.sh N : on a rented box, render worker N's frames, zip them, upload them, leave a DONE file.
#
# Before this runs, the box has downloaded the package and unpacked it into $WORK (default /tmp/w/job):
#   mkdir -p /tmp/w/job && cd /tmp/w/job && curl -s -o pkg.zip "<pkg_get link>" \
#     && python3 -c "import zipfile;zipfile.ZipFile('pkg.zip').extractall('.')"
# Start it so it survives the remote command returning, with a hard stop so a hung render cannot bill for ever:
#   cd /tmp/w/job && nohup timeout 9000 bash box_run.sh 3 > box.log 2>&1 &
# Then poll for the DONE file (never pgrep/pkill a pattern that appears in your own command line).
#
# Uses only what a bare Blender box has: bash, python3 (zipfile), curl. No zip, no unzip, no ffmpeg needed.
# Settings: WORK (folder), BLENDER (default "blender"), PY (default "python3").
WORK="${WORK:-/tmp/w/job}"
BLENDER="${BLENDER:-blender}"
PY="${PY:-python3}"
N="$1"
cd "$WORK" || exit 2
FRAMES=$("$PY" -c "import json;print(json.load(open('farm_job.json'))['frames']['$N'])")
PUT=$("$PY" -c "import json;print(json.load(open('farm_job.json'))['put'].get('$N',''))")
Q=$("$PY" -c "import json;print(json.load(open('farm_job.json'))['quality'])")
ARGS=$("$PY" -c "import json;print(json.load(open('farm_job.json')).get('build_args','--mode shot'))")
rm -f DONE
date +%s > t0
"$BLENDER" -b --factory-startup --python-exit-code 1 -P build.py -- $ARGS --frames "$FRAMES" --quality "$Q" --out "out_$N" --skip-done > "run_$N.log" 2>&1
echo "blender exit $?" > "status_$N.txt"
"$PY" -c "import zipfile,glob;z=zipfile.ZipFile('out_$N.zip','w',zipfile.ZIP_STORED);[z.write(f) for f in sorted(glob.glob('out_$N/*.png'))];z.close()"
if [ -n "$PUT" ]; then
  curl -s -o /dev/null -w "%{http_code}" -X PUT -H "Content-Type: application/octet-stream" --data-binary "@out_$N.zip" "$PUT" > "put_$N.code"
fi
date +%s > t1
echo "worker $N: $(ls "out_$N" | wc -l) frames, $(cat "status_$N.txt"), upload $(cat "put_$N.code" 2>/dev/null || echo none), $(( $(cat t1) - $(cat t0) )) s" > DONE
cat DONE
