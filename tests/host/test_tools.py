"""tools/check_bundle.py: a deep check from the command line, exiting 1 on a problem."""

import subprocess
import sys

from bundle_builder import ClipBundleBuilder, edit_json
from conftest import REPO

TOOL = REPO / "tools" / "check_bundle.py"


def run(*args):
    return subprocess.run([sys.executable, "-I", str(TOOL), *map(str, args)], capture_output=True, text=True)


def test_a_valid_bundle(tmp_path):
    path = ClipBundleBuilder().build(tmp_path)
    r = run(path)
    assert (r.returncode, r.stdout) == (0, f"{path}: ok\n")


def test_a_broken_bundle(tmp_path):
    path = ClipBundleBuilder().build(tmp_path)
    edit_json(path, "positions", lambda d: d["positions"].pop())
    r = run(path)
    assert r.returncode == 1 and "1 problems" in r.stdout and "in 0 H Position states" in r.stdout


def test_without_arguments_it_explains_itself():
    r = run()
    assert r.returncode == 2 and r.stdout.startswith("Checks Bundle Folders")
