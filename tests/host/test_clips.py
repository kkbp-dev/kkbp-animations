"""clips.py: the muscle clip's three encodings, the bindings, and the clip file it writes."""

import struct
import zlib

import numpy as np
import pytest

from bundle import clipfile
from kkbp_animations.extractor import clips
from kkbp_animations.extractor.skeleton import Bone, Skeleton

INF = float("inf")


def skeleton():
    def bone(name, parent, path):
        return Bone(name, parent, path, zlib.crc32(path.encode()), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0),
                    (1.0, 1.0, 1.0), ("f", 0))
    return Skeleton("root", [bone("a", None, "a"), bone("b", 0, "a/b"), bone("c", 1, "a/b/c")])


def h(path):
    return zlib.crc32(path.encode())


def words(frames):
    """A streamed clip's uint32 array: frames of (time, keys of (curve, a, b, c, d))."""
    out = b""
    for time, keys in frames:
        out += struct.pack("<fi", time, len(keys))
        for curve, coeffs in keys:
            out += struct.pack("<i4f", curve, *coeffs)
    return list(struct.unpack(f"<{len(out) // 4}I", out))


def binding(path, attribute, type_id=4):
    return {"path": path, "attribute": attribute, "typeID": type_id}


def tree(bindings, streamed=(), streamed_count=0, dense=None, constant=(), stop=0.1, loop=False, **flags):
    dense = dense or {"m_FrameCount": 0, "m_CurveCount": 0, "m_SampleRate": 30.0, "m_BeginTime": 0.0,
                      "m_SampleArray": []}
    return {"m_Name": "test", "m_Legacy": flags.get("legacy", False), "m_Compressed": False,
            "m_MuscleClip": {"m_StartTime": 0.0, "m_StopTime": stop, "m_LoopTime": loop,
                             "m_Clip": {"data": {"m_StreamedClip": {"data": words(streamed), "curveCount": streamed_count},
                                                 "m_DenseClip": dense, "m_ConstantClip": {"data": list(constant)}}}},
            "m_ClipBindingConstant": {"genericBindings": bindings}}


def full_clip(loop=False):
    bindings = [binding(h("a"), 2), binding(h("a/b"), 1), binding(h("a/b"), 3), binding(0, 0, type_id=137),
                binding(h("nowhere"), 1), binding(h("a/low"), 2)]
    streamed = [(-INF, []), (0.0, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0)), (2, (0, 0, 1, 0)), (3, (0, 0, 0, 1))]),
                (INF, [])]
    dense = {"m_FrameCount": 2, "m_CurveCount": 3, "m_SampleRate": 10.0, "m_BeginTime": 0.0,
             "m_SampleArray": [0, 0, 0, 1, 2, 3]}
    constant = [0.5, 0.5, 0.5, 7.0, 1, 1, 1, 0, 0, 0, 1]
    return tree(bindings, streamed, 4, dense, constant, loop=loop)


def test_the_three_encodings_and_the_bindings():
    d = clips.decode(full_clip(), skeleton(), low_poly={h("a/low")})
    assert d.frames == 3
    assert dict(d.dropped) == {"not_transform": 1, "unresolved_binding": 1, "low_poly_binding": 1}
    rot, pos, scale = d.tracks
    assert (rot.bone, rot.attribute, pos.bone, pos.attribute, scale.bone, scale.attribute) == \
        (0, "rotation", 1, "translation", 1, "scale")
    times = [0, 1 / 30, 2 / 30, 0.1]
    for i, t in enumerate(times):
        q = np.array([0, 0, t, 1]) / np.hypot(t, 1)                   # Unity (x, y, z, w)
        assert np.allclose(rot.values[i], [q[3], q[0], q[2], -q[1]], atol=1e-6)
        assert np.allclose(pos.values[i], [-t * 10, -t * 30, t * 20], atol=1e-5)
    assert not scale.animated and scale.values.tolist() == [[0.5, 0.5, 0.5]]


def test_the_clip_file_reads_back():
    d = clips.decode(full_clip(), skeleton())
    data = d.encode()
    back = clipfile.decode(data, d.frames)
    assert [(t.bone, t.attribute, t.animated) for t in back] == [(t.bone, t.attribute, t.animated) for t in d.tracks]
    for t, b in zip(d.tracks, back):
        assert np.array_equal(np.array(b.values, dtype=np.float32), t.values)
    fast = clips.read_file(data, d.frames)
    assert all(np.array_equal(fast[(t.bone, t.attribute)], t.values) for t in d.tracks)


def test_a_looping_clip_ends_where_it_starts():
    d = clips.decode(full_clip(loop=True), skeleton())
    assert all(np.array_equal(t.values[-1], t.values[0]) for t in d.tracks if t.animated)


def test_a_clip_on_a_bone_below_the_root():
    """Studio's hand poses bind paths below the hand, not below the skeleton's root."""
    d = clips.decode(tree([binding(h("b/c"), 3), binding(h("b"), 3)], constant=[2, 2, 2, 3, 3, 3]), skeleton())
    assert [t.bone for t in d.tracks] == [1, 2]


@pytest.mark.parametrize("t, reason", [
    (tree([binding(h("x"), 3)], constant=[1, 1, 1]), "not_body"),
    (tree([], legacy=True), "legacy"),
])
def test_skips(t, reason):
    with pytest.raises(clips.Skip) as e:
        clips.decode(t, skeleton())
    assert e.value.reason == reason


def test_sample_times_end_at_the_clip_end():
    frames, times = clips.sample_times(0.0, 1.0 / 24)
    assert frames == 1 and times.tolist() == [0.0, 1.0 / 24]
