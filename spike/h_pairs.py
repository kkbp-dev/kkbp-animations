"""Spike: how female and male HAnime lists pair up. Each HAnime_<group>_<category>_<no> list is one
H position for one sex; its rows are the position's states. Groups pair by <no> across categories."""
import re, sys, json
from collections import defaultdict, Counter
from studio_lists import lists

info = sys.argv[1]
H = {}
for bundle, name, rows in lists(info, "HAnime"):
    m = re.match(r"HAnime_(\d+)_(\d+)_(\d+)$", name)
    data = [r for r in rows if r and r[0].isdigit()]
    ctrls = {(r[4], r[5], r[6], r[7]) for r in data}
    sexes = {"female" if "/female/" in r[6] else "male" if "/male/" in r[6] else r[6] for r in data}
    H[name] = {"group": m[1], "cat": int(m[2]), "no": int(m[3]), "rows": len(data), "ctrls": ctrls, "sex": sexes,
               "states": [r[8] for r in data], "header": rows[1] if len(rows) > 1 else None}
for kind in ("HAnimeGroup", "HAnimeCategory"):
    for bundle, name, rows in lists(info, kind):
        print(name, [r[:3] for r in rows[:30] if r and r[0].isdigit()])
print("lists", len(H), "rows", sum(h["rows"] for h in H.values()))
print("sexes", Counter(tuple(sorted(h["sex"])) for h in H.values()))
print("group/category -> sex", sorted(Counter((h["group"], h["cat"], tuple(sorted(h["sex"]))) for h in H.values()).items()))
by_no = defaultdict(list)
for n, h in H.items():
    by_no[h["no"]].append(n)
shape = Counter(tuple(sorted((H[n]["cat"], tuple(sorted(H[n]["sex"]))) for n in names)) for names in by_no.values())
print("per <no>: lists", Counter(len(v) for v in by_no.values()))
for k, v in sorted(shape.items(), key=lambda kv: -kv[1])[:20]:
    print("  ", v, k)
# Do paired lists have the same states in the same order?
same, diff = 0, []
for no, names in by_no.items():
    f = [n for n in names if H[n]["sex"] == {"female"}]
    m = [n for n in names if H[n]["sex"] == {"male"}]
    for a in f:
        for b in m:
            if H[a]["states"] == H[b]["states"]:
                same += 1
            else:
                diff.append((a, b, H[a]["states"][:4], H[b]["states"][:4]))
print("female/male pairs with identical state lists", same, "differing", len(diff), diff[:5])
# controller numbering: female khh_f_48 vs male khh_m_48
num = Counter()
for no, names in by_no.items():
    cs = {n: {c[3] for c in H[n]["ctrls"]} for n in names}
    fs = {re.sub(r"_[fm]_", "_x_", c) for n in names if H[n]["sex"] == {"female"} for c in cs[n]}
    ms = {re.sub(r"_[fm]_", "_x_", c) for n in names if H[n]["sex"] == {"male"} for c in cs[n]}
    num["same controller number" if fs and fs == ms else "female only" if not ms else "male only" if not fs else "different"] += 1
print(num)
print("---- details")
for no, names in sorted(by_no.items()):
    cats = {H[n]["cat"] for n in names}
    if cats & {6, 9, 13, 16} or any(H[n]["sex"] == {""} for n in names):
        for n in names:
            print(no, n, H[n]["sex"], H[n]["rows"], sorted({c[3] for c in H[n]["ctrls"]}), H[n]["states"][:3], H[n]["header"][4:9] if H[n]["header"] else None)
for no, names in by_no.items():
    cs = {n: {c[3] for c in H[n]["ctrls"]} for n in names}
    fs = {re.sub(r"_[fm]_", "_x_", c) for n in names if H[n]["sex"] == {"female"} for c in cs[n]}
    ms = {re.sub(r"_[fm]_", "_x_", c) for n in names if H[n]["sex"] == {"male"} for c in cs[n]}
    if fs and ms and fs != ms:
        print("different controller numbers:", no, names, cs)
