"""The driver, with its steps faked: Set Up's steps, builds of some assets or whole catalogs, what Set Up
keeps of a library's built assets, the queue's order, cancelling and stopping, and Blender's preferences
kept in the builds folder (D21, ADR 0016)."""

import json
import os
from pathlib import Path

from kkbp_animations.builder import report
from kkbp_animations.jobs import driver
from kkbp_animations.jobs.driver import Driver, Item, Settings
from kkbp_animations.jobs.memory import Limits


def plan(kind="pose", extra=()):
    """Two leaves: Standing in two files (150 assets), Sitting in one (3)."""
    assets = [{"key": f"s{i}", "clip": f"c{i}", "leaf": "SFW/Standing.blend",
               "file": f"SFW/Standing/{i // 100 + 1:02d}.blend", "catalog": f"KKBP {kind}/SFW/Standing",
               "name": f"Stand {i}", "sex": "female"} for i in range(150)]
    assets += [{"key": f"t{i}", "clip": f"d{i}", "leaf": "SFW/Sitting.blend", "file": "SFW/Sitting/01.blend",
                "catalog": f"KKBP {kind}/SFW/Sitting", "name": f"Sit {i}", "sex": "female"} for i in range(3)]
    assets += list(extra)
    return {"kind": kind, "game": "KK", "catalogs": sorted({a["catalog"] for a in assets}),
            "unknown": [["studio", "1/2/3"]], "counts": {"assets": len(assets), "nsfw": 0, "height_blends": 2},
            "assets": assets}


def settings(tmp_path, **kw) -> Settings:
    return Settings(game="KK", game_folder=str(tmp_path / "game"), output=str(tmp_path / "out"), blender="blender",
                    python="python", site=["/site"], kkbp_module="bl_ext.user_default.kkbp", kkbp_version="2026.12.3",
                    blender_version="5.2.2", extension_version="0.1.0", parent_pid=os.getpid(), **kw)


class FakeRun:
    """Stands in for run_watched: writes what each real step would, records it, and fails or cancels
    where told to."""

    def __init__(self, s: Settings, fail=(), cancel_at=None, plans=None, on=None):
        self.s, self.fail, self.cancel_at = s, set(fail), cancel_at
        self.plans = plans or {"pose": plan("pose"), "animation": plan("animation")}
        self.on = on or {}
        self.steps, self.cmds, self.envs = [], {}, {}

    def __call__(self, cmd, limits, *, stop, notice, env=None, **popen):
        step = self.step_of(cmd)
        self.steps.append(step)
        self.cmds[step], self.envs[step] = cmd, env
        if step in self.on:
            self.on[step]()
            if stop():   # as run_watched would see it
                return -9, 0, "cancelled"
        if step == self.cancel_at:
            driver.cancel(self.s.folder)
            assert stop()
            return -9, 0, "cancelled"
        if step in self.fail:
            return 1, 0, ""
        arg = lambda name: Path(cmd[cmd.index(name) + 1])
        result = {}
        if step == "extract":
            self.s.bundle.mkdir(parents=True, exist_ok=True)
            (self.s.bundle / "manifest.json").write_text(json.dumps(
                {"options": {"nsfw": "--nsfw" in cmd}, "schema_version": "0.3",
                 "skipped": [{"reason": "layer", "count": 3}]}))
        elif step.startswith("plan:"):
            arg("--out").write_text(json.dumps(self.plans[step.split(":")[1]]))
        elif step == "stage":
            (arg("--work") / "stage.blend").write_bytes(b"stage")
        elif step.startswith("library:"):
            carry = json.loads(arg("--carry").read_text())
            p = json.loads(arg("--plan").read_text())
            files = {}
            for a in p["assets"]:
                f = files.setdefault(a["file"], {"stand_ins": 0, "built": []})
                if a["key"] in carry:
                    f["built"].append(a["key"])
                else:
                    f["stand_ins"] += 1
            for file in files:
                (arg("--library") / file).parent.mkdir(parents=True, exist_ok=True)
                (arg("--library") / file).write_bytes(b"file")
            result = {"files": files}
        elif step.startswith("build:"):
            self.keys = getattr(self, "keys", {})
            self.keys[step] = json.loads(arg("--keys").read_text())
        (self.s.folder / driver.RESULT_FILE).write_text(json.dumps(result))
        return 0, 2**30, ""

    @staticmethod
    def step_of(cmd):
        if "extract" in cmd:
            return "extract"
        if "plan" in cmd:
            return f"plan:{cmd[cmd.index('--kind') + 1]}"
        if "finish" in cmd:
            return "finish"
        if "stage" in cmd:
            return "stage"
        kind = "pose" if cmd[cmd.index("--library") + 1].endswith("Poses") else "animation"
        if "library" in cmd:
            return f"library:{kind}"
        return f"build:{kind}:{cmd[cmd.index('--file') + 1]}"


