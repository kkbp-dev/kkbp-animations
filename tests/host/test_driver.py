"""The Build driver, with its steps faked: what runs in what order, parts and joins, what is kept on a
second run, what is left out, cancelling, and Blender's preferences kept in the Build's folder."""

import json
import os
from pathlib import Path

from kkbp_animations.builder import report
from kkbp_animations.jobs import driver
from kkbp_animations.jobs.driver import Driver, Request, State
from kkbp_animations.jobs.memory import Limits

# Two leaves: 150 assets (two parts) and 3 (one part).
PLAN = {"kind": "pose", "game": "KK", "catalogs": ["KKBP Poses/SFW/Sitting", "KKBP Poses/SFW/Standing"],
        "unknown": [["studio", "1/2/3"]], "counts": {"assets": 153, "nsfw": 0, "height_blends": 2},
        "assets": [{"key": f"s{i}", "leaf": "SFW/Standing.blend", "name": f"Stand {i}"} for i in range(150)]
        + [{"key": f"t{i}", "leaf": "SFW/Sitting.blend", "name": f"Sit {i}"} for i in range(3)]}


def request(tmp_path, **kw) -> Request:
    return Request(game="KK", game_folder=str(tmp_path / "game"), output=str(tmp_path / "out"), kind="pose",
                   blender="blender", python="python", site=["/site"], kkbp_module="bl_ext.user_default.kkbp",
                   kkbp_version="2026.12.3", blender_version="5.2.2", extension_version="0.1.0",
                   parent_pid=os.getpid(), **kw)


class FakeRun:
    """Stands in for run_watched: writes what each real step would, records it, and fails or cancels
    where told to."""

    def __init__(self, req: Request, fail=(), cancel_at=None, plan=PLAN, nsfw_bundle=False):
        self.req, self.fail, self.cancel_at, self.plan, self.nsfw_bundle = req, set(fail), cancel_at, plan, nsfw_bundle
        self.steps, self.cmds, self.envs = [], {}, {}

    def __call__(self, cmd, limits, *, stop, notice, env=None, **popen):
        step = self.step_of(cmd)
        self.steps.append(step)
        self.cmds[step], self.envs[step] = cmd, env
        if step == self.cancel_at:
            driver.cancel(self.req.folder)
            assert stop()
            return -9, 0, "cancelled"
        if step in self.fail:
            return 1, 0, ""
        arg = lambda name: Path(cmd[cmd.index(name) + 1])
        if step == "extract":
            self.req.bundle.mkdir(parents=True, exist_ok=True)
            (self.req.bundle / "manifest.json").write_text(json.dumps(
                {"options": {"nsfw": self.nsfw_bundle or "--nsfw" in cmd}, "schema_version": "0.2",
                 "skipped": [{"reason": "layer", "count": 3}]}))
        elif step == "plan":
            arg("--out").write_text(json.dumps(self.plan))
        elif step == "stage":
            (arg("--work") / "stage.blend").write_bytes(b"stage")
        elif step.startswith("part:"):
            arg("--out").parent.mkdir(parents=True, exist_ok=True)
            arg("--out").write_bytes(b"part")
            arg("--out").with_suffix(".json").write_text("{}")
        elif step.startswith("join:"):
            arg("--out").parent.mkdir(parents=True, exist_ok=True)
            arg("--out").write_bytes(b"leaf")
        return 0, 2**30, ""

    @staticmethod
    def step_of(cmd):
        for name in ("extract", "plan", "finish", "stage", "join"):
            if name in cmd:
                return f"join:{cmd[cmd.index('--out') + 1]}" if name == "join" else name
        leaf, start = cmd[cmd.index("--leaf") + 1], cmd[cmd.index("--start") + 1]
        return f"part:{leaf}:{start}"


def run(req, **kw):
    fake = FakeRun(req, **kw)
    state = Driver(req, run=fake, extract_limits=Limits(3.0), build_limits=Limits(8.0)).build()
    return state, fake


def leaf_file(req, leaf):
    return req.library / Path(*leaf.split("/"))


