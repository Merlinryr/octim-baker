"""Per-cell pixel work: un-premultiply, nearest fill (spec §4.4), sRGB, strips (§5), silhouette (§6).
Images are row-major, top row first."""
import numpy as np

EDGE_ALPHA = 0.3  # spec §5: coverage that counts for strips and silhouette
ROWS = 8


def unpremultiply(color, alpha):
    a = alpha[..., None]
    return np.where(a > 1e-6, color / np.maximum(a, 1e-6), 0.0)


def nearest_fill(cells, known):
    """Copy into each unknown texel the value of its nearest known texel in the same cell.
    cells: (k, S, S, C), known: (k, S, S). Jump flooding, log2(S) passes; cells without any
    known texel are returned unchanged."""
    k, s = known.shape[:2]
    big = np.int64(1 << 20)  # "no seed"; int64 so squared distances do not overflow
    yy, xx = np.mgrid[0:s, 0:s].astype(np.int64)
    sy = np.where(known, yy, big)
    sx = np.where(known, xx, big)
    step = s // 2
    while step >= 1:
        for dy in (-step, 0, step):
            for dx in (-step, 0, step):
                if dy == dx == 0:
                    continue
                cy, cx = np.full_like(sy, big), np.full_like(sx, big)
                ys, yd = (slice(dy, None), slice(0, s - dy)) if dy > 0 else (slice(0, s + dy), slice(-dy, None))
                xs, xd = (slice(dx, None), slice(0, s - dx)) if dx > 0 else (slice(0, s + dx), slice(-dx, None))
                cy[:, yd, xd] = sy[:, ys, xs]
                cx[:, yd, xd] = sx[:, ys, xs]
                better = (cy - yy) ** 2 + (cx - xx) ** 2 < (sy - yy) ** 2 + (sx - xx) ** 2
                sy, sx = np.where(better, cy, sy), np.where(better, cx, sx)
        step //= 2
    found = sy < big
    ci = np.broadcast_to(np.arange(k)[:, None, None], sy.shape)
    out = cells.copy()
    fill = found & ~known
    out[fill] = cells[ci[fill], sy[fill], sx[fill]]
    return out


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def strips_and_silhouette(a8):
    """Spec §5-§6 for one cell from its 8-bit alpha. Returns (L, R, silhouette)."""
    s = a8.shape[0]
    band = s // ROWS
    inside = a8 / 255 > EDGE_ALPHA
    left = right = 0
    for row in range(ROWS):  # row 0 = bottom
        cols = np.where(inside[s - (row + 1) * band:s - row * band].any(0))[0]
        if len(cols) == 0:
            ql, qr = 15, 0
        else:
            ql = int(np.clip(np.floor(cols[0] / s * 32), 0, 15))
            qr = int(np.clip(np.ceil((cols[-1] + 1) / s * 32), 17, 32)) - 17
            if (ql, qr) == (15, 0):
                ql = 14
        left |= ql << (4 * row)
        right |= qr << (4 * row)
    ys, xs = np.nonzero(inside)
    d = np.hypot((xs + 0.5) / s - 0.5, (ys + 0.5) / s - 0.5)
    sil = float(np.ceil(d.max() * s + 1) / s) if len(d) else 0.0
    return left, right, sil


def decode_strips(left, right):
    """[(left, right) or None] per row, row 0 = bottom, in cell units."""
    out = []
    for row in range(ROWS):
        ql, qr = (left >> 4 * row) & 15, (right >> 4 * row) & 15
        out.append(None if (ql, qr) == (15, 0) else (ql / 32, (qr + 17) / 32))
    return out