def serve(s: Settings, *items: Item, **kw):
    for item in items:
        driver.enqueue(s, item)
    fake = FakeRun(s, **kw)
    results = Driver(s.folder, run=fake, extract_limits=Limits(3.0), build_limits=Limits(8.0)).serve()
    return results, fake


SETUP_STEPS = ["extract", "plan:pose", "plan:animation", "stage", "library:pose", "library:animation", "finish"]


def setup(tmp_path, **kw):
    s = settings(tmp_path, **kw)
    serve(s, Item("setup"))
    return s


# --- Set Up -----------------------------------------------------------------------------------------

def test_set_up_extracts_plans_both_kinds_stages_and_writes_both_libraries(tmp_path):
    s = settings(tmp_path)
    (results,), fake = serve(s, Item("setup"))
    assert fake.steps == SETUP_STEPS and results["status"] == "done"
    for kind in driver.KINDS:
        assert json.loads((s.library(kind) / driver.LIBRARY_STATE).read_text())["assets"] == {}
        assert (s.library(kind) / "SFW/Standing/02.blend").is_file()
    assert (s.folder / "stage.blend").is_file() and not list((s.folder / driver.QUEUE).glob("*.json"))
    assert driver.result(s.folder, results["id"])["status"] == "done"


def test_set_up_again_keeps_the_plans_and_the_stage(tmp_path):
    s = setup(tmp_path)
    (r,), fake = serve(s, Item("setup"))
    assert fake.steps == ["extract", "library:pose", "library:animation", "finish"]


def test_another_language_plans_again_but_keeps_the_stage(tmp_path):
    s = setup(tmp_path)
    s.languages = ["fr_FR"]
    _, fake = serve(s, Item("setup"))
    assert fake.steps == ["extract", "plan:pose", "plan:animation", "library:pose", "library:animation", "finish"]
    assert "--language=fr_FR" in fake.cmds["plan:pose"]


def test_a_failed_set_up_step_fails_the_item(tmp_path):
    s = settings(tmp_path)
    (r,), fake = serve(s, Item("setup"), fail=["stage"])
    assert r["status"] == "failed" and "stage" in r["message"] and fake.steps[-1] == "stage"


# --- building ---------------------------------------------------------------------------------------

def test_a_build_makes_only_the_files_holding_its_assets(tmp_path):
    s = setup(tmp_path)
    (r,), fake = serve(s, Item("build", kind="pose", keys=["s3", "s120", "s121"]))
    assert fake.steps == ["build:pose:SFW/Standing/01.blend", "build:pose:SFW/Standing/02.blend"]
    assert fake.keys["build:pose:SFW/Standing/02.blend"] == ["s120", "s121"]
    assert r["status"] == "done" and sorted(r["built"]) == ["s120", "s121", "s3"]
    state = json.loads((s.library("pose") / driver.LIBRARY_STATE).read_text())
    assert state["assets"]["s120"]["file"] == "SFW/Standing/02.blend"
    assert json.loads((s.library("animation") / driver.LIBRARY_STATE).read_text())["assets"] == {}


def test_a_catalog_build_builds_what_isnt_built_yet(tmp_path):
    s = setup(tmp_path)
    serve(s, Item("build", kind="pose", keys=["t1"]))
    (r,), fake = serve(s, Item("build", kind="pose", leaves=["SFW/Sitting.blend"]))
    assert fake.keys == {"build:pose:SFW/Sitting/01.blend": ["t0", "t2"]} and r["already"] == 1


def test_a_failed_file_leaves_its_assets_stand_ins_and_the_build_carries_on(tmp_path):
    s = setup(tmp_path)
    (r,), fake = serve(s, Item("build", kind="pose", keys=["s1", "t1"]), fail=["build:pose:SFW/Standing/01.blend"])
    assert r["status"] == "failed" and r["built"] == ["t1"] and list(r["failed"]) == ["s1"]
    assert list(json.loads((s.library("pose") / driver.LIBRARY_STATE).read_text())["assets"]) == ["t1"]


