"""Per-cell pixel work: un-premultiply, smooth fill (spec §4.4), sRGB, strips (§5), silhouette (§6).
Images are row-major, top row first."""
import numpy as np

EDGE_ALPHA = 0.3  # spec §5: coverage that counts for strips and silhouette
ROWS = 8


def unpremultiply(color, alpha):
    a = alpha[..., None]
    return np.where(a > 1e-6, color / np.maximum(a, 1e-6), 0.0)


def smooth_fill(cells, known):
    """Fill each unknown texel from the known texels of its cell, coarse to fine (push-pull):
    coverage-weighted 2x2 averages down to 1x1, then each level's holes take the coarser value.
    Smooth fills compress far better than nearest-texel copies (lossless and KTX2 alike).
    cells: (k, S, S, C), known: (k, S, S). Known texels and cells with no known texel are unchanged."""
    k, s = known.shape[:2]
    p = 1 << (s - 1).bit_length()  # pad to a power of two with weight 0 (cells are multiples of 8, not of 2^n)
    w = np.zeros((k, p, p, 1))
    w[:, :s, :s, 0] = known
    x = np.zeros((k, p, p, cells.shape[-1]))
    x[:, :s, :s] = cells
    levels = [(x * w, w)]
    while levels[-1][1].shape[1] > 1:
        a, b = levels[-1]
        n = a.shape[1] // 2
        levels.append((a.reshape(k, n, 2, n, 2, -1).sum((2, 4)), b.reshape(k, n, 2, n, 2, 1).sum((2, 4))))
    fill = levels[-1][0] / np.maximum(levels[-1][1], 1e-12)
    for a, b in reversed(levels[:-1]):
        fill = np.where(b > 0, a / np.maximum(b, 1e-12), fill.repeat(2, 1).repeat(2, 2))
    keep = known | ~known.any((1, 2))[:, None, None]
    return np.where(keep[..., None], cells, fill[:, :s, :s]).astype(cells.dtype)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def half_res(albedo, normal_depth):
    """2x2 box downsample of both uint8 atlases (never crosses cells: cell sizes are even); normals renormalized.
    shortcut: sRGB albedo is averaged as stored, slightly darker than a linear average; average in linear if it shows."""
    box = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, -1).astype(np.float32).mean((1, 3))
    alb, nd = box(albedo), box(normal_depth)
    n = nd[..., :3] / 127.5 - 1
    nd[..., :3] = (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5) * 255
    return alb.round().astype(np.uint8), nd.round().clip(0, 255).astype(np.uint8)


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
