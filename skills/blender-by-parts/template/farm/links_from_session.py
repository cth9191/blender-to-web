"""Pull upload links out of the session's own transcript, so nobody retypes them.

  python farm/links_from_session.py <session.jsonl> pkg=pkg_final.zip 1=out_1.zip 2=out_2.zip > links.json

Specific to one setup: Claude Code (which keeps each session as a .jsonl file) and Higgsfield's `media_upload` tool,
whose result lists, per file, an upload link, a media id and a download link. A link is about two thousand characters,
so reading them back costs context and retyping them invites errors. Ask for all the links in one call, naming each
file, then run this on the session file. It prints {name: {"put": ..., "id": ..., "get": ...}}; copy those into
farm/urls_<job>.json (pkg_put / pkg_get, and out.N.put / out.N.get). On another provider, write the urls file by
whatever means it gives you: the rest of the farm scripts only read that file.
"""
import json, re, sys
key = "upload" + "_url"
want = dict(a.split("=") for a in sys.argv[2:])
found = {}
def walk(o):
    if isinstance(o, dict):
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
    elif isinstance(o, str) and key in o and '"uploads"' in o:
        try: d = json.loads(o)
        except Exception: return
        for u in d.get("uploads", []):
            for n, fn in want.items():
                if "@" + fn + " " in u.get("instructions", ""):
                    found[n] = {"put": u[key], "id": u["media_id"], "get": u["url"]}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if key not in line: continue
    try: walk(json.loads(line))
    except Exception: pass
print(json.dumps(found))