def test_a_build_needs_set_up_and_one_that_is_up_to_date(tmp_path):
    s = settings(tmp_path)
    (r,), fake = serve(s, Item("build", kind="pose", keys=["s1"]))
    assert r["status"] == "failed" and r["message"] == "run Set Up first" and fake.steps == []
    s = setup(tmp_path)
    s.blender_version = "5.3.0"
    (r,), fake = serve(s, Item("build", kind="pose", keys=["s1"]))
    assert r["status"] == "failed" and "run Set Up again" in r["message"] and fake.steps == []


def test_set_up_keeps_built_assets_whose_motion_is_unchanged(tmp_path):
    s = setup(tmp_path)
    serve(s, Item("build", kind="pose", keys=["s1", "t0"]))
    renamed = plan("pose")
    renamed["assets"][1]["name"] = "Stand one"           # relabelled, still built
    renamed["assets"][150]["clip"] = "other"             # another Clip: a Stand-in again
    s.languages = ["fr_FR"]
    (result,), fake = serve(s, Item("setup"), plans={"pose": renamed, "animation": plan("animation")})
    assert result["kept"] == {"pose": 1, "animation": 0} and result["reverted"] == {"pose": 1, "animation": 0}
    carry = json.loads((s.folder / "pose" / "carry.json").read_text())
    assert carry == {"s1": {"file": "SFW/Standing/01.blend", "name": "Stand 1"}}
    state = json.loads((s.library("pose") / driver.LIBRARY_STATE).read_text())
    assert state["assets"] == {"s1": {"file": "SFW/Standing/01.blend", "name": "Stand one",
                                      "motion": state["assets"]["s1"]["motion"]}}


def test_a_new_stage_makes_every_asset_a_stand_in_again(tmp_path):
    s = setup(tmp_path)
    serve(s, Item("build", kind="pose", keys=["s1"]))
    s.kkbp_version = "2027.1.1"
    _, fake = serve(s, Item("setup"))
    assert "stage" in fake.steps and json.loads((s.folder / "pose" / "carry.json").read_text()) == {}


def test_leaf_counts_and_estimates_say_what_building_the_rest_takes():
    built = {"assets": {"s0": {}, "s1": {}, "t0": {}}}
    counts = driver.leaf_counts(plan(), built)
    assert counts == {"SFW/Standing.blend": (150, 2, 2), "SFW/Sitting.blend": (3, 1, 1)}
    seconds, gb = driver.estimate("pose", 148, 2)
    assert seconds == 148 * driver.SECONDS_PER_ASSET["pose"] + 2 * driver.SECONDS_PER_FILE
    assert gb == 148 * driver.GB_PER_ASSET["pose"]
    assert driver.estimate("animation", 0, 0) == (0.0, 0.0)


def test_a_postures_leaf_covers_its_subcatalogs():
    """ADR 0025: SFW/Standing.blend builds all of Standing, so a tick or a queued Build from before still does."""
    assert driver.covers("SFW/Standing.blend", "SFW/Standing.blend")
    assert driver.covers("SFW/Standing.blend", "SFW/Standing/Idle.blend")
    assert not driver.covers("SFW/Standing/Idle.blend", "SFW/Standing.blend")
    assert not driver.covers("SFW/Stand.blend", "SFW/Standing/Idle.blend")
    counts = {"SFW/Standing/Idle.blend": (10, 2, 1), "SFW/Standing/Talk.blend": (5, 5, 0), "SFW/Sitting.blend": (3, 0, 1)}
    assert driver.leaf_total(counts, "SFW/Standing.blend") == (15, 7, 1)
    assert driver.leaf_total(counts, "SFW/Standing/Talk.blend") == (5, 5, 0)
    assert driver.leaf_total(counts, "SFW/Lying.blend") == (0, 0, 0)


def test_a_library_made_before_stand_ins_is_replaced_only_when_asked(tmp_path):
    s = settings(tmp_path)
    old = s.library("pose")
    (old / "SFW").mkdir(parents=True)
    (old / "SFW/Standing.blend").write_bytes(b"old leaf")
    (old / driver.LIBRARY_STATE).write_text(json.dumps({"leaves": {"SFW/Standing.blend": {"assets": 150}}}))
    (r,), fake = serve(s, Item("setup"))
    assert r["status"] == "failed" and "before Stand-ins" in r["message"] and fake.steps == []
    (r,), fake = serve(s, Item("setup", replace_old=True))
    assert r["status"] == "done" and not (old / "SFW/Standing.blend").exists()
    assert (old / "SFW/Standing/01.blend").is_file()


