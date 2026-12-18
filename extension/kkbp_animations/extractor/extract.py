"""The Extractor's one entry point: a Game install in, a Bundle Folder out (clip-bundle.md).

1. **Lists.** The Source Lists in order (Studio's animations, hand poses and H animations, the maker's
   poses, story mode), each entry a `Draft` naming the game Clips it plays.
2. **Decode.** Each game Clip the drafts name, by bundle; its clip file goes into `clips/` under its
   Content Hash. A bundle the Game's Clip Listing knows (ADR 0018) isn't decoded here: its game Clips take
   their listed records, and only the Clips kept from it are decoded, once the merge has chosen them.
   Bundles are decoded by `Options.decode`, several worker processes in a Build, or here. What each
   bundle gave is kept in a work folder beside the Bundle Folder
   (`extracting/<Bundle Folder's name>/`), so a cancelled run resumes at the next bundle. A finished
   Bundle Folder lends the next run every Clip of a game bundle that hasn't changed (its Manifest's
   sources). With `keep_fresh`, a finished Bundle Folder whose sources, Built-in Cards, extractor and
   options are all unchanged is kept as it is, without decoding or merging again.
3. **Merge.** Clips that move the same become one (ADR 0006, identity.py), the first in list order kept;
   the listing says which listed Clips are one, so only Clips it doesn't know are compared.
4. **Write.** The data files, the Reference Characters, unplayed clip files removed, the Manifest last.

Never imports bpy. UnityPy is loaded only by unity.py.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import pickle
import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from .. import NAME, VERSION
from ..bundle import SCHEMA_VERSION
from ..bundle.hashing import height_blend_hash
from . import clips as clipdec
from . import space
from .drafts import Draft, Members, Skips
from .games import Install, detect
from .hpositions import animation_info, positions as h_positions
from . import listing as listings
from .identity import Merger, Rest
from .maker import maker_poses
from .output import sha256, write_bytes, write_json
from .reader import Origin, Reader
from .skeleton import Skeleton, path_hashes, read_skeleton
from .story import story
from .studio import StudioList

DATA_FILES = ("skeleton", "clips", "blends", "entries", "positions")
# The Manifest's extractor version: the extension's, and the decoder's, so a changed decoder decodes again.
EXTRACTOR_VERSION = f"{VERSION}+decoder.{clipdec.DECODER}"
WORK = "extracting"


class Cancelled(Exception):
    pass


@dataclass
class Options:
    nsfw: bool = False
    # Developer tools only (the Golden Clips): keep just the entries this accepts, and the H Positions
    # with an accepted entry.
    select: Callable[[dict], bool] | None = None
    # The Reference Characters: a function writing both into `characters/` and returning the Manifest's
    # `characters`, or None to leave them out (an unfinished Bundle Folder, for developer tools).
    characters: Callable | None = None
    # Keep a finished Bundle Folder that nothing has changed (fresh()) instead of extracting it again.
    keep_fresh: bool = False
    # Use the Game's Clip Listing (ADR 0018). Developer tools turn it off to compare.
    listing: bool = True
    # Developer tools only: write a Clip Listing here from this extraction (NSFW on, no `select`).
    write_listing: Path | None = None
    # Decodes bundles: called with the Bundle Folder and the DecodeJobs; each job's records end up in the
    # work folder's cache (decode_jobs()). None decodes them here, one after the other.
    decode: Callable[[Path, list["DecodeJob"]], None] | None = None


@dataclass
class DecodeJob:
    """Game Clips of one bundle to decode: the bundle (relative to the game folder), its file's SHA-256, and
    the Clips' path ids."""
    bundle: str
    sha256: str
    path_ids: list[int]


class ListingMismatch(Exception):
    """A Clip the Clip Listing named decoded to another Content Hash: the extraction is done again without it."""