def test_extract_plan_stage_then_each_leaf_in_parts_then_finish(tmp_path):
    req = request(tmp_path)
    state, fake = run(req)
    standing, sitting = str(leaf_file(req, "SFW/Standing.blend")), str(leaf_file(req, "SFW/Sitting.blend"))
    assert fake.steps == ["extract", "plan", "stage", "part:SFW/Standing.blend:0", "part:SFW/Standing.blend:100",
                          f"join:{standing}", "part:SFW/Sitting.blend:0", f"join:{sitting}", "finish"]
    assert state.status == "done" and state.message == ""
    assert [s.id for s in state.steps] == ["extract", "plan", "stage", "part:SFW/Standing.blend:1/2",
                                           "part:SFW/Standing.blend:2/2", "join:SFW/Standing.blend",
                                           "part:SFW/Sitting.blend:1/1", "join:SFW/Sitting.blend", "finish"]
    assert leaf_file(req, "SFW/Standing.blend").read_bytes() == b"leaf"
    built = json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]
    assert {k: v["assets"] for k, v in built.items()} == {"SFW/Standing.blend": 150, "SFW/Sitting.blend": 3}
    assert not (req.folder / "parts").exists() or not any((req.folder / "parts").iterdir())
    assert State.load(req.folder).status == "done"


def test_the_folders_are_plain_and_beside_the_library(tmp_path):
    req = request(tmp_path)
    out = Path(req.output)
    assert req.bundle == out / "Clip Bundles" / "KK"
    assert req.folder == out / "Clip Bundles" / "builds" / "KK" / "pose"
    assert req.library == out / "KK Poses"
    assert driver.library_folder(out, "KK", "animation") == out / "KK Animations"


def test_a_second_run_keeps_everything_that_hasnt_changed(tmp_path):
    req = request(tmp_path)
    run(req)
    state, fake = run(req)
    assert fake.steps == ["extract", "finish"]   # the extract step keeps a fresh Bundle Folder itself
    assert [s.status for s in state.steps if s.id != "extract"] == ["kept", "kept", "kept", "kept", "done"]


def test_another_language_plans_again_and_rebuilds_only_changed_leaves(tmp_path):
    req = request(tmp_path)
    run(req)
    req.languages = ["ja_JP"]
    plan = json.loads(json.dumps(PLAN))
    plan["assets"][-1]["name"] = "Sit 2 (座る)"   # only the Sitting leaf's assets change
    state, fake = run(req, plan=plan)
    assert fake.steps == ["extract", "plan", "part:SFW/Sitting.blend:0", f"join:{leaf_file(req, 'SFW/Sitting.blend')}",
                          "finish"]


def test_a_new_blender_or_kkbp_makes_the_stage_and_every_leaf_again(tmp_path):
    req = request(tmp_path)
    run(req)
    req.kkbp_version = "2027.1.1"
    state, fake = run(req)
    assert "stage" in fake.steps and sum(s.startswith("join:") for s in fake.steps) == 2


def test_a_failed_part_leaves_its_leaf_out_and_the_build_carries_on(tmp_path):
    req = request(tmp_path)
    run(req)
    req.kkbp_version = "2027.1.1"   # rebuild every leaf
    state, fake = run(req, fail=["part:SFW/Standing.blend:0"])
    assert "part:SFW/Standing.blend:100" not in fake.steps and fake.steps[-1] == "finish"
    assert state.status == "done" and state.message == "1 of 2 catalog leaves not built"
    assert state.not_built() == {"SFW/Standing.blend": "exit code 1; see build.log"}
    assert not leaf_file(req, "SFW/Standing.blend").exists(), "an out-of-date leaf leaves the library"
    assert "SFW/Standing.blend" not in json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]


def test_a_cancel_keeps_the_leafs_last_version(tmp_path):
    req = request(tmp_path)
    run(req)
    req.kkbp_version = "2027.1.1"
    state, fake = run(req, cancel_at="part:SFW/Standing.blend:0")
    assert state.status == "cancelled" and leaf_file(req, "SFW/Standing.blend").is_file()
    assert [s.status for s in state.steps if s.leaf == "SFW/Standing.blend"] == ["cancelled", "pending", "pending"]