# --- the queue --------------------------------------------------------------------------------------

def test_an_apply_goes_first_and_the_rest_in_order(tmp_path):
    s = setup(tmp_path)
    a = Item("build", kind="pose", keys=["s1"], created=1.0)
    b = Item("build", kind="pose", keys=["s2"], created=2.0)
    c = Item("build", kind="animation", keys=["t0"], apply=True, parent_pid=os.getpid(), created=3.0)
    results, fake = serve(s, a, b, c)
    assert [r["id"] for r in results] == [c.id, a.id, b.id]


def test_an_apply_of_a_blender_that_is_gone_is_dropped(tmp_path):
    s = setup(tmp_path)
    stale = Item("build", kind="pose", keys=["s1"], apply=True, parent_pid=2**22 + 12345)
    results, fake = serve(s, stale)
    assert fake.steps == [] and driver.result(s.folder, stale.id)["status"] == "dropped"


def test_cancelling_an_item_moves_on_to_the_next(tmp_path):
    s = setup(tmp_path)
    a, b = Item("build", kind="pose", keys=["s1"], created=1.0), Item("build", kind="pose", keys=["t1"], created=2.0)
    for item in (a, b):
        driver.enqueue(s, item)
    fake = FakeRun(s, on={"build:pose:SFW/Standing/01.blend": lambda: driver.cancel(s.folder, a.id)})
    results = Driver(s.folder, run=fake).serve()
    assert [r["status"] for r in results] == ["cancelled", "done"]
    assert not (s.folder / f"cancel-{a.id}").exists()


def test_cancel_all_empties_the_queue(tmp_path):
    s = setup(tmp_path)
    a, b = Item("build", kind="pose", keys=["s1"], created=1.0), Item("build", kind="pose", keys=["t1"], created=2.0)
    results, fake = serve(s, a, b, cancel_at="build:pose:SFW/Standing/01.blend")
    assert [r["status"] for r in results] == ["cancelled", "cancelled"] and driver.queued(s.folder) == []


def test_the_driver_stops_when_blender_is_gone_and_leaves_the_queue(tmp_path):
    s = setup(tmp_path)
    s.parent_pid = 2**22 + 12345   # no such process
    item = Item("build", kind="pose", keys=["s1"])
    results, fake = serve(s, item)
    assert results == [] and fake.steps == [] and [i.id for i in driver.queued(s.folder)] == [item.id]


def test_one_driver_at_a_time(tmp_path):
    s = setup(tmp_path)
    driver.enqueue(s, Item("build", kind="pose", keys=["s1"]))
    (s.folder / driver.LOCK_FILE).write_text(str(os.getppid()))   # a live process holds it
    assert Driver(s.folder, run=FakeRun(s)).serve() == [] and driver.running(s.folder)
    (s.folder / driver.LOCK_FILE).write_text(str(2**22 + 12345))  # a driver that died
    assert len(Driver(s.folder, run=FakeRun(s)).serve()) == 1 and not driver.running(s.folder)


# --- the steps' processes ---------------------------------------------------------------------------

def test_blender_keeps_its_preferences_in_the_builds_folder(tmp_path):
    """BLENDER_USER_CONFIG points to an existing folder of the builds folder's own for every Blender step,
    and only for those: nothing a step does can change the user's settings."""
    s = settings(tmp_path)
    _, fake = serve(s, Item("setup"), Item("build", kind="pose", keys=["s1"], created=1e12))
    for step, env in fake.envs.items():
        if step == "extract" or step == "finish" or step.startswith("plan:"):
            assert env is None
        else:
            assert Path(env["BLENDER_USER_CONFIG"]) == s.folder / "config", step
    stage = fake.cmds["stage"]
    assert stage[:4] == ["blender", "-b", "--factory-startup", "--python-exit-code"]
    assert stage[stage.index("--kkbp") + 1] == "bl_ext.user_default.kkbp"


def test_every_blender_step_lists_the_users_enabled_extensions(tmp_path):
    """The Builder's Blender lists the extensions the user's Blender has enabled, so that enabling KKBP
    there doesn't remove their wheels from the shared wheels folder (blender_worker.keep_wheels)."""
    from kkbp_animations.jobs import blender_worker

    enabled = ["bl_ext.user_default.kkbp", "bl_ext.user_default.kkbp_animations", "bl_ext.blender_org.other"]
    s = settings(tmp_path, extensions=enabled)
    _, fake = serve(s, Item("setup"), Item("build", kind="pose", keys=["s1"], created=1e12))
    blender_steps = {step: cmd for step, cmd in fake.cmds.items() if cmd[0] == "blender"}
    assert {"stage", "build:pose:SFW/Standing/01.blend"} <= set(blender_steps)
    for step, cmd in blender_steps.items():
        assert blender_worker.build_parser().parse_args(cmd[cmd.index("--") + 1:]).enabled == enabled, step
    assert Settings.load(s.folder).extensions == enabled


