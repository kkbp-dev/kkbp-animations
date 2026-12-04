"""The one place Unity's axes are converted (CLAUDE.md, "One space").

Two targets:
- **Blender's space**, for the Clip Bundle (bundle/README.md, "Conventions"): right-handed, +Z up.
  A Unity vector (x, y, z) is (−x, −z, y), a quaternion (x, y, z, w) is [w, x, z, −y] and a scale
  (x, y, z) is (x, z, y).
- **glTF's space**, for the Reference Characters' Export Bundles, as KKBP's exporters write them
  (KKBP's export-bundle.md, "Meshes"): right-handed, +Y up, X negated. A vector (x, y, z) is
  (−x, y, z), a quaternion (x, y, z, w) is (x, −y, −z, w), and a matrix M is S·M·S with S = diag(−1, 1, 1).

Every function takes and returns numpy arrays whose last axis holds the components, so whole tracks
convert at once.
"""

from __future__ import annotations

import numpy as np

_NEGATE_X = np.diag([-1.0, 1.0, 1.0, 1.0])


# --- Blender's space: the Clip Bundle ---------------------------------------------------------------

def vector_to_blender(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return np.stack([-v[..., 0], -v[..., 2], v[..., 1]], axis=-1)


def quaternion_to_blender(q) -> np.ndarray:
    """A Unity quaternion (x, y, z, w) as Blender's [w, x, y, z]."""
    q = np.asarray(q, dtype=np.float64)
    return np.stack([q[..., 3], q[..., 0], q[..., 2], -q[..., 1]], axis=-1)


def scale_to_blender(s) -> np.ndarray:
    s = np.asarray(s, dtype=np.float64)
    return np.stack([s[..., 0], s[..., 2], s[..., 1]], axis=-1)


# --- glTF's space: the Export Bundles ---------------------------------------------------------------

def vector_to_gltf(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return np.stack([-v[..., 0], v[..., 1], v[..., 2]], axis=-1)


def quaternion_to_gltf(q) -> np.ndarray:
    """A Unity quaternion (x, y, z, w) as glTF's (x, y, z, w)."""
    q = np.asarray(q, dtype=np.float64)
    return np.stack([q[..., 0], -q[..., 1], -q[..., 2], q[..., 3]], axis=-1)


def matrix_to_gltf(m) -> np.ndarray:
    """A 4 × 4 Unity matrix (or a stack of them) in glTF's space."""
    return _NEGATE_X @ np.asarray(m, dtype=np.float64) @ _NEGATE_X


def direction_to_gltf(v) -> np.ndarray:
    """A normal or tangent direction; a tangent's fourth component (its handedness) flips with X."""
    v = np.asarray(v, dtype=np.float64)
    if v.shape[-1] == 4:
        return np.stack([-v[..., 0], v[..., 1], v[..., 2], -v[..., 3]], axis=-1)
    return vector_to_gltf(v)


def triangles_to_gltf(t) -> np.ndarray:
    """Triangle indices with their winding reversed, as negating X mirrors the mesh."""
    t = np.asarray(t).reshape(-1, 3)
    return t[:, [0, 2, 1]].reshape(-1)
