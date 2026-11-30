"""Write the OCTIM_octahedral_impostor v1 reference sample and its test vectors.

The sample is an analytic tree (two spheres + a cylinder) ray-traced per view, so it needs no DCC.
Dev tool only: needs numpy and Pillow.  Usage: python spec/tools/make_sample.py [out_dir]
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

EXT = "OCTIM_octahedral_impostor"
N, S, ROWS, SS = 8, 64, 8, 2  # views per side, pixels per cell, strip rows, supersamples per axis
LAYOUT = "hemi"
CUTOFF = 0.5
EDGE_ALPHA = 0.3  # spec §5: coverage that counts for strips; must stay below CUTOFF


def sgn(x):
    return 1.0 if x >= 0 else -1.0


# --- spec §3: view grid <-> direction (glTF axes, y up) -------------------------------------------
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


# --- analytic tree --------------------------------------------------------------------------------
SPHERES = [((0.0, 1.7, 0.0), 0.9), ((0.45, 2.2, 0.25), 0.55)]
TRUNK = ((0.0, 0.0), 0.15, (0.0, 1.3))  # axis xz, radius, y range
LO, HI = np.array([-0.9, 0.0, -0.9]), np.array([1.0, 2.75, 0.9])
CENTER = (LO + HI) / 2
RADIUS = float(np.linalg.norm(HI - CENTER))


def trace(o, d):
    """o, d: (k, 3). Returns hit mask, albedo (linear), normal, position."""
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
    pos = o + d * np.where(hit, t, 0)[:, None]
    speckle = 0.75 + 0.5 * np.modf(np.abs(np.sin(pos @ [12.9898, 78.233, 37.719]) * 43758.5453))[0]
    return hit, col * speckle[:, None], nrm, pos


def render_cell(f):
    r, u = frame_basis(f)
    k = S * SS
    s = (np.arange(k) + 0.5) / k * 2 - 1  # -1..1, left to right / bottom to top
    X, Y = np.meshgrid(s, s[::-1])  # image rows top to bottom
    o = CENTER + f * 2 * RADIUS + (X.reshape(-1, 1) * r + Y.reshape(-1, 1) * u) * RADIUS
    hit, col, nrm, pos = trace(o, np.tile(-f, (len(o), 1)))
    depth = 0.5 - (pos - CENTER) @ f / (2 * RADIUS)

    def down(x):  # average SS x SS blocks
        x = x.reshape(S, SS, S, SS, -1)
        return x.sum((1, 3))

    w = down(hit[:, None].astype(float))
    alpha = w[..., 0] / SS**2
    safe = np.maximum(w, 1e-9)
    rgb = down(col * hit[:, None]) / safe
    n = down(nrm * hit[:, None])
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    dep = down((depth * hit)[:, None]) / safe
    return alpha, rgb, n, dep[..., 0]


def fill(img, known):
    """spec §4.4: give empty texels the mean of their filled 4-neighbours, ring by ring."""
    img, known = img.copy(), known.copy()
    while not known.all():
        pi = np.pad(img, ((1, 1), (1, 1), (0, 0)))
        pk = np.pad(known, 1).astype(float)
        acc, cnt = np.zeros_like(img), np.zeros(known.shape)
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
            kk = pk[dy:dy + known.shape[0], dx:dx + known.shape[1]]
            acc += pi[dy:dy + known.shape[0], dx:dx + known.shape[1]] * kk[..., None]
            cnt += kk
        new = ~known & (cnt > 0)
        if not new.any():
            break
        img[new] = acc[new] / cnt[new, None]
        known |= new
    return img


def to_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


def strips_and_silhouette(a8):
    """spec §5 and §6, from the 8-bit alpha of one cell (image rows top to bottom)."""
    left = right = 0
    band = S // ROWS
    inside = a8 / 255 > EDGE_ALPHA
    for row in range(ROWS):  # row 0 = bottom
        cols = np.where(inside[S - (row + 1) * band:S - row * band].any(0))[0]
        if len(cols) == 0:
            ql, qr = 15, 0
        else:
            ql = int(np.clip(np.floor(cols[0] / S * 32), 0, 15))
            qr = int(np.clip(np.ceil((cols[-1] + 1) / S * 32), 17, 32)) - 17
            if (ql, qr) == (15, 0):
                ql = 14
        left |= ql << (4 * row)
        right |= qr << (4 * row)
    ys, xs = np.nonzero(inside)
    d = np.hypot((xs + 0.5) / S - 0.5, (ys + 0.5) / S - 0.5)
    sil = float(np.ceil(d.max() * S + 1) / S) if len(d) else 0.0
    return left, right, sil


def check_sample(albedo, normal_depth, packed, silhouette):
    """Self-check of the written data against the spec text (§4, §5, §6)."""
    words = packed.astype(np.uint32)
    for k in range(N * N):
        i, j = k % N, k // N
        a8 = albedo[(N - 1 - j) * S:(N - j) * S, i * S:(i + 1) * S, 3]
        inside = a8 / 255 > EDGE_ALPHA
        L, R = words[k, 0] | words[k, 1] << 16, words[k, 2] | words[k, 3] << 16
        for row in range(ROWS):
            ql, qr = (L >> 4 * row) & 15, (R >> 4 * row) & 15
            cols = np.where(inside[S - (row + 1) * S // ROWS:S - row * S // ROWS].any(0))[0]
            if (ql, qr) == (15, 0):
                assert len(cols) == 0, (k, row)
            else:
                assert cols[0] / S >= ql / 32 and (cols[-1] + 1) / S <= (qr + 17) / 32, (k, row)
        ys, xs = np.nonzero(inside)
        assert (np.hypot((xs + 0.5) / S - 0.5, (ys + 0.5) / S - 0.5) <= silhouette[k]).all(), k
    # known trunk points seen from the horizon cells: project with §4.1 only, check §4.2-4.3
    (cx, cz), trunk_r, _ = TRUNK
    for i, j in ((0, N - 1), (N - 1, 0), (0, 0), (N - 1, N - 1), (3, 0)):
        f = cell_to_dir(i, j, N, LAYOUT)
        r, u = frame_basis(f)
        P = np.array([cx, 0.6, cz]) + f * trunk_r
        cu, cv = (P - CENTER) @ r / (2 * RADIUS) + 0.5, (P - CENTER) @ u / (2 * RADIUS) + 0.5
        x, y = int((i + cu) * S), int((N - 1 - j + 1 - cv) * S)
        assert albedo[y, x, 3] == 255, (i, j)
        n = normal_depth[y, x, :3] / 255 * 2 - 1
        assert n @ f > 0.95, (i, j, n)
        along = (0.5 - normal_depth[y, x, 3] / 255) * 2 * RADIUS
        assert abs(along - (P - CENTER) @ f) < 0.03, (i, j, along)


def strip_card(radius):
    """spec §7: 8 strips x 4 vertices, 16 triangles, card plane z = 0 facing +Z."""
    fi, fj = (int(np.floor(g + 0.5)) for g in dir_to_grid(np.array([0.0, 0.0, 1.0]), N, LAYOUT))
    pos, uv0, strip, idx = [], [], [], []
    for row in range(ROWS):
        base = len(pos)
        for side, top in ((0, 0), (1, 0), (1, 1), (0, 1)):
            y01 = (row + top) / ROWS
            pos.append((radius * (2 * side - 1), radius * (2 * y01 - 1), 0.0))
            uv0.append(((fi + side) / N, 1 - (fj + y01) / N))
            strip.append((side, 2 * row + top))
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return (np.array(pos, np.float32), np.array(uv0, np.float32),
            np.array(strip, np.float32), np.array(idx, np.uint16))


def png(arr):
    b = io.BytesIO()
    Image.fromarray(arr, "RGBA").save(b, "PNG", optimize=True)
    return b.getvalue()


def write_glb(path, albedo, normal_depth, packed, silhouette):
    pos, uv0, strip, idx = strip_card(RADIUS)
    blobs = [  # (bytes, target, accessor spec or None)
        (pos.tobytes(), 34962, dict(componentType=5126, type="VEC3", count=len(pos),
                                    min=pos.min(0).tolist(), max=pos.max(0).tolist())),
        (uv0.tobytes(), 34962, dict(componentType=5126, type="VEC2", count=len(uv0))),
        (strip.tobytes(), 34962, dict(componentType=5126, type="VEC2", count=len(strip))),
        (idx.tobytes(), 34963, dict(componentType=5123, type="SCALAR", count=len(idx))),
        (packed.tobytes(), None, dict(componentType=5123, type="VEC4", count=N * N)),
        (silhouette.tobytes(), None, dict(componentType=5126, type="SCALAR", count=N * N)),
        (png(albedo), None, None),
        (png(normal_depth), None, None),
    ]
    bin_, views, accessors = b"", [], []
    for data, target, acc in blobs:
        view = dict(buffer=0, byteOffset=len(bin_), byteLength=len(data))
        if target:
            view["target"] = target
        views.append(view)
        if acc:
            accessors.append(dict(bufferView=len(views) - 1, **acc))
        bin_ += data + b"\0" * (-len(data) % 4)
    gltf = {
        "asset": {"version": "2.0", "generator": "octim make_sample.py"},
        "extensionsUsed": [EXT],
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "tree_impostor", "mesh": 0, "translation": CENTER.tolist()}],
        "meshes": [{
            "name": "tree_impostor",
            "primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1, "_STRIP": 2},
                            "indices": 3, "material": 0}],
            "extensions": {EXT: {
                "version": 1, "layout": LAYOUT, "grid": N, "radius": RADIUS,
                "center": CENTER.tolist(), "alphaCutoff": CUTOFF,
                "albedo": {"index": 0}, "normalDepth": {"index": 1},
                "strips": 4, "silhouette": 5,
            }},
        }],
        "materials": [{
            "name": "tree_impostor_fallback",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                     "metallicFactor": 0.0, "roughnessFactor": 1.0},
            "alphaMode": "MASK", "alphaCutoff": CUTOFF, "doubleSided": True,
        }],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "textures": [{"sampler": 0, "source": 0}, {"sampler": 0, "source": 1}],
        "images": [{"bufferView": 6, "mimeType": "image/png"},
                   {"bufferView": 7, "mimeType": "image/png"}],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(bin_)}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(bin_)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total)
                     + struct.pack("<II", len(js), 0x4E4F534A) + js
                     + struct.pack("<II", len(bin_), 0x004E4942) + bin_)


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
    W = N * S
    albedo = np.zeros((W, W, 4), np.uint8)
    normal_depth = np.zeros((W, W, 4), np.uint8)
    packed = np.zeros((N * N, 4), np.uint16)
    silhouette = np.zeros(N * N, np.float32)
    for j in range(N):
        for i in range(N):
            alpha, rgb, n, dep = render_cell(cell_to_dir(i, j, N, LAYOUT))
            known = alpha > 0
            rgb = fill(rgb, known)
            n = fill(n, known)
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
            dep = fill(dep[..., None], known)[..., 0] if known.any() else np.full_like(dep, 0.5)
            a8 = np.round(alpha * 255).astype(np.uint8)
            y0, x0 = (N - 1 - j) * S, i * S  # spec §4.1: j = 0 is the bottom row of the image
            albedo[y0:y0 + S, x0:x0 + S] = np.dstack([np.round(to_srgb(rgb) * 255), a8])
            normal_depth[y0:y0 + S, x0:x0 + S] = np.dstack(
                [np.round((n * 0.5 + 0.5) * 255), np.round(np.clip(dep, 0, 1) * 255)])
            left, right, silhouette[j * N + i] = strips_and_silhouette(a8)
            packed[j * N + i] = (left & 0xFFFF, left >> 16, right & 0xFFFF, right >> 16)
    check_sample(albedo, normal_depth, packed, silhouette)
    write_glb(out / "tree.glb", albedo, normal_depth, packed, silhouette)
    (out / "test_vectors.json").write_text(json.dumps(test_vectors(), indent=1))
    print(f"wrote {out / 'tree.glb'} ({(out / 'tree.glb').stat().st_size} bytes), radius {RADIUS:.4f}")


if __name__ == "__main__":
    main()