def test_settings_written_before_the_extensions_list_still_load(tmp_path):
    s = settings(tmp_path)
    s.save()
    path = s.folder / driver.SETTINGS_FILE
    old = json.loads(path.read_text(encoding="utf-8"))
    del old["extensions"]
    path.write_text(json.dumps(old), encoding="utf-8")
    assert Settings.load(s.folder).extensions == []


def test_every_command_the_driver_builds_parses_in_its_worker(tmp_path):
    """The steps' command lines, as the driver builds them, against the workers' own parsers."""
    from kkbp_animations.jobs import blender_worker, worker

    s = settings(tmp_path, nsfw=True, languages=["ja_JP"])
    _, fake = serve(s, Item("setup"), Item("build", kind="pose", keys=["s1"], created=1e12))
    assert set(fake.cmds) >= {*SETUP_STEPS, "build:pose:SFW/Standing/01.blend"}
    for step, cmd in fake.cmds.items():
        if cmd[0] == "python":
            assert cmd[:3] == ["python", "-I", str(driver.JOBS / "worker.py")], step
            args = worker.build_parser().parse_args(cmd[3:])
        else:
            assert cmd[cmd.index("--python") + 1] == str(driver.JOBS / "blender_worker.py"), step
            args = blender_worker.build_parser().parse_args(cmd[cmd.index("--") + 1:])
        assert args.command == step.split(":")[0], step
    extract = worker.build_parser().parse_args(fake.cmds["extract"][3:])
    assert extract.nsfw and Path(extract.out) == s.bundle
    assert "--language=ja_JP" in fake.cmds["plan:pose"] and "--nsfw" in fake.cmds["plan:animation"]


def test_the_report_counts_built_assets_and_stand_ins(tmp_path):
    s = setup(tmp_path)
    serve(s, Item("build", kind="pose", keys=["s1", "t0"]))
    state = driver.State.load(s.folder)
    r = report.make(s, "pose", plan("pose"), state, driver.library_state(s.library("pose")))
    assert r["assets"] == {"planned": 153, "built": 2, "stand_ins": 151, "nsfw": 0, "height_blends": 2}
    assert {c["catalog"]: c["built"] for c in r["catalogs"]} == {"KKBP pose/SFW/Sitting": 1, "KKBP pose/SFW/Standing": 1}
    assert r["skipped"] == [{"reason": "layer", "count": 3}] and r["unknown"] == [["studio", "1/2/3"]]
    md = report.markdown(r)
    assert "**153 assets**: 2 built, 151 Stand-ins" in md and "`1/2/3`" in md


def test_the_finish_step_writes_the_catalog_lists_the_shared_file_and_reports(tmp_path):
    from types import SimpleNamespace

    from kkbp_animations.builder import catalogs
    from kkbp_animations.jobs import worker

    s = setup(tmp_path)
    other = driver.library_folder(s.output, "KKS", "pose")   # another Game's library, set up before
    other.mkdir(parents=True)
    catalogs.write_list(other, ["KKS Poses/SFW/Lying"])
    worker.finish_step(SimpleNamespace(builds=str(s.folder)))
    shared = (driver.libraries_folder(s.output) / catalogs.FILE_NAME).read_text()
    for kind in driver.KINDS:
        assert not (s.library(kind) / catalogs.FILE_NAME).exists()
        assert json.loads((s.library(kind) / driver.CATALOG_LIST).read_text()) == [
            f"KKBP {kind}/SFW/Sitting", f"KKBP {kind}/SFW/Standing"]
        assert (f":KKBP Animations/KKBP {kind}/SFW/Standing:" in shared
                and f":KKBP Animations/KKBP {kind}/SFW/Sitting:" in shared)
        assert json.loads((s.library(kind) / driver.REPORT_JSON).read_text())["assets"]["stand_ins"] == 153
    assert ":KKBP Animations/KKS Poses/SFW/Lying:" in shared and ":KKBP Animations/KKS Poses:" in shared


