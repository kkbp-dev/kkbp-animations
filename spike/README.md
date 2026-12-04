# Phase 1 spike scripts (throwaway)

The scripts behind [docs/design/kk-spike.md](../docs/design/kk-spike.md). They are kept as a reference until the Phase 3 Extractor replaces them, then deleted. They aren't part of the extension, aren't tested, and break the project's rules where that was quicker (they hard-code KK's names, convert axes in several places, and reach into KKBP's private modules).

Run the host scripts with UnityPy from KKBP's dev venv (`../kkbp/importer/.venv/bin/python`), passing the Game's `abdata/` folder. Run the in-Blender scripts (`bl_*.py`) through `blender_run.py`, which gives Blender a throwaway profile holding a copy of KKBP and kills it if memory runs low:

```bash
python3 spike/blender_run.py WORK_DIR spike/bl_compare_local.py CLIP.json CLIP.fbx
```

Everything they write (decoded Clips, Export Bundles, .blend files, renders) is game content: write it outside the repository (ADR 0005).

| Point | Scripts |
|---|---|
| 1 Decoding | `kkclip.py` (the decoder), `peek_clip.py`, `decode_check.py`, `dump_clip.py`, `bl_compare_fbx.py`, `bl_compare_local.py`, `bl_probe.py`, `survey_clips.py` |
| 2 Bone names | `peek_avatar.py`, `decode_check.py`, `unresolved.py` |
| 3 Faceless Export Bundle | `faceless_bundle.py`, `bl_import_bundle.py`, `bl_mats.py`, `bl_render.py` |
| 4 Retarget | `bl_retarget_compare.py`, `bl_render.py` |
| 5 Story mode | `peek_bundles.py`, `controllers.py`, `story.py`, `story_vs_studio.py` |
| 6 H controllers and Partners | `controllers.py`, `studio_lists.py`, `h_pairs.py`, `h_info.py` |
| 7 Male bodies | `male_skeleton.py` |
