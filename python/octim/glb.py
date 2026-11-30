"""GLB read/write for OCTIM_octahedral_impostor v1/v2 (spec §2, §4.5, §5-§7)."""
import io
import json
import os
import shutil
import struct
import subprocess
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .grid import dir_to_grid
from .pixels import ROWS

EXT = "OCTIM_octahedral_impostor"
VERSION = 2  # highest version written: KTX2 files (separate depth, pages); PNG/WebP stay 1
MAX_PAGE = 2048  # KTX2 page side in texels: loads on devices limited to 4096, with headroom
# ktx create args per atlas: UASTC + zstd. Depth skips RDO: it drives the parallax step (RDO: p99 error 1 -> 4 / 255).
KTX2 = {
    "albedo": ["--format", "R8G8B8A8_SRGB", "--assign-tf", "srgb", "--uastc-rdo", "--uastc-rdo-l", "1"],
    "normal": ["--format", "R8G8B8_UNORM", "--assign-tf", "linear", "--uastc-rdo", "--uastc-rdo-l", "1"],
    "depth": ["--format", "R8_UNORM", "--assign-tf", "linear"],
}


def strip_card(radius, grid, layout, cells=None):
    """Spec §7: 8 strips x 4 vertices, 16 triangles, card plane z = 0 facing +Z. TEXCOORD_0 shows the front view
    inside its page of cells x cells views (§4.7; default: one page). Returns (pos, uv0, strip, idx, page)."""
    cells = cells or grid
    fi, fj = (int(np.floor(g + 0.5)) for g in dir_to_grid(np.array([0.0, 0.0, 1.0]), grid, layout))
    page, (fi, fj) = (fj // cells) * -(-grid // cells) + fi // cells, (fi % cells, fj % cells)
    pos, uv0, strip, idx = [], [], [], []
    for row in range(ROWS):
        base = len(pos)
        for side, top in ((0, 0), (1, 0), (1, 1), (0, 1)):
            y01 = (row + top) / ROWS
            pos.append((radius * (2 * side - 1), radius * (2 * y01 - 1), 0.0))
            uv0.append(((fi + side) / cells, 1 - (fj + y01) / cells))
            strip.append((side, 2 * row + top))
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return (np.array(pos, "<f4"), np.array(uv0, "<f4"), np.array(strip, "<f4"), np.array(idx, "<u2"), page)


def pages(atlas, grid, cells):
    """Split a (W, W, C) atlas into pages of cells x cells views, page p = pj * P + pi (spec §4.7).
    Views past the grid stay zero."""
    s, n = atlas.shape[0] // grid, -(-grid // cells)
    out = np.zeros((n * n, cells * s, cells * s, atlas.shape[2]), atlas.dtype)
    for j in range(grid):
        for i in range(grid):
            lj, li = j % cells, i % cells  # j = 0 is the bottom row in the atlas and in each page (§4.1)
            src = atlas[(grid - 1 - j) * s:(grid - j) * s, i * s:(i + 1) * s]
            out[(j // cells) * n + i // cells, (cells - 1 - lj) * s:(cells - lj) * s, li * s:(li + 1) * s] = src
    return out


def png(rgba):
    """Minimal deterministic RGBA8 PNG encoder (Sub filter, zlib level 6); no Pillow needed."""
    h, w, _ = rgba.shape
    rows = np.ascontiguousarray(rgba, np.uint8).reshape(h, w * 4)
    filt = rows.copy()
    filt[:, 4:] = rows[:, 4:] - rows[:, :-4]  # uint8 wraps mod 256, as PNG requires
    raw = np.hstack([np.ones((h, 1), np.uint8), filt]).tobytes()

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def webp(rgba):
    """Lossless WebP via Pillow, else OpenImageIO (bundled with Blender)."""
    rgba = np.ascontiguousarray(rgba, np.uint8)
    try:
        from PIL import Image
        b = io.BytesIO()
        Image.fromarray(rgba, "RGBA").save(b, "WEBP", lossless=True, exact=True, method=4)
        return b.getvalue()
    except ImportError:
        pass
    try:
        import OpenImageIO as oiio
    except ImportError as e:
        raise RuntimeError("image_format 'webp' needs Pillow or OpenImageIO; use 'png' or install Pillow") from e
    # OIIO has no `exact` switch, so libwebp would zero RGB under alpha 0 (spec §4.2/§4.4): lift alpha 0 to 1/255.
    rgba = rgba.copy()
    rgba[..., 3] = np.maximum(rgba[..., 3], 1)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "atlas.webp")
        spec = oiio.ImageSpec(rgba.shape[1], rgba.shape[0], 4, "uint8")
        spec.attribute("compression", "lossless")
        spec.attribute("oiio:UnassociatedAlpha", 1)
        out = oiio.ImageOutput.create(path)
        if not out or not out.open(path, spec) or not out.write_image(rgba) or not out.close():
            raise RuntimeError(f"OpenImageIO WebP write failed: {oiio.geterror()}")
        with open(path, "rb") as fh:
            return fh.read()


def ktx2(rgba, kind):
    """UASTC KTX2 through the `ktx` tool (KTX-Software >= 4.3). kind: a KTX2 key; channels the format lacks are dropped."""
    exe = shutil.which("ktx")
    if not exe:
        raise RuntimeError("image_format 'ktx2' needs the `ktx` tool (KTX-Software 4.3+) on PATH; use 'png' or 'webp'")
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "in.png"), os.path.join(d, "out.ktx2")
        with open(src, "wb") as fh:
            fh.write(png(rgba))
        r = subprocess.run([exe, "create", *KTX2[kind], "--encode", "uastc", "--uastc-quality", "2", "--zstd", "18", src, dst],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"ktx create ({kind}) failed: {r.stderr.strip()}")
        with open(dst, "rb") as fh:
            return fh.read()


def write(albedo, normal_depth, words, silhouette, *, grid, layout, radius, center,
          alpha_cutoff=0.5, image_format="png", name="impostor", max_page=MAX_PAGE):
    """albedo, normal_depth: uint8 (W, W, 4) atlases. words: (N*N, 2) uint32 [L, R]. Returns GLB bytes.
    KTX2 atlases are split into pages of at most max_page texels per side (spec §4.7)."""
    if image_format not in ("png", "webp", "ktx2"):
        raise ValueError(f"image_format must be 'png', 'webp' or 'ktx2', got {image_format!r}")
    cells = grid
    if image_format == "ktx2":  # v2: depth in its own atlas; block compression would mix its error with the normals'
        cells = -(-grid // -(-np.shape(albedo)[0] // max_page))  # fewest pages, split evenly
        depth = np.repeat(np.asarray(normal_depth)[..., 3:], 4, -1)
        jobs = [(page, kind) for atlas, kind in ((albedo, "albedo"), (normal_depth, "normal"), (depth, "depth"))
                for page in pages(np.asarray(atlas), grid, cells)]
        with ThreadPoolExecutor(os.cpu_count()) as ex:
            images = list(ex.map(lambda job: ktx2(*job), jobs))
    else:
        images = [(png if image_format == "png" else webp)(a) for a in (albedo, normal_depth)]
    mime = {"png": "image/png", "webp": "image/webp", "ktx2": "image/ktx2"}[image_format]
    pos, uv0, strip, idx, front = strip_card(radius, grid, layout, cells)
    blobs = [  # (bytes, bufferView target, accessor fields or None)
        (pos.tobytes(), 34962, dict(componentType=5126, type="VEC3", count=len(pos),
                                    min=pos.min(0).tolist(), max=pos.max(0).tolist())),
        (uv0.tobytes(), 34962, dict(componentType=5126, type="VEC2", count=len(uv0))),
        (strip.tobytes(), 34962, dict(componentType=5126, type="VEC2", count=len(strip))),
        (idx.tobytes(), 34963, dict(componentType=5123, type="SCALAR", count=len(idx))),
        # [L, R] uint32 little-endian == UNSIGNED_SHORT VEC4 (spec §5)
        (np.asarray(words, "<u4").tobytes(), None, dict(componentType=5123, type="VEC4", count=grid * grid)),
        (np.asarray(silhouette, "<f4").tobytes(), None, dict(componentType=5126, type="SCALAR", count=grid * grid)),
        *((img, None, None) for img in images),
    ]
    bin_, views, accessors = b"", [], []
    for data, target, acc in blobs:
        view = dict(buffer=0, byteOffset=len(bin_), byteLength=len(data))
        if target:
            view["target"] = target
        views.append(view)
        if acc:
            accessors.append(dict(bufferView=len(views) - 1, **acc))
        bin_ += data + b"\0" * (-len(data) % 4)  # keeps every bufferView 4-byte aligned (spec §5)
    ids = range(len(images))
    if image_format == "png":
        textures = [{"sampler": 0, "source": k} for k in ids]
        used, required = [EXT], []
    else:
        tex_ext = "EXT_texture_webp" if image_format == "webp" else "KHR_texture_basisu"
        textures = [{"sampler": 0, "extensions": {tex_ext: {"source": k}}} for k in ids]
        used, required = [EXT, tex_ext], [tex_ext]
    if image_format == "ktx2":  # v2: one textureInfo per page
        n = len(images) // 3
        maps = {k: [{"index": a * n + p} for p in range(n)] for a, k in enumerate(("albedo", "normalDepth", "depth"))}
        maps["pageCells"] = cells
    else:
        maps, front = {"albedo": {"index": 0}, "normalDepth": {"index": 1}}, 0
    gltf = {
        "asset": {"version": "2.0", "generator": "octim"},
        "extensionsUsed": used,
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0, "translation": [float(c) for c in center]}],
        "meshes": [{
            "name": name,
            "primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1, "_STRIP": 2}, "indices": 3, "material": 0}],
            "extensions": {EXT: {
                "version": 2 if "depth" in maps else 1, "layout": layout, "grid": grid, "radius": float(radius),
                "center": [float(c) for c in center], "alphaCutoff": alpha_cutoff,
                **maps, "strips": 4, "silhouette": 5,
            }},
        }],
        "materials": [{
            "name": f"{name}_fallback",
            "pbrMetallicRoughness": {"baseColorTexture": {"index": front}, "metallicFactor": 0.0, "roughnessFactor": 1.0},
            "alphaMode": "MASK", "alphaCutoff": alpha_cutoff, "doubleSided": True,
        }],
        # KTX2 ships one level (the shaders read level 0); a mipmap minFilter would make it incomplete in other loaders
        "samplers": [{"magFilter": 9729, "minFilter": 9729 if image_format == "ktx2" else 9987, "wrapS": 33071, "wrapT": 33071}],
        "textures": textures,
        "images": [{"bufferView": 6 + k, "mimeType": mime} for k in ids],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(bin_)}],
    }
    if required:
        gltf["extensionsRequired"] = required
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_))
            + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(bin_), 0x004E4942) + bin_)


def read(data):
    """Returns (gltf dict, BIN chunk bytes). Raises ValueError on a malformed GLB."""
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a GLB file")
    _, version, total = struct.unpack_from("<III", data)
    if version != 2 or total > len(data):
        raise ValueError(f"unsupported GLB (version {version}) or truncated file")
    jlen, jtype = struct.unpack_from("<II", data, 12)
    if jtype != 0x4E4F534A:
        raise ValueError("first GLB chunk is not JSON")
    gltf = json.loads(data[20:20 + jlen])
    bin_ = b""
    if 20 + jlen + 8 <= total:
        blen, _ = struct.unpack_from("<II", data, 20 + jlen)
        bin_ = data[28 + jlen:28 + jlen + blen]
    return gltf, bin_
