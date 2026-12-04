"""The game's character item lists (list/characustom/*.unity3d): MessagePack `ChaListData` in
TextAssets, one per category and distribution, each row an item id's values by the list's keys."""

from __future__ import annotations

from ..msgpack import MsgPackError, unpack
from ..reader import Reader


def text_bytes(tree: dict) -> bytes:
    raw = tree.get("m_Script", b"")
    return raw.encode("utf-8", "surrogateescape") if isinstance(raw, str) else bytes(raw)


def read_lists(reader: Reader, folder: str) -> dict[int, dict[int, dict[str, str]]]:
    """{category: {id: {key: value}}} over every list bundle of the folder."""
    out: dict[int, dict[int, dict[str, str]]] = {}
    for bundle in reader.bundles(folder):
        s = reader.store(bundle)
        for ref in s.refs("TextAsset"):
            try:
                d = unpack(text_bytes(s.tree(ref)))
            except MsgPackError:
                continue
            if not isinstance(d, dict) or "dictList" not in d:
                continue
            keys = d["lstKey"]
            rows = out.setdefault(d["categoryNo"], {})
            for item, values in d["dictList"].items():
                rows[int(item)] = dict(zip(keys, values))
    return out
