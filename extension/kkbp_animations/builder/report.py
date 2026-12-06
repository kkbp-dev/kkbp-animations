"""The Build Report (D13, D21): what a Build made and left out, written into the library as
`build-report.json` and `build-report.md` by the Build's finish step. Never imports bpy.

It says how many assets each catalog has and whether its leaf was built, which leaves weren't and why,
which entries the Extractor skipped (the Manifest's reasons), which names the Name Tables didn't know,
and how long each step took and how much memory it used.
"""

from __future__ import annotations

import datetime
import json
import time
from pathlib import Path


def make(request, plan: dict, state) -> dict:
    """The report of a Build, from its request (jobs/driver.Request), its plan (as plan.json holds it) and
    its state so far (jobs/driver.State)."""
    not_built = state.not_built() if state else {}
    by_leaf: dict[str, int] = {}
    for a in plan["assets"]:
        by_leaf[a["leaf"]] = by_leaf.get(a["leaf"], 0) + 1
    root = plan["catalogs"][0].split("/")[0] if plan["catalogs"] else ""
    catalogs = [{"catalog": f"{root}/{leaf[:-len('.blend')]}", "leaf": leaf, "assets": n,
                 "built": leaf not in not_built, **({"reason": not_built[leaf]} if leaf in not_built else {})}
                for leaf, n in sorted(by_leaf.items())]
    manifest = _json(Path(request.bundle) / "manifest.json") or {}
    steps = [{"id": s.id, "status": s.status, "seconds": s.seconds, "peak_gb": s.peak_gb,
              **({"reason": s.reason} if s.reason else {})} for s in (state.steps if state else [])]
    return {
        "game": request.game,
        "kind": request.kind,
        "nsfw": request.nsfw,
        "languages": ["en_US", *request.languages],
        "built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "versions": {"kkbp-animations": request.extension_version, "blender": request.blender_version,
                     "kkbp": request.kkbp_version, "schema": manifest.get("schema_version", "")},
        "library": str(request.library),
        "assets": {"planned": plan["counts"]["assets"], "built": sum(c["assets"] for c in catalogs if c["built"]),
                   "nsfw": plan["counts"]["nsfw"], "height_blends": plan["counts"]["height_blends"]},
        "catalogs": catalogs,
        "not_built": [{"leaf": c["leaf"], "assets": c["assets"], "reason": c["reason"]} for c in catalogs
                      if not c["built"]],
        "skipped": manifest.get("skipped", []),
        "unknown": [list(u) for u in plan["unknown"]],
        "steps": steps,
        "seconds": round(time.time() - state.started, 1) if state else 0.0,
        "peak_gb": max((s["peak_gb"] for s in steps), default=0.0),
        "disk_gb": {"bundle_folder": _size_gb(Path(request.bundle)), "library": _size_gb(Path(request.library))},
    }


def markdown(r: dict) -> str:
    kind = {"pose": "Pose Library", "animation": "Animation Library"}[r["kind"]]
    a = r["assets"]
    lines = [f"# Build Report: {r['game']} {kind}", "",
             f"Built {r['built_at']} with kkbp-animations {r['versions']['kkbp-animations']}, Blender "
             f"{r['versions']['blender']} and KKBP {r['versions']['kkbp']}, in {_duration(r['seconds'])} "
             f"(the most memory a step used: {r['peak_gb']:.1f} GB).", "",
             f"- **{a['built']} of {a['planned']} assets built**, {a['nsfw']} of them NSFW, "
             f"{a['height_blends']} Height Blends.",
             f"- NSFW: {'on' if r['nsfw'] else 'off'}. Tag languages: {', '.join(r['languages'])}.",
             f"- Disk: {r['disk_gb']['library']:.2f} GB of library, {r['disk_gb']['bundle_folder']:.2f} GB of "
             f"Bundle Folder (kept for the next Build; the panel can delete it).", ""]
    if r["not_built"]:
        lines += ["## Not built", "", "| Catalog leaf | Assets | Why |", "|---|---|---|"]
        lines += [f"| {c['leaf']} | {c['assets']} | {_cell(c['reason'])} |" for c in r["not_built"]]
        lines += ["", "Resume in the N-panel builds them again; the log is `build.log` in the Build's folder.", ""]
    lines += ["## Catalogs", "", "| Catalog | Assets |", "|---|---|"]
    lines += [f"| {c['catalog']} | {c['assets']}{'' if c['built'] else ' (not built)'} |" for c in r["catalogs"]]
    lines += [""]
    if r["skipped"]:
        lines += ["## Left out by the Extractor", "", "| Why | How many |", "|---|---|"]
        lines += [f"| {_cell(s['reason'])} | {s['count']} |" for s in r["skipped"]]
        lines += [""]
    if r["unknown"]:
        lines += ["## Names the Name Tables don't know", "",
                  "These assets are named from the game's own text. Reporting them helps the Name Tables.", ""]
        lines += [f"- {_cell(what)}: `{key}`" for what, key in r["unknown"]]
        lines += [""]
    lines += ["## Steps", "", "| Step | Status | Time | Peak memory |", "|---|---|---|---|"]
    lines += [f"| {s['id']} | {s['status']}{f' ({_cell(s['reason'])})' if s.get('reason') else ''} | "
              f"{_duration(s['seconds'])} | {s['peak_gb']:.2f} GB |" for s in r["steps"]]
    return "\n".join(lines) + "\n"


def _cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} s"
    minutes = round(seconds / 60)
    return f"{minutes} min" if minutes < 60 else f"{minutes // 60} h {minutes % 60:02d} min"


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _size_gb(folder: Path) -> float:
    try:
        return round(sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 2**30, 3)
    except OSError:
        return 0.0
