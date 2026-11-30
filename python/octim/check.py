"""Check a GLB against OCTIM_octahedral_impostor v1/v2 and report its contents (reference decoder)."""
import struct

import numpy as np

from .glb import EXT, VERSION, read
from .pixels import EDGE_ALPHA, decode_strips


def image_size(blob, mime):
    if mime == "image/png" and blob[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", blob[16:24])
    if mime == "image/webp" and blob[:4] == b"RIFF" and blob[8:12] == b"WEBP" and len(blob) >= 30:
        kind = blob[12:16]
        if kind == b"VP8L":
            bits = int.from_bytes(blob[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if kind == b"VP8X":
            return int.from_bytes(blob[24:27], "little") + 1, int.from_bytes(blob[27:30], "little") + 1
        if kind == b"VP8 ":
            return (int.from_bytes(blob[26:28], "little") & 0x3FFF, int.from_bytes(blob[28:30], "little") & 0x3FFF)
    if mime == "image/ktx2" and blob[:12] == b"\xabKTX 20\xbb\r\n\x1a\n" and len(blob) >= 28:
        return struct.unpack_from("<II", blob, 20)
    return None


def inspect(data):
    """Returns a JSON-friendly report: {"ok", "errors", "params", "images", "strip_area"}."""
    errors = []
    try:
        gltf, bin_ = read(data)
    except ValueError as e:
        return {"ok": False, "errors": [str(e)]}
    meshes = [m for m in gltf.get("meshes", []) if EXT in m.get("extensions", {})]
    if len(meshes) != 1:
        return {"ok": False, "errors": [f"expected 1 mesh with {EXT}, found {len(meshes)}"]}
    mesh, ext = meshes[0], meshes[0]["extensions"][EXT]
    missing = [k for k in ("version", "layout", "grid", "radius", "center", "albedo", "normalDepth",
                           "strips", "silhouette") if k not in ext]
    if missing:
        return {"ok": False, "errors": [f"extension misses {missing}"]}
    if ext["version"] > VERSION:
        return {"ok": False, "errors": [f"version {ext['version']} is newer than {VERSION}"]}
    if (ext["version"] >= 2) != ("depth" in ext):
        errors.append(f"version {ext['version']} {'needs' if ext['version'] >= 2 else 'cannot have'} a depth atlas")
    n, cutoff = ext["grid"], ext.get("alphaCutoff", 0.5)
    if ext["layout"] not in ("hemi", "full"):
        errors.append(f"layout {ext['layout']!r} is not 'hemi' or 'full'")
    if not (isinstance(n, int) and n >= 2):
        errors.append(f"grid {n!r} is not an integer >= 2")
        n = 2
    if not ext["radius"] > 0:
        errors.append("radius must be > 0")
    if not EDGE_ALPHA < cutoff <= 1:
        errors.append(f"alphaCutoff {cutoff} must be above {EDGE_ALPHA}")
    if len(mesh.get("primitives", [])) != 1:
        errors.append("the extension mesh must have exactly 1 primitive")
    elif "_STRIP" not in mesh["primitives"][0].get("attributes", {}):
        errors.append("primitive has no _STRIP attribute")

    def accessor(idx, ctype, atype, offset_align):
        acc = gltf["accessors"][idx]
        if (acc["componentType"], acc["type"], acc["count"]) != (ctype, atype, n * n):
            errors.append(f"accessor {idx}: expected {ctype} {atype} x{n * n}")
            return None
        view = gltf["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        if start % offset_align:
            errors.append(f"accessor {idx}: data must start at a multiple of {offset_align} bytes")
            return None
        return start

    strips_at = accessor(ext["strips"], 5123, "VEC4", 4)
    sil_at = accessor(ext["silhouette"], 5126, "SCALAR", 4)
    v2 = ext["version"] >= 2  # v2: one textureInfo per page, pageCells views per page side (spec §4.7)
    cells = ext.get("pageCells") if v2 else n
    if "pageCells" in ext and not v2:
        errors.append("pageCells needs version 2")
    if v2 and not (isinstance(cells, int) and 1 <= cells <= n):
        errors.append(f"pageCells {cells!r} must be an integer in [1, grid]")
        cells = n
    count = (-(-n // cells)) ** 2
    images, sizes = {}, set()
    for key in [k for k in ("albedo", "normalDepth", "depth") if k in ext]:
        infos = ext[key] if v2 else [ext[key]]
        if not isinstance(infos, list) or len(infos) != count:
            errors.append(f"{key}: expected {'a list of ' if v2 else ''}{count} page(s)")
            continue
        for info in infos:
            tex = gltf["textures"][info["index"]]
            src = tex.get("source", next((e["source"] for e in tex.get("extensions", {}).values() if "source" in e), None))
            img = gltf["images"][src]
            view = gltf["bufferViews"][img["bufferView"]]
            blob = bin_[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
            size = image_size(blob, img.get("mimeType"))
            sizes.add(None if size is None else tuple(size))
            if img.get("mimeType") == "image/ktx2" and not v2:
                errors.append(f"{key}: KTX2 atlases need version 2 (separate depth atlas)")
        images[key] = {"mimeType": img.get("mimeType"), "size": size, "pages": len(infos)}
    if None in sizes:
        errors.append("image size unreadable")
    elif len(sizes) > 1:
        errors.append(f"all atlas pages must have one size, got {sorted(sizes)}")
    elif sizes and ((s := sizes.pop())[0] != s[1] or s[0] % cells or (s[0] // cells) % 8):
        errors.append(f"pages of {s} are not square with a cell size that is a multiple of 8")
    report = {"ok": False, "errors": errors, "params": {k: ext[k] for k in ("version", "layout", "grid", "radius", "center")}
              | {"alphaCutoff": cutoff}, "images": images}
    if strips_at is not None:
        words = np.frombuffer(bin_, "<u4", n * n * 2, strips_at).reshape(-1, 2)
        area = [sum(r[1] - r[0] for r in decode_strips(int(L), int(R)) if r) / 8 for L, R in words]
        report["strip_area"] = {"mean": round(float(np.mean(area)), 4), "min": round(float(np.min(area)), 4),
                                "max": round(float(np.max(area)), 4)}
    if sil_at is not None:
        sil = np.frombuffer(bin_, "<f4", n * n, sil_at)
        report["silhouette"] = {"min": round(float(sil.min()), 4), "max": round(float(sil.max()), 4)}
    report["ok"] = not errors
    return report
