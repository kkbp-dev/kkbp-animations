"""The Extractor's decode workers (ADR 0018): bundles shared out among a few processes, each watched by the
memory watchdog like any Build step, so a Set Up decodes in parallel without one process growing unseen.

`run(jobs, command, folder)` splits the jobs (anything with `path_ids`, turned into JSON with `vars`)
into shares of about equal Clip counts, writes each share to `folder`, and runs `command(share file)` for
each at the same time. If one fails or is stopped, the others are stopped too and RuntimeError says why.
Standard library only.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Callable

from . import memory


def shares(jobs: list, n: int) -> list[list]:
    """The jobs in `n` shares of about equal Clip counts, biggest first, each share in the jobs' order."""
    n = max(1, min(n, len(jobs)))
    loads, out = [0] * n, [[] for _ in range(n)]
    for k in sorted(range(len(jobs)), key=lambda k: -len(jobs[k].path_ids)):
        i = loads.index(min(loads))
        out[i].append(k)
        loads[i] += len(jobs[k].path_ids)
    return [[jobs[k] for k in sorted(share)] for share in out if share]


def run(jobs: list, command: Callable[[Path], list[str]], folder: Path, *,
        stop: Callable[[], bool] = lambda: False, notice: Callable[[str], None] = print,
        workers: int | None = None) -> int:
    """Runs the jobs; returns how many workers ran them."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    parts = shares(jobs, workers or memory.decode_workers(len(jobs)))
    notice(f"decoding in {len(parts)} worker{'s' if len(parts) > 1 else ''}")
    failed = threading.Event()
    reasons: list[str] = []

    def one(k: int, share: list):
        path = folder / f"decode-{k + 1}.json"
        path.write_text(json.dumps([vars(j) for j in share]), encoding="utf-8")
        code, peak, reason = memory.run_watched(command(path), memory.DECODE.capped(),
                                                stop=lambda: stop() or failed.is_set(), notice=notice)
        notice(f"decode worker {k + 1}: {'done' if code == 0 else 'failed'}"
               f"{f' ({reason})' if reason else ''}, peak {peak / memory.GB:.2f} GB")
        if code != 0:
            if not failed.is_set():
                reasons.append(reason or f"exit code {code}")
            failed.set()

    threads = [threading.Thread(target=one, args=(k, share)) for k, share in enumerate(parts)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed.is_set() and not stop():
        raise RuntimeError(f"a decode worker failed: {reasons[0] if reasons else 'stopped'}")
    return len(parts)
