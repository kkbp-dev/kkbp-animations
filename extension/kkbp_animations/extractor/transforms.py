"""Transform maths in Unity's own space: quaternions (x, y, z, w), TRS matrices, Euler angles.

Nothing here converts axes (space.py does). Arrays hold components on their last axis.
"""

from __future__ import annotations

import numpy as np


def quaternion_matrix(q) -> np.ndarray:
    """3 × 3 rotation matrices of unit quaternions (x, y, z, w)."""
    q = np.asarray(q, dtype=np.float64)
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0] = 1 - 2 * (y * y + z * z)
    m[..., 0, 1] = 2 * (x * y - z * w)
    m[..., 0, 2] = 2 * (x * z + y * w)
    m[..., 1, 0] = 2 * (x * y + z * w)
    m[..., 1, 1] = 1 - 2 * (x * x + z * z)
    m[..., 1, 2] = 2 * (y * z - x * w)
    m[..., 2, 0] = 2 * (x * z - y * w)
    m[..., 2, 1] = 2 * (y * z + x * w)
    m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def trs(t, q, s) -> np.ndarray:
    """The 4 × 4 matrix T·R·S, as a Unity Transform composes its local position, rotation and scale."""
    t, q, s = (np.asarray(a, dtype=np.float64) for a in (t, q, s))
    m = np.zeros(np.broadcast_shapes(t.shape[:-1], q.shape[:-1], s.shape[:-1]) + (4, 4))
    m[..., :3, :3] = quaternion_matrix(q) * s[..., None, :]
    m[..., :3, 3] = t
    m[..., 3, 3] = 1.0
    return m


def matrix_quaternion(r) -> np.ndarray:
    """The unit quaternion (x, y, z, w) of a 3 × 3 rotation matrix (orthonormal, det +1)."""
    r = np.asarray(r, dtype=np.float64)
    trace = r[0, 0] + r[1, 1] + r[2, 2]
    if trace > 0:
        s = np.sqrt(trace + 1.0) * 2
        q = [(r[2, 1] - r[1, 2]) / s, (r[0, 2] - r[2, 0]) / s, (r[1, 0] - r[0, 1]) / s, 0.25 * s]
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = np.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2
        q = [0.25 * s, (r[0, 1] + r[1, 0]) / s, (r[0, 2] + r[2, 0]) / s, (r[2, 1] - r[1, 2]) / s]
    elif r[1, 1] > r[2, 2]:
        s = np.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2
        q = [(r[0, 1] + r[1, 0]) / s, 0.25 * s, (r[1, 2] + r[2, 1]) / s, (r[0, 2] - r[2, 0]) / s]
    else:
        s = np.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2
        q = [(r[0, 2] + r[2, 0]) / s, (r[1, 2] + r[2, 1]) / s, 0.25 * s, (r[1, 0] - r[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def decompose(m) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Translation, rotation (x, y, z, w) and scale of a 4 × 4 matrix whose upper 3 × 3 is R·S (scale
    along the bone's own axes, no shear). Rotation is the nearest orthonormal matrix to R."""
    m = np.asarray(m, dtype=np.float64)
    scale = np.linalg.norm(m[:3, :3], axis=0)
    r = m[:3, :3] / scale
    u, _, vt = np.linalg.svd(r)
    r = u @ vt
    if np.linalg.det(r) < 0:   # a mirrored bone: put the flip in the scale
        r[:, 0] = -r[:, 0]
        scale[0] = -scale[0]
    return m[:3, 3].copy(), matrix_quaternion(r), scale


def multiply(a, b) -> np.ndarray:
    """Quaternion products a·b of (x, y, z, w) arrays."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], axis=-1)


def euler_quaternion(e) -> np.ndarray:
    """Unity Euler angles in degrees (x, y, z) as quaternions. Unity rotates about Z, then X, then Y:
    q = qY · qX · qZ."""
    e = np.radians(np.asarray(e, dtype=np.float64)) / 2
    zero = np.zeros(e.shape[:-1])
    qx = np.stack([np.sin(e[..., 0]), zero, zero, np.cos(e[..., 0])], axis=-1)
    qy = np.stack([zero, np.sin(e[..., 1]), zero, np.cos(e[..., 1])], axis=-1)
    qz = np.stack([zero, zero, np.sin(e[..., 2]), np.cos(e[..., 2])], axis=-1)
    return multiply(multiply(qy, qx), qz)
