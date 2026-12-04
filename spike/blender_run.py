"""Spike: run a script in Blender min with a throwaway profile holding a copy of KKBP, under a
memory watchdog (kills Blender when MemAvailable < 1.5 GB or SwapFree < 6 GB).

    python3 blender_run.py WORK_DIR SCRIPT [script args...]
"""
import os, shutil, subprocess, sys, time
from pathlib import Path

BLENDER = os.environ.get("SPIKE_BLENDER", str(Path.home() / ".local/opt/blender-5.2.2/blender"))
KKBP = Path.home() / "Claude/kkbp/importer/kkbp"


def meminfo():
    info = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        info[k] = int(v.split()[0]) // 1024
    return info


work = Path(sys.argv[1]).resolve()
profile = work / "profile"
repo = profile / "extensions" / "user_default"
if not (repo / "kkbp").exists():
    repo.mkdir(parents=True, exist_ok=True)
    shutil.copytree(KKBP, repo / "kkbp", ignore=shutil.ignore_patterns("__pycache__", "wheels"))
cmd = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python", sys.argv[2], "--", *sys.argv[3:]]
proc = subprocess.Popen(cmd, env={**os.environ, "BLENDER_USER_RESOURCES": str(profile)})
low = 10**9
while proc.poll() is None:
    m = meminfo()
    low = min(low, m["MemAvailable"])
    if m["MemAvailable"] < 1500 or m["SwapFree"] < 6000:
        proc.kill()
        print(f"[watchdog] killed Blender: MemAvailable {m['MemAvailable']} MB, SwapFree {m['SwapFree']} MB", flush=True)
    time.sleep(0.5)
print(f"[watchdog] exit {proc.returncode}, lowest MemAvailable {low} MB", flush=True)
sys.exit(proc.returncode)
