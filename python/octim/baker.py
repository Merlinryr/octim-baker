"""Turn rendered views into atlases, strip table and silhouettes, then a GLB."""
import numpy as np

from . import glb, grid as grid_mod
from .pixels import EDGE_ALPHA, half_res, nearest_fill, smooth_fill, strips_and_silhouette, to_srgb, unpremultiply


class Baker:
    """Collects one rendered view per cell, then writes the impostor GLB.

    Render every camera from `views()` orthographically and pass its passes to `add_view`.
    Pass arrays are float, `cell x cell`, top row first, in glTF axes (y up).
    """

    def __init__(self, *, radius, center, grid=8, cell=256, layout="hemi", alpha_cutoff=0.5):
        if not (isinstance(grid, int) and grid >= 2):
            raise ValueError(f"grid must be an integer >= 2, got {grid!r}")
        if not (isinstance(cell, int) and cell >= 8 and cell % 8 == 0):
            raise ValueError(f"cell must be a positive multiple of 8, got {cell!r}")
        if layout not in ("hemi", "full"):
            raise ValueError(f"layout must be 'hemi' or 'full', got {layout!r}")
        if not radius > 0:
            raise ValueError(f"radius must be > 0, got {radius!r}")
        if not EDGE_ALPHA < alpha_cutoff <= 1:
            raise ValueError(f"alpha_cutoff must be in ({EDGE_ALPHA}, 1], got {alpha_cutoff!r}")
        self.grid, self.cell, self.layout, self.alpha_cutoff = grid, cell, layout, alpha_cutoff
        self.radius, self.center = float(radius), [float(c) for c in center]
        w = grid * cell
        self.albedo = np.zeros((w, w, 4), np.uint8)
        self.normal_depth = np.zeros((w, w, 4), np.uint8)
        self.words = np.zeros((grid * grid, 2), np.uint32)
        self.silhouette = np.zeros(grid * grid, np.float32)
        self.added = np.zeros(grid * grid, bool)

    def views(self):
        return grid_mod.views(self.grid, self.layout, self.radius, self.center)

    def add_view(self, i, j, color, alpha, normal, distance, premultiplied=False):
        """color: (S,S,3) linear RGB. alpha: (S,S) coverage. normal: (S,S,3) object-space unit normal.
        distance: (S,S) distance from the camera plane. Texels with alpha == 0, or with a distance
        that is not finite or lies beyond the capture sphere, are filled from the valid texels (smooth fill)."""
        s = self.cell
        for nm, a, shape in (("color", color, (s, s, 3)), ("alpha", alpha, (s, s)),
                             ("normal", normal, (s, s, 3)), ("distance", distance, (s, s))):
            if np.shape(a) != shape:
                raise ValueError(f"view ({i}, {j}): {nm} has shape {np.shape(a)}, expected {shape}")
        if not (0 <= i < self.grid and 0 <= j < self.grid):
            raise ValueError(f"view ({i}, {j}) is outside the {self.grid}x{self.grid} grid")
        alpha = np.clip(np.asarray(alpha, np.float32), 0, 1)
        color = np.asarray(color, np.float32)
        if premultiplied:
            color = unpremultiply(color, alpha)
        distance = np.asarray(distance, np.float32)
        depth = (distance - self.radius) / (2 * self.radius)
        # renderers may report background depth (e.g. 1e10) on partly covered edge texels:
        # anything beyond the back of the capture sphere is treated as missing and filled
        known = (alpha > 0) & np.isfinite(distance) & (distance <= 3.01 * self.radius)
        stack = np.dstack([color, np.asarray(normal, np.float32), depth])
        if known.any():  # color and normals: smooth (compresses well); depth: nearest, continuous at the outline
            stack[..., :6] = smooth_fill(stack[None, ..., :6], known[None])[0]
            stack[..., 6:] = nearest_fill(stack[None, ..., 6:], known[None])[0]
        else:
            stack[..., 6] = 0.5  # spec §4.4: empty cell
        n = stack[..., 3:6]
        n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
        a8 = np.round(alpha * 255).astype(np.uint8)
        y0, x0 = (self.grid - 1 - j) * s, i * s  # spec §4.1: j = 0 is the bottom row of the image
        self.albedo[y0:y0 + s, x0:x0 + s] = np.dstack([np.round(to_srgb(stack[..., :3]) * 255), a8])
        self.normal_depth[y0:y0 + s, x0:x0 + s] = np.dstack(
            [np.round((n * 0.5 + 0.5) * 255), np.round(np.clip(stack[..., 6], 0, 1) * 255)])
        k = j * self.grid + i
        left, right, self.silhouette[k] = strips_and_silhouette(a8)
        self.words[k] = (left, right)
        self.added[k] = True

    def glb(self, image_format="png", name="impostor", max_page=glb.MAX_PAGE, half=False):
        """GLB bytes. half: views at half resolution (a quarter of the memory) for low-memory devices."""
        missing = int((~self.added).sum())
        if missing:
            raise RuntimeError(f"{missing} of {self.added.size} views were never added")
        if half and self.cell % 16:
            raise ValueError(f"a half-resolution file needs a cell size that is a multiple of 16, got {self.cell}")
        albedo, normal_depth = half_res(self.albedo, self.normal_depth) if half else (self.albedo, self.normal_depth)
        return glb.write(albedo, normal_depth, self.words, self.silhouette,
                         grid=self.grid, layout=self.layout, radius=self.radius, center=self.center,
                         alpha_cutoff=self.alpha_cutoff, image_format=image_format, name=name, max_page=max_page)

    def glbs(self, image_format="png", name="impostor", half=False):
        """{file-name suffix: GLB bytes}: "" is the full file, "_half" (if half) the one for low-memory devices."""
        return {"": self.glb(image_format, name)} | ({"_half": self.glb(image_format, name, half=True)} if half else {})
