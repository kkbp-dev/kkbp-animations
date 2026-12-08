"""jobs/decoders.py: the Extractor's decode workers, shared out and watched (ADR 0018)."""

import sys
from dataclasses import dataclass

import pytest

from kkbp_animations.jobs import decoders


@dataclass
class Job:
    bundle: str
    path_ids: list


def test_shares_have_about_equal_clip_counts_in_job_order():
    jobs = [Job("a", [1] * 10), Job("b", [1] * 6), Job("c", [1] * 5), Job("d", [1] * 1)]
    got = decoders.shares(jobs, 2)
    assert sorted(sum(len(j.path_ids) for j in s) for s in got) == [11, 11]
    assert all([jobs.index(j) for j in s] == sorted(jobs.index(j) for j in s) for s in got)
    assert len(decoders.shares(jobs, 9)) == 4 and len(decoders.shares(jobs, 0)) == 1


def test_every_share_runs(tmp_path):
    jobs = [Job("a", [1, 2]), Job("b", [3])]
    code = "import json, sys, pathlib; p = pathlib.Path(sys.argv[1]); p.with_suffix('.done').write_text(p.read_text())"
    n = decoders.run(jobs, lambda share: [sys.executable, "-c", code, str(share)], tmp_path, workers=2,
                     notice=lambda _: None)
    assert n == 2 and sorted(p.name for p in tmp_path.glob("*.done")) == ["decode-1.done", "decode-2.done"]


def test_one_failing_worker_fails_the_decoding(tmp_path):
    jobs = [Job("a", [1]), Job("b", [2])]
    code = "import sys, time; sys.exit(3) if sys.argv[1].endswith('decode-1.json') else time.sleep(30)"
    with pytest.raises(RuntimeError, match="exit code 3"):
        decoders.run(jobs, lambda share: [sys.executable, "-c", code, str(share)], tmp_path, workers=2,
                     notice=lambda _: None)


def test_the_decode_command_parses_in_its_worker(tmp_path):
    import argparse

    from kkbp_animations.jobs import worker

    seen = []
    decode = worker.parallel_decoder(argparse.Namespace(extension="ext", site=["s1"], game_folder="game",
                                                        out=str(tmp_path / "KK")))
    original = decoders.run
    decoders.run = lambda jobs, command, folder, **kw: seen.append(command(tmp_path / "decode-1.json"))
    try:
        decode(tmp_path / "KK", [Job("a", [1])])
    finally:
        decoders.run = original
    args = worker.build_parser().parse_args(seen[0][3:])
    assert (args.command, args.game_folder, args.site, args.jobs) == ("decode", "game", ["s1"], str(tmp_path / "decode-1.json"))
    assert args.parent > 0