def test_resume_keeps_finished_parts(tmp_path):
    req = request(tmp_path)
    state, fake = run(req, cancel_at="part:SFW/Standing.blend:100")
    assert state.status == "cancelled"
    state, fake = run(req)
    assert fake.steps == ["extract", "part:SFW/Standing.blend:100", f"join:{leaf_file(req, 'SFW/Standing.blend')}",
                          "part:SFW/Sitting.blend:0", f"join:{leaf_file(req, 'SFW/Sitting.blend')}", "finish"]
    assert state.status == "done"


def test_a_failed_extraction_or_stage_fails_the_build(tmp_path):
    state, fake = run(request(tmp_path), fail=["extract"])
    assert state.status == "failed" and fake.steps == ["extract"] and "extraction" in state.message
    state, fake = run(request(tmp_path / "2"), fail=["stage"])
    assert state.status == "failed" and fake.steps == ["extract", "plan", "stage"] and "stage" in state.message


def test_an_sfw_build_keeps_the_nsfw_clips_in_the_bundle_folder(tmp_path):
    req = request(tmp_path)
    state, fake = run(req, nsfw_bundle=True)
    state, fake = run(req)
    assert "--nsfw" in fake.cmds["extract"]


def test_leaves_the_plan_no_longer_has_stay_in_the_library(tmp_path):
    """An SFW Build after an NSFW one, or a Name Table that renames a kind, leaves the old leaves as they are."""
    req = request(tmp_path)
    run(req)
    plan = json.loads(json.dumps(PLAN))
    plan["assets"] = [a for a in plan["assets"] if a["leaf"] == "SFW/Standing.blend"]
    req.languages = ["de_DE"]
    run(req, plan=plan)
    assert leaf_file(req, "SFW/Sitting.blend").is_file()
    assert set(json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]) == {"SFW/Standing.blend",
                                                                                          "SFW/Sitting.blend"}


def test_only_the_ticked_leaves_are_built(tmp_path):
    req = request(tmp_path, leaves=["SFW/Sitting.blend"])
    state, fake = run(req)
    assert fake.steps == ["extract", "plan", "stage", "part:SFW/Sitting.blend:0",
                          f"join:{leaf_file(req, 'SFW/Sitting.blend')}", "finish"]
    assert state.status == "done" and not leaf_file(req, "SFW/Standing.blend").exists()


def test_an_unticked_leaf_stays_until_its_file_is_deleted(tmp_path):
    req = request(tmp_path)
    run(req)
    req.leaves, req.kkbp_version = ["SFW/Sitting.blend"], "2027.1.1"   # Standing would be rebuilt if ticked
    state, fake = run(req)
    assert not any("Standing" in s for s in fake.steps) and leaf_file(req, "SFW/Standing.blend").is_file()
    held = json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]
    assert set(held) == {"SFW/Standing.blend", "SFW/Sitting.blend"}
    leaf_file(req, "SFW/Standing.blend").unlink()
    run(req)
    assert set(json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]) == {"SFW/Sitting.blend"}


def test_the_catalogs_and_the_report_say_what_the_library_holds(tmp_path):
    from types import SimpleNamespace

    from kkbp_animations.jobs import worker

    req = request(tmp_path)
    run(req)
    req.leaves, req.kkbp_version, req.languages = ["SFW/Sitting.blend"], "2027.1.1", ["fr_FR"]   # plans again
    plan = json.loads(json.dumps(PLAN))
    plan["assets"].append({"key": "c0", "leaf": "NSFW/Caress.blend", "name": "Caress 0"})
    state, _ = run(req, plan=plan, fail=["part:SFW/Sitting.blend:0"])
    req.save()
    worker.finish_step(SimpleNamespace(request=str(req.folder / driver.REQUEST_FILE)))
    cats = (req.library / "blender_assets.cats.txt").read_text()
    assert "KKBP Poses/SFW/Standing:" in cats and "Sitting" not in cats and "Caress" not in cats
    r = json.loads((req.library / driver.REPORT_JSON).read_text())
    assert {c["leaf"]: c["status"] for c in r["catalogs"]} == {
        "SFW/Standing.blend": "held", "SFW/Sitting.blend": "not_built", "NSFW/Caress.blend": "not_selected"}
    assert r["assets"]["planned"] == 3 and r["assets"]["built"] == 0 and r["assets"]["in_library"] == 150
    assert "not ticked: the library keeps an older build" in (req.library / driver.REPORT_MD).read_text()


