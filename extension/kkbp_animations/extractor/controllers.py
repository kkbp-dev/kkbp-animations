"""Animator Controllers and override controllers: what each state of the base layer plays.

A state plays a motion: one Clip, or a blend tree whose nodes mix their children by a parameter
(kk-spike.md 6). `flatten` turns a motion into what a Source List entry plays (clip-bundle.md, "What an
entry plays"): a Clip, a Height Blend, or Variants of one parameter, each a Clip or a Height Blend. A
blend by both characters' heights becomes a Height Blend with the other character at `other_height_at`
(D5). Layers other than the base layer are left out and counted.

Clips are named by `Ref`. Nothing here decodes a Clip.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .unity import Ref, Store

NONE = 0xFFFFFFFF
BLEND_1D = 0
TOLERANCE = 1e-5


class ControllerError(ValueError):
    """A controller this Extractor can't flatten: a blend it doesn't know on the base layer."""


@dataclass(frozen=True)
class Leaf:
    clip: Ref | None   # None: the state names no Clip (an empty motion)


@dataclass(frozen=True)
class Blend:
    parameter: str
    kind: int                                   # Unity's BlendTreeType: 0 is 1D
    children: tuple[tuple[float, "Motion"], ...]   # (threshold, motion), as the game orders them


Motion = Leaf | Blend


@dataclass
class Controller:
    name: str
    ref: Ref
    states: dict[str, Motion]                   # the base layer's states by name
    clips: list[Ref | None]                     # the Clips the controller names (m_AnimationClips)
    other_layers: int = 0                       # layers besides the base layer that play motions
    loops: dict[str, bool] = field(default_factory=dict)


def _data(x):
    return x["data"] if isinstance(x, dict) and "data" in x and len(x) == 1 else x


def read_controller(store: Store, ref: Ref) -> Controller:
    """An AnimatorController's base layer."""
    tree = store.tree(ref)
    tos = {h: s for h, s in tree["m_TOS"]}
    clips = [store.resolve(ref, p) for p in tree["m_AnimationClips"]]
    c = tree["m_Controller"]
    value_ids = [v["m_ID"] for v in _data(c["m_Values"])["m_ValueArray"]]

    def parameter_name(event: int) -> str:
        # KK's Unity stores the parameter's name hash; older versions an index into the value array.
        if event in tos and event in value_ids:
            return tos[event]
        if event != NONE and event < len(value_ids):
            return tos.get(value_ids[event], "?")
        return "?"

    layers = [_data(layer) for layer in c["m_LayerArray"]]
    machines = [_data(m) for m in c["m_StateMachineArray"]]

    def node_motion(nodes, i) -> Motion:
        n = _data(nodes[i])
        children = n["m_ChildIndices"]
        if not children:
            cid = n["m_ClipID"]
            return Leaf(clips[cid] if cid != NONE and cid < len(clips) else None)
        parameter = parameter_name(n["m_BlendEventID"])
        kind = n["m_BlendType"]
        if kind == BLEND_1D:
            thresholds = _data(n["m_Blend1dData"])["m_ChildThresholdArray"]
        else:
            thresholds = [float("nan")] * len(children)
        return Blend(parameter, kind, tuple((float(t), node_motion(nodes, ch)) for t, ch in zip(thresholds, children)))

    def states_of(layer) -> tuple[dict[str, Motion], dict[str, bool]]:
        machine = machines[layer["m_StateMachineIndex"]]
        # Which of each state's blend trees this layer plays: Unity 5.6 (KK) calls the index the layer's
        # motion set, Unity 2019 (KKS) its synchronized layer.
        motion_set = layer.get("m_StateMachineMotionSetIndex", layer.get("m_StateMachineSynchronizedLayerIndex"))
        if motion_set is None:
            raise ControllerError("a controller layer names no motion set or synchronized layer")
        out, loops = {}, {}
        for s in machine["m_StateConstantArray"]:
            s = _data(s)
            name = tos.get(s["m_NameID"], str(s["m_NameID"]))
            index = s["m_BlendTreeConstantIndexArray"]
            trees = s["m_BlendTreeConstantArray"]
            if motion_set >= len(index) or index[motion_set] < 0 or index[motion_set] >= len(trees):
                out[name] = Leaf(None)
            else:
                nodes = _data(trees[index[motion_set]])["m_NodeArray"]
                out[name] = node_motion(nodes, 0) if nodes else Leaf(None)
            loops[name] = bool(s.get("m_Loop", False))
        return out, loops

    states, loops = states_of(layers[0]) if layers else ({}, {})
    others = 0
    for layer in layers[1:]:
        motions, _ = states_of(layer)
        if any(_has_clip(m) for m in motions.values()):
            others += 1
    return Controller(tree.get("m_Name", ""), ref, states, clips, others, loops)


def _has_clip(m: Motion) -> bool:
    if isinstance(m, Leaf):
        return m.clip is not None
    return any(_has_clip(ch) for _, ch in m.children)


