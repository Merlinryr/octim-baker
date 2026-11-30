"""Spec §3: view grid <-> direction, frame basis, capture sphere and bake cameras (glTF axes, y up)."""
import numpy as np


def sgn(x):
    return 1.0 if x >= 0 else -1.0


def cell_to_dir(i, j, n, layout):
    ex, ey = i / (n - 1) * 2 - 1, j / (n - 1) * 2 - 1
    if layout == "hemi":
        px, py = (ex + ey) / 2, (ex - ey) / 2
        az = 1 - abs(px) - abs(py)
    else:
        px, py, az = ex, ey, 1 - abs(ex) - abs(ey)
        if az < 0:
            px, py = (1 - abs(ey)) * sgn(ex), (1 - abs(ex)) * sgn(ey)
    v = np.array([px, az, -py])
    return v / np.linalg.norm(v)


def dir_to_grid(d, n, layout):
    ax, ay, az = d[0], -d[2], d[1]
    if layout == "hemi":
        az = max(az, 0.0)
        s = max(abs(ax) + abs(ay) + az, 1e-8)
        px, py = ax / s, ay / s
        gx, gy = px + py, px - py
    else:
        s = abs(ax) + abs(ay) + abs(az)
        px, py = ax / s, ay / s
        if az < 0:
            px, py = (1 - abs(py)) * sgn(px), (1 - abs(px)) * sgn(py)
        gx, gy = px, py
    return (gx * 0.5 + 0.5) * (n - 1), (gy * 0.5 + 0.5) * (n - 1)


def frame_basis(f):
    r = np.cross([0.0, 1.0, 0.0], f)
    if np.linalg.norm(r) < 1e-6:  # straight up or down
        r = np.array([1.0, 0.0, 0.0])
    r /= np.linalg.norm(r)
    return r, np.cross(f, r)


def bounding_sphere(points):
    """Capture sphere: bbox center, radius to the farthest point. points: (k, 3) in glTF axes."""
    p = np.asarray(points, float)
    center = (p.min(0) + p.max(0)) / 2
    return center, float(np.linalg.norm(p - center, axis=1).max())


def views(grid, layout, radius, center):
    """Orthographic bake camera per cell: at center + 2R * direction, looking along -direction,
    ortho width and height 2R. Rendered distance z then maps to spec depth as (z - R) / 2R."""
    out = []
    for j in range(grid):
        for i in range(grid):
            f = cell_to_dir(i, j, grid, layout)
            r, u = frame_basis(f)
            out.append({"i": i, "j": j, "direction": f.tolist(), "right": r.tolist(), "up": u.tolist(),
                        "position": (np.asarray(center, float) + f * 2 * radius).tolist(),
                        "ortho_size": 2 * radius})
    return out