def test_blender_keeps_its_preferences_in_the_builds_folder(tmp_path):
    """BLENDER_USER_CONFIG points to an existing folder of the Build's own for every Blender step, and only
    for those: nothing a step does can change the user's settings."""
    req = request(tmp_path)
    state, fake = run(req)
    for step, env in fake.envs.items():
        if step in ("extract", "plan", "finish"):
            assert env is None
        else:
            assert Path(env["BLENDER_USER_CONFIG"]) == req.folder / "config", step
    assert (req.folder / "config").is_dir()
    stage = fake.cmds["stage"]
    assert stage[:4] == ["blender", "-b", "--factory-startup", "--python-exit-code"]
    assert stage[stage.index("--kkbp") + 1] == "bl_ext.user_default.kkbp"


def test_the_extractor_and_the_plan_run_on_blenders_python(tmp_path):
    req = request(tmp_path, nsfw=True, languages=["ja_JP"])
    state, fake = run(req)
    extract = fake.cmds["extract"]
    assert extract[:3] == ["python", "-I", str(driver.JOBS / "worker.py")]
    assert extract[extract.index("--site") + 1] == "/site" and "--nsfw" in extract
    assert "--language=ja_JP" in fake.cmds["plan"] and "--nsfw" in fake.cmds["plan"]


def test_a_build_stops_when_blender_is_gone(tmp_path):
    req = request(tmp_path)
    req.parent_pid = 2**22 + 12345   # no such process
    state, fake = run(req)
    assert state.status == "stopped" and fake.steps == []


def test_the_report_counts_built_and_left_out_assets(tmp_path):
    req = request(tmp_path)
    run(req)
    req.kkbp_version = "2027.1.1"
    state, _ = run(req, fail=["part:SFW/Sitting.blend:0"])
    library = json.loads((req.library / driver.LIBRARY_STATE).read_text())["leaves"]
    r = report.make(req, PLAN, state, library)
    assert r["assets"] == {"planned": 153, "built": 150, "in_library": 150, "nsfw": 0, "height_blends": 2}
    assert r["not_built"] == [{"leaf": "SFW/Sitting.blend", "assets": 3, "reason": "exit code 1; see build.log"}]
    assert r["skipped"] == [{"reason": "layer", "count": 3}] and r["unknown"] == [["studio", "1/2/3"]]
    md = report.markdown(r)
    assert "**150 of 153 assets built**" in md and "## Not built" in md and "`1/2/3`" in md


def test_every_command_the_driver_builds_parses_in_its_worker(tmp_path):
    """The steps' command lines, as the driver builds them, against the workers' own parsers: the fake run
    above doesn't parse them, and an extraction once got its subcommand twice."""
    from kkbp_animations.jobs import blender_worker, worker

    req = request(tmp_path, nsfw=True, languages=["ja_JP"])
    state, fake = run(req)
    assert set(fake.cmds) >= {"extract", "plan", "stage", "finish"}
    for step, cmd in fake.cmds.items():
        if cmd[0] == "python":
            assert cmd[:3] == ["python", "-I", str(driver.JOBS / "worker.py")], step
            args = worker.build_parser().parse_args(cmd[3:])
            assert args.command == step.split(":")[0], step
        else:
            assert cmd[cmd.index("--python") + 1] == str(driver.JOBS / "blender_worker.py"), step
            args = blender_worker.build_parser().parse_args(cmd[cmd.index("--") + 1:])
            assert args.command == step.split(":")[0], step
    extract = worker.build_parser().parse_args(fake.cmds["extract"][3:])
    assert extract.nsfw and Path(extract.out) == req.bundle