def test_the_libraries_are_in_one_folder(tmp_path):
    assert driver.library_folder(tmp_path, "KKS", "animation") == tmp_path / "KKBP Animations" / "KKS Animations"


def test_old_libraries_move_into_the_libraries_folder(tmp_path):
    old = driver.old_library_folder(tmp_path, "KK", "pose")
    (old / "SFW").mkdir(parents=True)
    (old / driver.LIBRARY_STATE).write_text("{}")
    (old / "SFW" / "Standing.blend").write_text("x")
    (old / driver.OLD_CATALOG_FILE).write_text(
        "# comment\nVERSION 1\n\nu1:KKBP Poses:KKBP Poses\nu2:KKBP Poses/SFW/Standing:KKBP Poses-SFW-Standing\n")
    (tmp_path / "KK Animations").mkdir()   # not a library: no build.json
    assert driver.move_old_libraries(tmp_path, ["KK", "KKS"]) == [driver.library_folder(tmp_path, "KK", "pose")]
    new = driver.library_folder(tmp_path, "KK", "pose")
    assert not old.exists() and (new / "SFW" / "Standing.blend").read_text() == "x"
    assert not (new / driver.OLD_CATALOG_FILE).exists()
    assert json.loads((new / driver.CATALOG_LIST).read_text()) == ["KK Poses", "KK Poses/SFW/Standing"]
    assert (tmp_path / "KK Animations").is_dir()
    assert driver.move_old_libraries(tmp_path, ["KK"]) == []   # once


def test_an_old_library_stays_where_a_new_one_is(tmp_path):
    old, new = driver.old_library_folder(tmp_path, "KK", "pose"), driver.library_folder(tmp_path, "KK", "pose")
    old.mkdir()
    (old / driver.LIBRARY_STATE).write_text("{}")
    new.mkdir(parents=True)
    assert driver.move_old_libraries(tmp_path, ["KK"]) == [] and old.is_dir()


# --- what Blender watches to read its asset libraries again ------------------------------------------

def test_library_stamps_change_when_set_up_or_a_build_writes_a_library(tmp_path):
    s = settings(tmp_path)
    assert driver.library_stamps(s.folder) == {}   # no Set Up yet
    s.save()
    assert driver.library_stamps(s.folder) == {}   # settings, but no library yet
    serve(s, Item("setup"))
    before = driver.library_stamps(s.folder)
    assert set(before) == set(driver.KINDS)
    serve(s, Item("build", kind="pose", keys=["s3"]))
    after = driver.library_stamps(s.folder)
    assert after["pose"] != before["pose"] and after["animation"] == before["animation"]
    serve(s, Item("build", kind="pose", keys=["s3"]))   # nothing left to build: nothing written
    assert driver.library_stamps(s.folder) == after


def test_other_games_libraries_beside_it_are_found_once_set_up(tmp_path):
    from kkbp_animations.builder import catalogs

    kk = driver.library_folder(tmp_path / "o", "KK", "pose")
    kk.mkdir(parents=True)
    assert driver.other_libraries(tmp_path / "o", "KKS", "pose") == []   # not set up
    catalogs.write_list(kk, ["KK Poses/NSFW/Service"])
    assert driver.other_libraries(tmp_path / "o", "KKS", "pose") == [["KK Poses", True]]
    assert driver.other_libraries(tmp_path / "o", "KK", "pose") == []
    assert driver.other_libraries(tmp_path / "o", "KKS", "animation") == []


def test_another_games_library_beside_it_plans_again_and_leave_out_off_ignores_it(tmp_path):
    from kkbp_animations.builder import catalogs

    s = setup(tmp_path)
    _, fake = serve(s, Item("setup"))
    assert "plan:pose" not in fake.steps
    other = driver.library_folder(s.output, "KKX", "pose")
    other.mkdir(parents=True)
    catalogs.write_list(other, ["KKX Poses/SFW/Standing"])
    (r,), _ = serve(s, Item("build", kind="pose", keys=["s1"]))
    assert r["status"] == "failed" and "another Game's library" in r["message"]
    _, fake = serve(s, Item("setup"))
    assert fake.steps[:3] == ["extract", "plan:pose", "library:pose"]
    assert fake.cmds["plan:pose"][fake.cmds["plan:pose"].index("--leave-out") + 1] == str(driver.libraries_folder(s.output))
    s.leave_out = False
    _, fake = serve(s, Item("setup"))
    assert "--leave-out" not in fake.cmds["plan:pose"] and "--leave-out" not in fake.cmds["plan:animation"]
