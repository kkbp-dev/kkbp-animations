"""Spike: dump Studio List MonoBehaviours whose name starts with a prefix, as rows."""
import sys, json
from pathlib import Path
import UnityPy


def lists(info_dir, prefix):
    for path in sorted(Path(info_dir).glob("*.unity3d")):
        env = UnityPy.load(str(path))
        for o in env.objects:
            if o.type.name != "MonoBehaviour":
                continue
            d = o.read_typetree()
            if d.get("m_Name", "").startswith(prefix) and "list" in d:
                yield path.name, d["m_Name"], [r["list"] if isinstance(r, dict) else r for r in d["list"]]


if __name__ == "__main__":
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    for bundle, name, rows in lists(sys.argv[1], sys.argv[2]):
        print("==", bundle, name, len(rows))
        for r in rows[:n]:
            print("   ", r)
