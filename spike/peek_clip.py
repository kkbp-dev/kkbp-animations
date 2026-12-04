"""Spike: dump the structure of one KK AnimationClip as UnityPy reads it."""
import sys, UnityPy
path, name = sys.argv[1], sys.argv[2]
env = UnityPy.load(path)
for obj in env.objects:
    if obj.type.name != "AnimationClip":
        continue
    clip = obj.read()
    if clip.m_Name != name:
        continue
    print([a for a in dir(clip) if a.startswith("m_")])
    mc = clip.m_MuscleClip
    print("muscle clip attrs", [a for a in dir(mc) if a.startswith("m_")])
    c = mc.m_Clip.data
    print("clip attrs", [a for a in dir(c) if a.startswith("m_")])
    s = c.m_StreamedClip; d = c.m_DenseClip; k = c.m_ConstantClip
    print("streamed", s.curveCount, len(s.data))
    print("dense", d.m_FrameCount, d.m_CurveCount, d.m_SampleRate, d.m_BeginTime, len(d.m_SampleArray))
    print("const", len(k.data))
    print("start/stop", mc.m_StartTime, mc.m_StopTime, clip.m_SampleRate, clip.m_Legacy, clip.m_Compressed, getattr(clip,'m_WrapMode',None))
    print("loop", mc.m_LoopTime, getattr(mc,'m_LoopBlend',None))
    b = clip.m_ClipBindingConstant
    print("bindings", len(b.genericBindings), b.genericBindings[0], len(b.pptrCurveMapping))
    from collections import Counter
    print(Counter((g.typeID, g.attribute) for g in b.genericBindings))
    print("vals", [a for a in dir(c) if 'Binding' in a], getattr(c, 'm_Binding', None) is not None)
    print("valueArrayDelta", len(mc.m_ValueArrayDelta), "indexArray", len(getattr(mc,'m_IndexArray',[]) or []))
    print("events", len(clip.m_Events))
