"""Spike: decode every AnimationClip under the given abdata folders and summarise what was found:
clip kinds (legacy, compressed, humanoid/generic), encodings, unresolved bindings, non-Transform
bindings, frame rates, lengths. One bundle at a time; stops if memory runs low.

    python survey_clips.py ABDATA OUT.json DIR [DIR...]
"""
import json, sys, time, traceback
from collections import Counter, defaultdict
from pathlib import Path
import UnityPy
from kkclip import decode, skeleton, crc


def mem_ok():
    info = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
    return info["MemAvailable"] > 2_000_000 and info["SwapFree"] > 6_000_000


abdata = Path(sys.argv[1])
bones, tos = skeleton(abdata / "chara/oo_base.unity3d")
known = {crc(p) for p in bones}
out = {"bundles": {}, "totals": Counter(), "unresolved_examples": {}, "custom_bindings": Counter(), "rates": Counter()}
for d in sys.argv[3:]:
    for path in sorted((abdata / d).rglob("*.unity3d")):
        if not mem_ok():
            print("memory low, stopping at", path); break
        rel = str(path.relative_to(abdata))
        t0 = time.monotonic()
        try:
            env = UnityPy.load(str(path))
        except Exception as e:
            out["bundles"][rel] = {"error": repr(e)}; continue
        info = Counter(); clips = []
        for obj in env.objects:
            if obj.type.name != "AnimationClip":
                if obj.type.name in ("AnimatorController", "AnimatorOverrideController", "MonoBehaviour", "TextAsset"):
                    info[obj.type.name] += 1
                continue
            try:
                c = obj.read()
                info["clips"] += 1
                if c.m_Legacy: info["legacy"] += 1
                if c.m_Compressed: info["compressed"] += 1
                out["rates"][c.m_SampleRate] += 1
                if c.m_MuscleClip.m_Clip.data.m_StreamedClip.curveCount == 0 and len(c.m_ClipBindingConstant.genericBindings) == 0:
                    info["empty"] += 1
                clip = decode(c)
                for k, v in clip.counts.items():
                    if v: info[f"has_{k}"] += 1
                hs = {h for h, a in clip.curves if isinstance(a, int)}
                bad = hs - known
                if bad:
                    info["with_unresolved"] += 1
                    out["unresolved_examples"].setdefault(rel, []).append((c.m_Name, len(bad), len(hs)))
                for h, a in clip.curves:
                    if not isinstance(a, int):
                        out["custom_bindings"][str(a)] += 1
                    elif a == 4:
                        info["euler"] += 1
                if c.m_MuscleClip.m_ValueArrayDelta and len(c.m_ClipBindingConstant.genericBindings) and not hs:
                    info["humanoid_only"] += 1
                clips.append((c.m_Name, round(clip.length * 30), clip.loop, len(hs)))
            except Exception as e:
                info["decode_errors"] += 1
                out["unresolved_examples"].setdefault(rel, []).append(("ERROR", repr(e)[:200]))
        out["bundles"][rel] = {"info": dict(info), "clips": clips, "seconds": round(time.monotonic() - t0, 2)}
        out["totals"].update(info)
        print(rel, dict(info), f"{time.monotonic() - t0:.1f}s", flush=True)
        del env
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=0, default=str)
print("TOTALS", dict(out["totals"]), "custom", dict(out["custom_bindings"]), "rates", dict(out["rates"]))
