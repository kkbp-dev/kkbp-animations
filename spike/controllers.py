"""Spike: read AnimatorControllers: each state's name, its Clips, and for blend trees the parameter(s)
and thresholds. Names come from the controller's TOS (hash -> string).

    python controllers.py BUNDLE [CONTROLLER NAME FILTER] [--states N]
"""
import sys
from collections import Counter
import UnityPy


def read_controllers(path, name_filter=None):
    env = UnityPy.load(str(path))
    out = []
    for o in env.objects:
        if o.type.name != "AnimatorController":
            continue
        c = o.read()
        if name_filter and name_filter not in c.m_Name:
            continue
        tos = dict(c.m_TOS)
        clips = [p.read().m_Name if p and p.m_PathID else None for p in c.m_AnimationClips]
        ctrl = c.m_Controller
        params = [tos.get(v.m_ID, v.m_ID) for v in ctrl.m_Values.data.m_ValueArray] if hasattr(ctrl.m_Values, "data") else []
        states = []
        for li, sm in enumerate(ctrl.m_StateMachineArray):
            sm = sm.data if hasattr(sm, "data") else sm
            for st in sm.m_StateConstantArray:
                st = st.data if hasattr(st, "data") else st
                name = tos.get(st.m_NameID, st.m_NameID)
                trees = []
                for bt in st.m_BlendTreeConstantArray:
                    bt = bt.data if hasattr(bt, "data") else bt
                    nodes = []
                    for n in bt.m_NodeArray:
                        n = n.data if hasattr(n, "data") else n
                        bt_type = n.m_BlendType
                        ev = [tos.get(params_hash(ctrl, n.m_BlendEventID), n.m_BlendEventID)] if n.m_ChildIndices and n.m_BlendEventID != 0xFFFFFFFF else []
                        if bt_type in (1, 2, 3, 4) and getattr(n, "m_BlendEventYID", 0xFFFFFFFF) != 0xFFFFFFFF:
                            ev.append(tos.get(params_hash(ctrl, n.m_BlendEventYID), n.m_BlendEventYID))
                        nodes.append({"type": bt_type, "params": ev, "children": list(n.m_ChildIndices),
                                      "thresholds": [round(t, 3) for t in n.m_Blend1dData.data.m_ChildThresholdArray] if n.m_ChildIndices and bt_type == 0 else
                                      ([(round(p.x, 3), round(p.y, 3)) for p in n.m_Blend2dData.data.m_ChildPositionArray] if n.m_ChildIndices else []),
                                      "clip": clips[n.m_ClipID] if n.m_ClipID != 0xFFFFFFFF and n.m_ClipID < len(clips) else None,
                                      "speed": round(n.m_Duration, 3) if hasattr(n, "m_Duration") else None})
                    trees.append(nodes)
                states.append({"layer": li, "name": name, "speed": st.m_Speed, "speed_param": None,
                               "loop": st.m_Loop, "trees": trees})
        out.append({"name": c.m_Name, "params": params, "clips": clips, "states": states})
    return out


def params_hash(ctrl, event_id):
    """BlendEventID indexes the controller's value array; return that value's name hash."""
    arr = ctrl.m_Values.data.m_ValueArray
    return arr[event_id].m_ID if event_id < len(arr) else event_id


if __name__ == "__main__":
    flt = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else None
    n = int(sys.argv[sys.argv.index("--states") + 1]) if "--states" in sys.argv else 5
    for c in read_controllers(sys.argv[1], flt):
        print("==", c["name"], "params", c["params"], "clips", len(c["clips"]), "states", len(c["states"]))
        blends = Counter(tuple(nd["params"]) for s in c["states"] for t in s["trees"] for nd in t if nd["children"])
        print("   blend params", dict(blends))
        for s in c["states"][:n]:
            print("  ", s["layer"], s["name"], "speed", s["speed"], s["speed_param"], [[(nd["clip"] or (nd["type"], nd["params"], nd["thresholds"])) for nd in t] for t in s["trees"]])
