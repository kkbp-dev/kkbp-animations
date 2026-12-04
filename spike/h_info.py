"""Spike: the H scene's AnimationInfo lists (h/list/*.unity3d): one row per H position, naming each
character's base and position controllers. Cross-checked with the Studio HAnime pairing."""
import re, sys
from collections import Counter, defaultdict
from pathlib import Path
import UnityPy
from studio_lists import lists

ab = Path(sys.argv[1])
positions = []
for path in sorted((ab / "h/list").glob("*.unity3d")):
    env = UnityPy.load(str(path))
    for o in env.objects:
        if o.type.name != "TextAsset":
            continue
        d = o.read()
        if not d.m_Name.startswith("AnimationInfo"):
            continue
        text = d.m_Script if isinstance(d.m_Script, str) else bytes(d.m_Script).decode("utf-8", "replace")
        for line in text.splitlines():
            cols = line.split("\t")
            if len(cols) < 5 or not cols[1].strip().isdigit():
                continue
            ctrls = []
            for i, c in enumerate(cols):
                if c.startswith("h/anim/") and i + 1 < len(cols) and cols[i + 1].endswith("_base") is False and not cols[i + 1] == "":
                    ctrls.append(cols[i + 1])
            # every h/anim path followed by a controller name
            pairs = [(cols[i], cols[i + 1]) for i, c in enumerate(cols) if c.startswith("h/anim/") and i + 1 < len(cols)]
            over = [c for p, c in pairs if not c.endswith("_base")]
            positions.append({"list": f"{path.name}:{d.m_Name}", "name": cols[0], "id": cols[1], "controllers": over})
print("H positions", len(positions), "by list", Counter(p["list"].split(":")[1] for p in positions))
print("controllers per row", Counter(len(p["controllers"]) for p in positions))
print("examples", [(p["name"], p["controllers"]) for p in positions if len(p["controllers"]) != 2][:12])
game_pairs = {frozenset(p["controllers"]) for p in positions}
# Studio: female and male lists with the same number
studio = defaultdict(dict)
for bundle, name, rows in lists(ab / "studio/info", "HAnime"):
    m = re.match(r"HAnime_(\d+)_(\d+)_(\d+)$", name)
    data = [r for r in rows if r and r[0].isdigit()]
    for r in data:
        ctrl = r[7] or r[5]
        studio[int(m[3])].setdefault(int(m[2]), set()).add(ctrl)
agree, disagree, missing = 0, [], []
for no, cats in studio.items():
    if len(cats) == 2:
        a, b = cats.values()
        found = any(any(x in gp for x in a) and any(y in gp for y in b) for gp in game_pairs)
        if found:
            agree += 1
        else:
            disagree.append((no, cats))
print("Studio female/male lists with one number:", agree, "found together in an AnimationInfo row;", len(disagree), "not", disagree[:6])
studio_ctrls = {c for cats in studio.values() for s in cats.values() for c in s}
game_ctrls = {c for p in positions for c in p["controllers"]}
print("controllers in AnimationInfo but not Studio", len(game_ctrls - studio_ctrls), sorted(game_ctrls - studio_ctrls)[:20])
print("controllers in Studio but not AnimationInfo", len(studio_ctrls - game_ctrls), sorted(studio_ctrls - game_ctrls)[:20])
