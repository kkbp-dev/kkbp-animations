"""The Build Report (D13, D21): what Set Up made, written into each library as `build-report.json` and
`build-report.md` by Set Up's finish step. Never imports bpy.

It says how many assets each catalog has and how many of them are built, the rest being Stand-ins
(ADR 0016); which entries the Extractor skipped (the Manifest's reasons); which names the Name Tables
didn't know; and how long each step took and how much memory it used.
"""

from __future__ import annotations

import datetime
import json
import time
from pathlib import Path


def make(settings, kind: str, plan: dict, state, library: dict) -> dict:
    """The report of one library after Set Up, from the settings (jobs/driver.Settings), the library's
    plan (as plan.json holds it), Set Up's state (jobs/driver.State) and the library's build.json."""
    built = set(library.get("assets", {}))
    by_catalog: dict[str, list[int]] = {}
    for a in plan["assets"]:
        counts = by_catalog.setdefault(a["catalog"], [0, 0])
        counts[0] += 1
        counts[1] += a["key"] in built
    manifest = _json(Path(settings.bundle) / "manifest.json") or {}
    steps = [{"id": s.id, "status": s.status, "seconds": s.seconds, "peak_gb": s.peak_gb,
              **({"reason": s.reason} if s.reason else {})} for s in (state.steps if state else [])]
    n_built = sum(b for _, b in by_catalog.values())
    return {
        "game": settings.game,
        "kind": kind,
        "nsfw": settings.nsfw,
        "languages": ["en_US", *settings.languages],
        "set_up_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "versions": {"kkbp-animations": settings.extension_version, "blender": settings.blender_version,
                     "kkbp": settings.kkbp_version, "schema": manifest.get("schema_version", "")},
        "library": str(settings.library(kind)),
        "assets": {"planned": len(plan["assets"]), "built": n_built, "stand_ins": len(plan["assets"]) - n_built,
                   "nsfw": plan["counts"]["nsfw"], "height_blends": plan["counts"]["height_blends"]},
        "catalogs": [{"catalog": c, "assets": n, "built": b} for c, (n, b) in sorted(by_catalog.items())],
        "skipped": manifest.get("skipped", []),
        "unknown": [list(u) for u in plan["unknown"]],
        "steps": steps,
        "seconds": round(time.time() - state.started, 1) if state else 0.0,
        "peak_gb": max((s["peak_gb"] for s in steps), default=0.0),
        "disk_gb": {"bundle_folder": _size_gb(Path(settings.bundle)), "library": _size_gb(settings.library(kind))},
    }


def markdown(r: dict) -> str:
    kind = {"pose": "Pose Library", "animation": "Animation Library"}[r["kind"]]
    a = r["assets"]
    lines = [f"# Build Report: {r['game']} {kind}", "",
             f"Set up {r['set_up_at']} with kkbp-animations {r['versions']['kkbp-animations']}, Blender "
             f"{r['versions']['blender']} and KKBP {r['versions']['kkbp']}, in {_duration(r['seconds'])} "
             f"(the most memory a step used: {r['peak_gb']:.1f} GB).", "",
             f"- **{a['planned']} assets**: {a['built']} built, {a['stand_ins']} Stand-ins, built when they are "
             f"applied or with Build in the Asset Browser's context menu.",
             f"- NSFW: {'on' if r['nsfw'] else 'off'}. Tag languages: {', '.join(r['languages'])}.",
             f"- Disk: {r['disk_gb']['library']:.2f} GB of library, {r['disk_gb']['bundle_folder']:.2f} GB of "
             f"Bundle Folder (what assets are built from; the panel can delete it, and Set Up makes it again).", ""]
    lines += ["## Catalogs", "", "| Catalog | Assets | Built |", "|---|---|---|"]
    lines += [f"| {c['catalog']} | {c['assets']} | {c['built']} |" for c in r["catalogs"]]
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
