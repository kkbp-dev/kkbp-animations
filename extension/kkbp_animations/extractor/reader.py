"""Reading a Game's lists and controllers across its bundles.

`Reader` opens bundles as Source Lists name them (paths under the asset folder, with forward slashes),
keeps a few open, records every game file it reads (the Manifest's sources), and names Clips by
`Origin`: the bundle that holds them and their object id, which stay valid after the bundle is closed.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

from .controllers import Controller, Leaf, Blend, Motion, read_controller, read_override, override_base
from .games import Install
from .unity import Ref, Store


@dataclass(frozen=True, order=True)
class Origin:
    """A game Clip: its bundle (a path relative to the game folder) and its object id there."""
    bundle: str
    path_id: int


class ListError(ValueError):
    """A Source List the Extractor can't read as the Game's data describes it."""


class MissingController(ListError):
    """A list names a controller its bundle doesn't hold (or a bundle that isn't in the files)."""


def _open_unity(paths, cabs=None) -> Store:
    from .unity import UnityStore
    return UnityStore(paths, cabs)


class Reader:
    def __init__(self, install: Install, open_store: Callable[[list[Path]], Store] | None = None, keep: int = 4,
                 cabs: dict[str, Path] | None = None):
        self.install = install
        self._open = open_store or (lambda paths: _open_unity(paths, cabs))
        self._stores: OrderedDict[str, Store] = OrderedDict()
        self._keep = keep
        self._controllers: dict[tuple[str, str], tuple[Controller, dict[Ref, Origin]]] = {}
        self.read: set[Path] = set()

    def close(self):
        for s in self._stores.values():
            s.close()
        self._stores.clear()

    def path(self, relative: str) -> Path:
        return self.install.asset(relative)

    def store(self, relative: str) -> Store:
        s = self._stores.get(relative)
        if s is not None:
            self._stores.move_to_end(relative)
            return s
        path = self.path(relative)
        if not path.is_file():
            raise MissingController(f"{relative} isn't in the game files")
        s = self._open([path])
        self.read.add(path)
        self.read.update(Path(p) for p in getattr(s, "loaded", ()))
        self._stores[relative] = s
        while len(self._stores) > self._keep:
            _, old = self._stores.popitem(last=False)
            old.close()
        return s

    def origin(self, store: Store, ref: Ref) -> Origin:
        return Origin(self.install.relative(store.bundle_of(ref)), ref[1])

    def bundles(self, folder: str) -> list[str]:
        """The bundles in a folder under the asset folder, as relative paths, in name order."""
        base = self.path(folder)
        return [f"{folder}/{p.name}" for p in sorted(base.glob("*.unity3d"))] if base.is_dir() else []

    def monobehaviours(self, relative: str) -> Iterator[tuple[str, dict]]:
        s = self.store(relative)
        for ref in s.refs("MonoBehaviour"):
            t = s.tree(ref)
            yield t.get("m_Name", ""), t

    def text_assets(self, relative: str) -> Iterator[tuple[str, str]]:
        s = self.store(relative)
        for ref in s.refs("TextAsset"):
            t = s.tree(ref)
            text = t.get("m_Script", "")
            if isinstance(text, (bytes, bytearray)):
                text = bytes(text).decode("utf-8", "replace")
            yield t.get("m_Name", ""), text

    def controller(self, relative: str, name: str) -> tuple[Controller, dict[Ref, Origin]]:
        """The controller named `name` in a bundle (an override controller over its base), and the
        Origin of every Clip it names."""
        key = (relative, name)
        hit = self._controllers.get(key)
        if hit is not None:
            return hit
        s = self.store(relative)
        found = None
        for type_name in ("AnimatorController", "AnimatorOverrideController"):
            for ref in s.refs(type_name):
                if s.tree(ref).get("m_Name") == name:
                    found = (type_name, ref)
                    break
            if found:
                break
        if found is None:
            raise MissingController(f"{relative} has no controller {name!r}")
        type_name, ref = found
        if type_name == "AnimatorController":
            c = read_controller(s, ref)
        else:
            base_ref = override_base(s, ref)
            if base_ref is None or not s.is_loaded(base_ref):
                raise ListError(f"{relative}: the override controller {name!r} has no base controller loaded")
            c = read_override(s, ref, read_controller(s, base_ref))
        origins = {}
        for r in c.clips:
            if r is not None and s.is_loaded(r):
                origins[r] = self.origin(s, r)
        for m in c.states.values():
            for r in _refs(m):
                if s.is_loaded(r):
                    origins.setdefault(r, self.origin(s, r))
        self._controllers[key] = (c, origins)
        return c, origins

    def clip_name(self, relative: str, ref: Ref) -> str:
        return self.store(relative).name(ref)


def _refs(m: Motion) -> list[Ref]:
    if isinstance(m, Leaf):
        return [m.clip] if m.clip is not None else []
    return [r for _, ch in m.children for r in _refs(ch)]