def read_override(store: Store, ref: Ref, base: Controller) -> Controller:
    """An AnimatorOverrideController: its base controller with each original Clip replaced by its own."""
    swaps = override_swaps(store, ref)
    return Controller(store.tree(ref).get("m_Name", ""), ref, {n: replace(m, swaps) for n, m in base.states.items()},
                      [swaps.get(c, c) for c in base.clips], base.other_layers, dict(base.loops))


def override_swaps(store: Store, ref: Ref) -> dict[Ref, Ref]:
    """The Clips an override controller replaces, original to its own."""
    out = {}
    for pair in store.tree(ref)["m_Clips"]:
        original = store.resolve(ref, pair["m_OriginalClip"])
        override = store.resolve(ref, pair["m_OverrideClip"])
        if original is not None and override is not None:
            out[original] = override
    return out


def override_base(store: Store, ref: Ref) -> Ref | None:
    return store.resolve(ref, store.tree(ref)["m_Controller"])


def replace(m: Motion, swaps: dict[Ref, Ref]) -> Motion:
    """A motion with Clips replaced by `swaps`."""
    if isinstance(m, Leaf):
        return Leaf(swaps.get(m.clip, m.clip)) if m.clip is not None else m
    return Blend(m.parameter, m.kind, tuple((t, replace(ch, swaps)) for t, ch in m.children))


def clips_of(m: Motion) -> list[Ref]:
    if isinstance(m, Leaf):
        return [m.clip] if m.clip is not None else []
    return [c for _, ch in m.children for c in clips_of(ch)]


# --- flattening -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class HeightMembers:
    """A Height Blend before decoding: (threshold, Clip) lowest first, and the other character's height
    where the game blends by both."""
    members: tuple[tuple[float, Ref], ...]
    other_height: float | None = None


Item = Ref | HeightMembers


@dataclass(frozen=True)
class Plays:
    """What an entry plays: one item with no variant, or (parameter, value, item) Variants."""
    items: tuple[tuple[str | None, float | None, Item], ...]


def flatten(m: Motion, *, height: str, other_height: str, variants: dict[str, str], other_at: float) -> Plays | None:
    """What a motion plays, or None when it names no Clip. Raises ControllerError for a blend by a
    parameter other than the heights and the Variant parameters, or one that isn't 1D."""
    params = _parameters(m)
    unknown = params - {height, other_height} - set(variants)
    if unknown:
        raise ControllerError(f"a blend by {sorted(unknown)}, which the Game's data doesn't list")
    vparams = params & set(variants)
    if len(vparams) > 1:
        raise ControllerError(f"a blend by several Variant parameters {sorted(vparams)}")
    if not clips_of(m):
        return None

    def item(fixed: dict[str, float]) -> Item | None:
        if height in params:
            hs = _thresholds(m, height, fixed)
            members = []
            for h in hs:
                leaf = _select(m, {**fixed, height: h})
                if leaf is None:
                    return None
                members.append((h, leaf))
            if len({c for _, c in members}) == 1:
                return members[0][1]   # every height plays one Clip: not a blend at all
            return HeightMembers(tuple(members), other_at if other_height in params else None)
        return _select(m, fixed)

    base = {other_height: other_at} if other_height in params else {}
    if vparams:
        p = next(iter(vparams))
        out = []
        for v in _thresholds(m, p, base):
            it = item({**base, p: v})
            if it is not None:
                out.append((variants[p], v, it))
        if not out:
            return None
        if len(out) == 1:
            return Plays(((None, None, out[0][2]),))
        return Plays(tuple(out))
    it = item(base)
    return Plays(((None, None, it),)) if it is not None else None


def _parameters(m: Motion) -> set[str]:
    if isinstance(m, Leaf):
        return set()
    if m.kind != BLEND_1D:
        raise ControllerError(f"a {m.kind} blend tree by {m.parameter}: only 1D blends are read")
    out = {m.parameter}
    for _, ch in m.children:
        out |= _parameters(ch)
    return out


def _thresholds(m: Motion, parameter: str, fixed: dict[str, float]) -> list[float]:
    """The thresholds of the first node blending by `parameter` on the path the fixed values select."""
    if isinstance(m, Leaf):
        return []
    if m.parameter == parameter:
        ts = sorted(t for t, _ in m.children)
        return ts
    if m.parameter in fixed:
        ch = _child(m, fixed[m.parameter])
        return _thresholds(ch, parameter, fixed) if ch is not None else []
    for _, ch in m.children:   # not fixed yet: the first child decides (they agree in the game's data)
        ts = _thresholds(ch, parameter, fixed)
        if ts:
            return ts
    return []


def _child(m: Blend, value: float) -> Motion | None:
    for t, ch in m.children:
        if abs(t - value) <= TOLERANCE:
            return ch
    return None


def _select(m: Motion, fixed: dict[str, float]) -> Ref | None:
    """The Clip the motion plays with every parameter on its path at one of its thresholds."""
    while isinstance(m, Blend):
        if m.parameter not in fixed:
            raise ControllerError(f"no value for {m.parameter}")
        ch = _child(m, fixed[m.parameter])
        if ch is None:
            raise ControllerError(f"no member of the blend by {m.parameter} at {fixed[m.parameter]}")
        m = ch
    return m.clip
