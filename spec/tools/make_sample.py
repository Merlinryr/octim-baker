"""Write the OCTIM_octahedral_impostor v1 reference sample and its test vectors.

The sample is an analytic tree (two spheres + a cylinder) ray-traced per view, so it needs no DCC.
Encoding goes through the octim core (python/octim). Needs numpy.
Usage: python spec/tools/make_sample.py [out_dir]
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "python"))
from octim import Baker  # noqa: E402
from octim.grid import cell_to_dir, dir_to_grid, frame_basis  # noqa: E402
from octim.pixels import EDGE_ALPHA, ROWS  # noqa: E402

N, S, SS = 8, 64, 2  # views per side, pixels per cell, supersamples per axis
LAYOUT = "hemi"

# --- analytic tree --------------------------------------------------------------------------------
SPHERES = [((0.0, 1.7, 0.0), 0.9), ((0.45, 2.2, 0.25), 0.55)]
TRUNK = ((0.0, 0.0), 0.15, (0.0, 1.3))  # axis xz, radius, y range
LO, HI = np.array([-0.9, 0.0, -0.9]), np.array([1.0, 2.75, 0.9])
CENTER = (LO + HI) / 2
RADIUS = float(np.linalg.norm(HI - CENTER))


def trace(o, d):
    """o, d: (k, 3). Returns hit mask, albedo (linear), normal, ray distance."""
    t = np.full(len(o), np.inf)
    nrm = np.zeros_like(o)
    col = np.zeros_like(o)
    for c, rad in SPHERES:
        oc = o - c
        b = np.einsum("ij,ij->i", oc, d)
        h = b * b - (np.einsum("ij,ij->i", oc, oc) - rad * rad)
        th = -b - np.sqrt(np.maximum(h, 0))
        m = (h >= 0) & (th > 0) & (th < t)
        t[m] = th[m]
        nrm[m] = (o[m] + d[m] * th[m, None] - c) / rad
        col[m] = (0.20, 0.42, 0.10)
    (cx, cz), rad, (y0, y1) = TRUNK
    ox, oz, dx, dz = o[:, 0] - cx, o[:, 2] - cz, d[:, 0], d[:, 2]
    a = dx * dx + dz * dz
    b = ox * dx + oz * dz
    h = b * b - a * (ox * ox + oz * oz - rad * rad)
    th = (-b - np.sqrt(np.maximum(h, 0))) / np.maximum(a, 1e-12)
    y = o[:, 1] + d[:, 1] * th
    m = (a > 1e-9) & (h >= 0) & (th > 0) & (th < t) & (y >= y0) & (y <= y1)
    t[m] = th[m]
    p = o[m] + d[m] * th[m, None]
    nrm[m] = np.stack([p[:, 0] - cx, np.zeros(len(p)), p[:, 2] - cz], 1) / rad
    col[m] = (0.30, 0.17, 0.08)
    hit = np.isfinite(t)
    t = np.where(hit, t, 0)
    pos = o + d * t[:, None]
    speckle = 0.75 + 0.5 * np.modf(np.abs(np.sin(pos @ [12.9898, 78.233, 37.719]) * 43758.5453))[0]
    return hit, col * speckle[:, None], nrm, t


def render(view):
    """The passes a DCC would render for one octim camera: color, alpha, normal, distance."""
    f, r, u = (np.array(view[k]) for k in ("direction", "right", "up"))
    k = S * SS
    s = (np.arange(k) + 0.5) / k * 2 - 1  # -1..1, left to right / bottom to top
    X, Y = np.meshgrid(s, s[::-1])  # image rows top to bottom
    o = np.array(view["position"]) + (X.reshape(-1, 1) * r + Y.reshape(-1, 1) * u) * view["ortho_size"] / 2
    hit, col, nrm, t = trace(o, np.tile(-f, (len(o), 1)))

    def down(x):  # sum SS x SS blocks
        return x.reshape(S, SS, S, SS, -1).sum((1, 3))

    w = down(hit[:, None].astype(float))
    safe = np.maximum(w, 1e-9)
    return (down(col * hit[:, None]) / safe, w[..., 0] / SS**2,
            down(nrm * hit[:, None]) / safe, (down((t * hit)[:, None]) / safe)[..., 0])


def check_sample(b):
    """Self-check of the written data against the spec text (§4, §5, §6)."""
    for k in range(N * N):
        i, j = k % N, k // N
        a8 = b.albedo[(N - 1 - j) * S:(N - j) * S, i * S:(i + 1) * S, 3]
        inside = a8 / 255 > EDGE_ALPHA
        L, R = (int(w) for w in b.words[k])
        for row in range(ROWS):
            ql, qr = (L >> 4 * row) & 15, (R >> 4 * row) & 15
            cols = np.where(inside[S - (row + 1) * S // ROWS:S - row * S // ROWS].any(0))[0]
            if (ql, qr) == (15, 0):
                assert len(cols) == 0, (k, row)
            else:
                assert cols[0] / S >= ql / 32 and (cols[-1] + 1) / S <= (qr + 17) / 32, (k, row)
        ys, xs = np.nonzero(inside)
        assert (np.hypot((xs + 0.5) / S - 0.5, (ys + 0.5) / S - 0.5) <= b.silhouette[k]).all(), k
    # known trunk points seen from the horizon cells: project with §4.1 only, check §4.2-4.3
    (cx, cz), trunk_r, _ = TRUNK
    for i, j in ((0, N - 1), (N - 1, 0), (0, 0), (N - 1, N - 1), (3, 0)):
        f = cell_to_dir(i, j, N, LAYOUT)
        r, u = frame_basis(f)
        P = np.array([cx, 0.6, cz]) + f * trunk_r
        cu, cv = (P - CENTER) @ r / (2 * RADIUS) + 0.5, (P - CENTER) @ u / (2 * RADIUS) + 0.5
        x, y = int((i + cu) * S), int((N - 1 - j + 1 - cv) * S)
        assert b.albedo[y, x, 3] == 255, (i, j)
        n = b.normal_depth[y, x, :3] / 255 * 2 - 1
        assert n @ f > 0.95, (i, j, n)
        along = (0.5 - b.normal_depth[y, x, 3] / 255) * 2 * RADIUS
        assert abs(along - (P - CENTER) @ f) < 0.03, (i, j, along)


def test_vectors():
    out = []
    for layout in ("hemi", "full"):
        for n in (8, 9):
            for i, j in ((0, 0), (0, n - 1), (n - 1, 0), (n // 2, n // 2), (1, 2)):
                d = cell_to_dir(i, j, n, layout)
                g = dir_to_grid(d, n, layout)
                # full layout: the 4 corners are all straight down, so check the direction, not the cell
                back = cell_to_dir(*(round(x) for x in g), n, layout)
                assert np.allclose(back, d, atol=1e-9) and np.allclose(g, np.round(g), atol=1e-9), (layout, n, i, j, g)
                r, u = frame_basis(d)
                out.append(dict(layout=layout, grid=n, cell=[i, j], dir=np.round(d, 9).tolist(),
                                right=np.round(r, 9).tolist(), up=np.round(u, 9).tolist()))
    return out


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1] / "samples")
    out.mkdir(parents=True, exist_ok=True)
    b = Baker(radius=RADIUS, center=CENTER, grid=N, cell=S, layout=LAYOUT)
    for view in b.views():
        b.add_view(view["i"], view["j"], *render(view))
    check_sample(b)
    (out / "tree.glb").write_bytes(b.glb(name="tree_impostor"))
    (out / "test_vectors.json").write_text(json.dumps(test_vectors(), indent=1))
    print(f"wrote {out / 'tree.glb'} ({(out / 'tree.glb').stat().st_size} bytes), radius {RADIUS:.4f}")


if __name__ == "__main__":
    main()