@dataclass
class Result:
    folder: Path
    clips: int
    entries: int
    skipped: dict
    sex_conflicts: int = 0
    reused_bundles: int = 0
    decoded_bundles: int = 0
    notes: list[str] = field(default_factory=list)
    kept: bool = False   # the Bundle Folder was fresh and kept as it was


def work_folder(bundle_folder: Path) -> Path:
    bundle_folder = Path(bundle_folder)
    return bundle_folder.parent / WORK / bundle_folder.name


def fresh(install: Install, bundle_folder, options: Options, *, log: Callable[[str], None] = print) -> dict | None:
    """The Manifest of a finished Bundle Folder that extracting again would write the same, or None: the same
    Game, Schema Version, extractor and options, every source game file the same size and SHA-256, and the
    Reference Characters written from the same Built-in Cards."""
    if options.select is not None or options.characters is None:
        return None
    try:
        manifest = json.loads((Path(bundle_folder) / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (manifest.get("game"), manifest.get("schema_version"), manifest.get("extractor", {}).get("version"),
            manifest.get("options")) != (install.game.id, SCHEMA_VERSION, EXTRACTOR_VERSION, {"nsfw": options.nsfw}):
        return None
    cards = getattr(options.characters, "cards", None)
    if cards is None or {c["sex"]: c["card_sha256"] for c in manifest.get("characters", [])} != cards(install):
        return None
    log(f"checking {len(manifest['sources'])} game files")
    for s in manifest["sources"]:
        path = install.root / Path(*s["path"].split("/"))
        try:
            if path.stat().st_size != s["bytes"] or sha256(path) != s["sha256"]:
                return None
        except OSError:
            return None
    return manifest


def extract(game_folder, bundle_folder, options: Options = Options(), *, log: Callable[[str], None] = print,
            cancel: Callable[[], bool] = lambda: False) -> Result:
    try:
        return _extract(game_folder, bundle_folder, options, log, cancel)
    except ListingMismatch as e:
        log(f"the Clip Listing doesn't match this install ({e}): extracting again without it")
        return _extract(game_folder, bundle_folder, dataclasses.replace(options, listing=False), log, cancel)


def _extract(game_folder, bundle_folder, options: Options, log, cancel) -> Result:
    install = detect(game_folder)
    game = install.game
    out = Path(bundle_folder)
    if options.keep_fresh:
        kept = fresh(install, out, options, log=log)
        if kept is not None:
            log("the Bundle Folder is fresh: kept")
            c = kept["contents"]
            return Result(out, c["clips"], c["entries"], {s["reason"]: s["count"] for s in kept["skipped"]}, kept=True)
    work = work_folder(out)
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    previous = _previous(out)
    (out / "manifest.json").unlink(missing_ok=True)   # unfinished from here until the Manifest is written

    from .bundles import cab_index
    cabs = cab_index([install.assets / Path(*f.split("/")) for f in
                      {game.studio_info, "studio/anime", "studio/base", "h/anim", game.story_animators, "custom"}
                      if (install.assets / Path(*f.split("/"))).is_dir()])
    reader = Reader(install, cabs=cabs)
    try:
        log("reading the Source Lists")
        skips, layers = Skips(), set()
        skel_store = reader.store(game.skeleton_bundle)
        skeleton = read_skeleton(skel_store, game.skeleton_root)
        low_poly = path_hashes(skel_store, game.low_poly_root) - set(skeleton.by_hash)
        studio = StudioList(reader, game)
        drafts: list[Draft] = studio.animations(skips, layers) + studio.hand_poses(skips, layers)
        positions = []
        if options.nsfw:
            lists = studio.h_lists(skips, layers)
            positions = h_positions(lists, game, animation_info(reader, game), skips)
            drafts += [d for p in positions for _, ds in p.states for d in ds]
        drafts += [d for d in maker_poses(reader, game, skips) if options.nsfw or not d.record["nsfw"]]
        tale = story(reader, game, skips, layers)
        shared = [d for d in tale.shared if options.nsfw or not d.record["nsfw"]]
        candidates = [d for d in tale.candidates if options.nsfw or not d.record["nsfw"]]
        drafts += shared + candidates
        reference: list[Draft] = []   # shared states a kept personality entry is compared with, not written
        if options.select is not None:
            keep = {id(d) for d in drafts if options.select(d.record)}
            positions = [p for p in positions if any(id(d) in keep for _, ds in p.states for d in ds)]
            keep |= {id(d) for p in positions for _, ds in p.states for d in ds}
            drafts = [d for d in drafts if id(d) in keep]
            states = {d.record["state"] for d in candidates if id(d) in keep}
            reference = [d for d in shared if id(d) not in keep and d.record["state"] in states]
            shared = [d for d in shared if id(d) in keep]
            candidates = [d for d in candidates if id(d) in keep]
        if layers:
            skips.add("layer", "controller layers besides the base layer", len(layers))
        log(f"{len(drafts)} entries name {len({o for d in drafts for o in d.origins()})} game Clips")

        # --- decode ---------------------------------------------------------------------------------
        sexes: dict[Origin, str] = {}
        conflicts = 0
        for d in drafts + reference:
            for o in d.origins():
                if o not in sexes:
                    sexes[o] = d.sex
                elif sexes[o] != d.sex:
                    conflicts += 1
        by_bundle: dict[str, list[Origin]] = {}
        for o in sexes:
            by_bundle.setdefault(o.bundle, []).append(o)
        clip_dir = out / "clips"
        clip_dir.mkdir(exist_ok=True)
        reader.close()
        _save_skeleton(work, skeleton, low_poly)
        listing = None
        if options.write_listing is not None:
            if not options.nsfw or options.select is not None:
                raise ValueError("a Clip Listing is written from a whole extraction with NSFW")
        elif options.listing:
            listing = listings.shipped(game.id)
            log("using the Clip Listing" if listing else "no Clip Listing for this Game: every Clip is compared")
        known = {r["id"] for b in listing.bundles.values() for r in b["clips"].values() if "id" in r} \
            if listing else set()

        def run(jobs: list[DecodeJob]):
            if not jobs:
                return
            log(f"decoding {sum(len(j.path_ids) for j in jobs)} game Clips of {len(jobs)} bundles")
            if options.decode is not None:
                options.decode(out, jobs)
            else:
                for n, job in enumerate(jobs):
                    log(f"[{n + 1}/{len(jobs)}] {job.bundle}: {len(job.path_ids)} Clips")
                    _decode_job(install, out, job, skeleton, low_poly, cancel)
            if cancel():
                raise Cancelled()

        hashes: dict[str, str] = {}
        listed: dict[Origin, dict] = {}
        jobs = []
        for bundle, origins in sorted(by_bundle.items()):
            if cancel():
                raise Cancelled()
            hashes[bundle] = sha256(install.root / Path(*bundle.split("/")))
            got = _known(work, previous, bundle, hashes[bundle], clip_dir)
            from_listing = listing.records(bundle, hashes[bundle]) if listing else None
            missing = []
            for o in origins:
                pid = str(o.path_id)
                if pid in got:
                    continue
                if from_listing is not None and pid in from_listing:
                    listed[o] = from_listing[pid]
                else:
                    missing.append(o.path_id)
            if missing:
                jobs.append(DecodeJob(bundle, hashes[bundle], missing))
        reused = len(by_bundle) - len(jobs)
        decoded = len(jobs)
        run(jobs)
        records: dict[Origin, dict] = {}
        for bundle, origins in by_bundle.items():
            got = _known(work, previous, bundle, hashes[bundle], clip_dir)
            for o in origins:
                r = got.get(str(o.path_id)) or listed.get(o)
                if r is None:
                    raise RuntimeError(f"{bundle} {o.path_id} wasn't decoded")
                records[o] = r
        for o, r in records.items():
            if r.get("skip"):
                skips.add(r["skip"], f"{o.bundle} {o.path_id} {r.get('name', '')}")
        if listed:
            log(f"{len(listed)} game Clips of {len({o.bundle for o in listed})} bundles from the Clip Listing")
        origin_of: dict[str, Origin] = {}
        for o, r in records.items():
            if "id" in r:
                origin_of.setdefault(r["id"], o)

        def ensure(cid: str) -> Path:
            """The clip file of a Clip, decoded now from a game Clip that has it if it isn't yet."""
            path = clip_dir / f"{cid}.bin"
            if not path.is_file():
                o = origin_of[cid]   # with the other kept Clips of its bundle not decoded yet: one opening
                ids = {o.path_id} | {origin_of[k].path_id for k in kept if origin_of[k].bundle == o.bundle
                                     and not (clip_dir / f"{k}.bin").is_file()}
                _decode_job(install, out, DecodeJob(o.bundle, hashes[o.bundle], sorted(ids)), skeleton, low_poly, cancel)
                if not path.is_file():
                    raise ListingMismatch(f"{o.bundle} {o.path_id} didn't decode to {cid}")
            return path

        # --- merge ----------------------------------------------------------------------------------
        log("telling Clips apart")
        rest = _rest(skeleton)
        loaded: dict[str, dict] = {}

        def load(cid):
            if cid not in loaded:
                if len(loaded) > 256:
                    loaded.clear()
                loaded[cid] = clipdec.read_file(ensure(cid).read_bytes(), frames_of[cid])
            return loaded[cid]

        frames_of = {r["id"]: r["frames"] for r in records.values() if "id" in r}
        merger = Merger(rest, load)
        kept: dict[str, dict] = {}         # clip id -> its clips.json record
        clip_of: dict[Origin, str] = {}
        for n, (o, sex) in enumerate(sexes.items()):
            if n and n % 2000 == 0:
                log(f"  {n}/{len(sexes)} game Clips: {len(kept)} kept, {merger.compared} full comparisons")
                if cancel():
                    raise Cancelled()
            r = records[o]
            if r.get("skip"):
                continue
            origin = {"bundle": o.bundle, "path_id": str(o.path_id), "name": r["name"]}
            if r["id"] in kept:
                clip_of[o] = r["id"]
                if origin not in kept[r["id"]]["origins"]:
                    kept[r["id"]]["origins"].append(origin)
                continue
            key = (sex, r["frames"], r["loop"])
            if r["id"] in known:
                match, fp = merger.find_listed(key, listing.matching(r["id"]), known, lambda: load(r["id"]))
            else:
                match, fp = merger.find(key, load(r["id"]), r["frames"])
            if match is not None:
                clip_of[o] = match
                kept[match]["origins"].append(origin)
                continue
            merger.keep(key, r["id"], fp)
            clip_of[o] = r["id"]
            kept[r["id"]] = {"id": r["id"], "name": r["name"], "sex": sex, "frames": r["frames"], "loop": r["loop"],
                             "tracks": r["tracks"], "floats": r["floats"], "origins": [origin],
                             "dropped": [{"reason": k, "count": v} for k, v in sorted(r["dropped"].items())]}

        # --- entries, Height Blends and positions -----------------------------------------------------
        blends: dict[str, dict] = {}

        def play(parameter, value, item):
            variant = None if parameter is None else {"parameter": parameter, "value": float(value)}
            if isinstance(item, Members):
                ids = [clip_of.get(o) for _, o in item.members]
                if any(i is None for i in ids):
                    return None
                if len(set(ids)) == 1:
                    return {"variant": variant, "clip": ids[0]}
                record = {"members": [{"clip": i, "threshold": float(t)} for (t, _), i in zip(item.members, ids)]}
                if item.other_height is not None:
                    record["other_height"] = float(item.other_height)
                record = {"id": height_blend_hash(record), **record}
                blends.setdefault(record["id"], record)
                return {"variant": variant, "height_blend": record["id"]}
            cid = clip_of.get(item)
            return None if cid is None else {"variant": variant, "clip": cid}

        def plays_of(d: Draft):
            ps = [play(*p) for p in d.plays]
            return None if any(p is None for p in ps) else ps

        shared_plays = {(d.record["state"]): plays_of(d) for d in shared + reference
                        if d.record["controller"] == game.story_controllers[0][0]}
        entries, index_of = [], {}
        dropped_candidates = 0
        candidate_ids = {id(d) for d in candidates}
        for d in drafts:
            if d.record.get("_orphan"):
                continue
            ps = plays_of(d)
            if ps is None:
                skips.add("missing_clip", f"{d.source} {d.record.get('state')}: a Clip it plays was skipped")
                continue
            if id(d) in candidate_ids and shared_plays.get(d.record["state"]) == ps:
                dropped_candidates += 1
                continue
            index_of[id(d)] = len(entries)
            entries.append({**{k: v for k, v in d.record.items() if not k.startswith("_")}, "plays": ps})
        pos_records = []
        for p in positions:
            states = []
            for state, ds in p.states:
                if all(id(d) in index_of for d in ds):
                    states.append({"state": state, "entries": [index_of[id(d)] for d in ds]})
                else:
                    for d in ds:
                        if id(d) in index_of:
                            raise ValueError(f"{d.record['list']} row {d.record['row']}: its Partner was left out")
            if states:
                pos_records.append({"name": p.name, "group": p.group,
                                    "characters": [{"sex": h.sex, "list": h.name} for h in p.lists], "states": states})
        used = {p["clip"] for e in entries for p in e["plays"] if "clip" in p}
        used_blends = {p["height_blend"] for e in entries for p in e["plays"] if "height_blend" in p}
        blends = {k: v for k, v in blends.items() if k in used_blends}
        used |= {m["clip"] for b in blends.values() for m in b["members"]}
        clips_out = [c for c in kept.values() if c["id"] in used]
        missing: dict[str, list[int]] = {}
        for c in clips_out:
            if not (clip_dir / f"{c['id']}.bin").is_file():
                o = origin_of[c["id"]]
                missing.setdefault(o.bundle, []).append(o.path_id)
        run([DecodeJob(b, hashes[b], ids) for b, ids in sorted(missing.items())])
        for c in clips_out:
            if not (clip_dir / f"{c['id']}.bin").is_file():
                o = origin_of[c["id"]]
                raise ListingMismatch(f"{o.bundle} {o.path_id} didn't decode to {c['id']}")
        if options.write_listing is not None:
            log("matching every Clip for the Clip Listing")
            matches = listings.compute_matches({r["id"]: (r["frames"], r["loop"]) for r in records.values() if "id" in r},
                                               load, rest, log=log)
            listings.write(Path(options.write_listing), game.id,
                           {b: (hashes[b], {str(o.path_id): records[o] for o in os}) for b, os in by_bundle.items()},
                           matches)
            log(f"wrote the Clip Listing to {options.write_listing}")

        # --- write ------------------------------------------------------------------------------------
        log(f"writing {len(clips_out)} Clips, {len(entries)} entries")
        write_json(out / "skeleton.json", _skeleton_json(skeleton))
        write_json(out / "clips.json", {"clips": clips_out})
        write_json(out / "blends.json", {"height_blends": list(blends.values())})
        write_json(out / "entries.json", {"entries": entries})
        write_json(out / "positions.json", {"positions": pos_records})
        wanted = {f"{c['id']}.bin" for c in clips_out}
        for f in clip_dir.iterdir():
            if f.name not in wanted:
                f.unlink()
        for f in out.iterdir():
            if f.is_file() and f.name not in {f"{s}.json" for s in DATA_FILES}:
                f.unlink()

        characters, character_files = [], []
        if options.characters is not None:
            characters, character_files = options.characters(install, out / "characters", log)
        sources = sorted(set(reader.read) | {install.root / Path(*b.split("/")) for b in by_bundle} |
                         set(character_files))
        size = sum(f.stat().st_size for f in out.rglob("*")
                   if f.is_file() and f.name != "manifest.json" and "characters" not in f.relative_to(out).parts)
        manifest = {
            "game": game.id, "schema_version": SCHEMA_VERSION, "extractor": {"name": NAME, "version": EXTRACTOR_VERSION},
            "extracted_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "options": {"nsfw": options.nsfw},
            "sources": [{"path": install.relative(p), "bytes": p.stat().st_size,
                         "sha256": hashes.get(install.relative(p)) or sha256(p)} for p in sources],
            "characters": characters,
            "contents": {"bones": len(skeleton.bones), "clips": len(clips_out), "height_blends": len(blends),
                         "entries": len(entries), "positions": len(pos_records), "bytes": size},
            "skipped": [{"reason": k, "count": v} for k, v in sorted(skips.counts.items())],
        }
        if characters:
            write_json(out / "manifest.json", manifest, compact=False)
            shutil.rmtree(work, ignore_errors=True)
        else:
            write_json(work / "manifest.without-characters.json", manifest, compact=False)
        log(f"merged {sum(len(c['origins']) for c in clips_out)} game Clips into {len(clips_out)}; "
            f"{merger.compared} full comparisons; {dropped_candidates} personality states play the shared Clips")
        return Result(out, len(clips_out), len(entries), dict(skips.counts), conflicts, reused, decoded)
    finally:
        reader.close()


# --- decoding, with the work folder's cache -----------------------------------------------------------

SKELETON_FILE = "skeleton.pickle"


def _save_skeleton(work: Path, skeleton: Skeleton, low_poly: set[int]):
    """The skeleton the decoders need, for the worker processes; written by this extraction, read by its workers."""
    write_bytes(work / SKELETON_FILE, pickle.dumps((skeleton, low_poly)))


def decode_jobs(game_folder, bundle_folder, jobs: list[DecodeJob], *, log: Callable[[str], None] = print,
                cancel: Callable[[], bool] = lambda: False):
    """A decode worker's work: each job's game Clips decoded into the Bundle Folder's `clips/` and its
    records into the work folder's cache, where the extraction that started it reads them."""
    install = detect(game_folder)
    out = Path(bundle_folder)
    skeleton, low_poly = pickle.loads((work_folder(out) / SKELETON_FILE).read_bytes())
    for job in jobs:
        if cancel():
            raise Cancelled()
        log(f"  {job.bundle}: {len(job.path_ids)} Clips")
        _decode_job(install, out, job, skeleton, low_poly, cancel)


def _decode_job(install: Install, out: Path, job: DecodeJob, skeleton: Skeleton, low_poly: set[int], cancel):
    work = work_folder(out)
    got = _cached(work, job.bundle, job.sha256)
    got.update(_decode_bundle(install, job.bundle, job.path_ids, skeleton, low_poly, out / "clips", cancel))
    _save_cache(work, job.bundle, job.sha256, got)


def _known(work: Path, previous: dict | None, bundle: str, digest: str, clip_dir: Path) -> dict[str, dict]:
    """What earlier decoding gave a bundle: the last finished Bundle Folder's Clips and this run's cache."""
    return {**_from_previous(previous, bundle, digest, clip_dir), **_cached(work, bundle, digest)}


def _decode_bundle(install: Install, bundle: str, path_ids: list[int], skeleton: Skeleton,
                   low_poly: set[int], clip_dir: Path, cancel) -> dict[str, dict]:
    from .unity import UnityStore

    out = {}
    clip_dir.mkdir(parents=True, exist_ok=True)
    with UnityStore(install.root / Path(*bundle.split("/"))) as store:
        refs = {ref[1]: ref for ref in store.refs("AnimationClip")}
        for path_id in path_ids:
            if cancel():
                raise Cancelled()
            ref = refs.get(path_id)
            if ref is None:
                out[str(path_id)] = {"skip": "missing_clip", "name": ""}
                continue
            tree = store.tree(ref)
            try:
                d = clipdec.decode(tree, skeleton, low_poly)
            except clipdec.Skip as e:
                out[str(path_id)] = {"skip": e.reason, "name": tree.get("m_Name", "")}
                store.forget(ref)
                continue
            store.forget(ref)
            data = d.encode()
            cid = clipdec_hash(data)
            path = clip_dir / f"{cid}.bin"
            if not path.is_file():
                write_bytes(path, data)
            out[str(path_id)] = {"name": d.name, "id": cid, "frames": d.frames, "loop": d.loop,
                                 "tracks": len(d.tracks), "floats": d.float_count, "dropped": dict(d.dropped)}
    return out


def clipdec_hash(data: bytes) -> str:
    from ..bundle.hashing import clip_hash
    return clip_hash(data)


def _cache_path(work: Path, bundle: str) -> Path:
    return work / "decoded" / (bundle.replace("/", "__") + ".json")


def _cached(work: Path, bundle: str, digest: str) -> dict[str, dict]:
    path = _cache_path(work, bundle)
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("sha256") == digest and data.get("extractor") == EXTRACTOR_VERSION:
            return data["clips"]
    return {}


def _save_cache(work: Path, bundle: str, digest: str, clips: dict):
    write_json(_cache_path(work, bundle), {"bundle": bundle, "sha256": digest, "extractor": EXTRACTOR_VERSION,
                                           "clips": clips})


def _previous(out: Path) -> dict | None:
    """A finished Bundle Folder's Manifest and Clips, which the next run reuses where a source is unchanged."""
    try:
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        clips = json.loads((out / "clips.json").read_text(encoding="utf-8"))["clips"]
    except (OSError, ValueError, KeyError):
        return None
    if manifest.get("schema_version") != SCHEMA_VERSION or \
            manifest.get("extractor", {}).get("version") != EXTRACTOR_VERSION:
        return None
    return {"sources": {s["path"]: s["sha256"] for s in manifest["sources"]}, "clips": clips}


def _from_previous(previous: dict | None, bundle: str, digest: str, clip_dir: Path) -> dict[str, dict]:
    if not previous or previous["sources"].get(bundle) != digest:
        return {}
    out = {}
    for c in previous["clips"]:
        if not (clip_dir / f"{c['id']}.bin").is_file():
            continue
        for o in c["origins"]:
            if o["bundle"] == bundle:
                out[o["path_id"]] = {"name": o["name"], "id": c["id"], "frames": c["frames"], "loop": c["loop"],
                                     "tracks": c["tracks"], "floats": c["floats"],
                                     "dropped": {d["reason"]: d["count"] for d in c["dropped"]}}
    return out


# --- the skeleton -------------------------------------------------------------------------------------

def _blender_rest(skeleton: Skeleton):
    t, q, s = skeleton.rest()
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    return space.vector_to_blender(t), space.quaternion_to_blender(q), space.scale_to_blender(s)


def _rest(skeleton: Skeleton) -> Rest:
    t, q, s = _blender_rest(skeleton)
    f32 = lambda a: a.astype(np.float32).astype(np.float64)
    return Rest.of(f32(t), f32(q), f32(s), [b.parent for b in skeleton.bones])


def _skeleton_json(skeleton: Skeleton) -> dict:
    t, q, s = _blender_rest(skeleton)
    return {"root": skeleton.root, "bones": [
        {"name": b.name, "parent": b.parent, "path": b.path, "crc32": b.crc32,
         "translation": [float(x) for x in t[i]], "rotation": [float(x) for x in q[i]], "scale": [float(x) for x in s[i]]}
        for i, b in enumerate(skeleton.bones)]}
