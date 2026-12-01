import json
import shutil
import struct
import zlib
from pathlib import Path

import numpy as np
import pytest

from octim import Baker, bounding_sphere, inspect
from octim.__main__ import main
from octim.glb import pages, png, read, strip_card
from octim.grid import cell_to_dir, dir_to_grid, frame_basis
from octim.pixels import decode_strips, half_res, nearest_fill, smooth_fill, strips_and_silhouette, unpremultiply

SPEC = Path(__file__).resolve().parents[2] / "spec"


# --- grid (spec §3) -------------------------------------------------------------------------------
def test_spec_test_vectors():
    for v in json.loads((SPEC / "samples" / "test_vectors.json").read_text()):
        d = cell_to_dir(*v["cell"], v["grid"], v["layout"])
        r, u = frame_basis(d)
        assert np.allclose(d, v["dir"]) and np.allclose(r, v["right"]) and np.allclose(u, v["up"])


@pytest.mark.parametrize("layout", ["hemi", "full"])
def test_direction_round_trip(layout):
    rng = np.random.default_rng(1)
    for _ in range(200):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        if layout == "hemi":
            d[1] = abs(d[1])
        g = dir_to_grid(d, 9, layout)
        assert 0 <= g[0] <= 8 and 0 <= g[1] <= 8
        assert np.allclose(cell_to_dir(*g, 9, layout), d)


def test_full_layout_anchors():
    # hand-derived: grid center looks down from +Y, bottom-middle from +Z, right-middle from +X
    assert np.allclose(cell_to_dir(4, 4, 9, "full"), [0, 1, 0])
    assert np.allclose(cell_to_dir(4, 0, 9, "full"), [0, 0, 1])
    assert np.allclose(cell_to_dir(8, 4, 9, "full"), [1, 0, 0])
    assert np.allclose(cell_to_dir(0, 0, 9, "full"), [0, -1, 0])


def test_hemi_horizon_and_basis():
    assert np.allclose(cell_to_dir(0, 7, 8, "hemi"), [0, 0, 1])  # fallback view looks from +Z
    r, u = frame_basis(np.array([0.0, 0.0, 1.0]))
    assert np.allclose(r, [1, 0, 0]) and np.allclose(u, [0, 1, 0])
    r, u = frame_basis(np.array([0.0, 1.0, 0.0]))  # degenerate top view
    assert np.allclose(r, [1, 0, 0])


def test_bounding_sphere():
    c, r = bounding_sphere([[0, 0, 0], [2, 0, 0], [0, 4, 0]])
    assert np.allclose(c, [1, 2, 0]) and r == pytest.approx(np.sqrt(5))


# --- pixels (spec §4.4, §5, §6) -------------------------------------------------------------------
def a8_with(rows_cols, s=64):
    a = np.zeros((s, s), np.uint8)
    for (y0, y1), (x0, x1) in rows_cols:
        a[y0:y1, x0:x1] = 255
    return a


def test_strips_empty_marker_and_outward_rounding():
    s = 64  # band = 8 px; image row 0 is the top, strip row 0 the bottom
    a = a8_with([((56, 64), (10, 40))], s)  # bottom band only
    left, right, _ = strips_and_silhouette(a)
    rows = decode_strips(left, right)
    assert rows[1:] == [None] * 7
    lo, hi = rows[0]
    assert lo <= 10 / s and hi >= 40 / s and lo == 5 / 32 and hi == 20 / 32


def test_strips_edge_cases():
    s = 64
    # a strip that would encode as the empty marker (15, 0) is written as (14, 0)
    left, right, _ = strips_and_silhouette(a8_with([((56, 64), (30, 34))], s))
    assert (left & 15, right & 15) == (14, 0)
    # coverage at or below 0.3 does not count
    a = np.zeros((s, s), np.uint8)
    a[56:, 10:20] = 76  # 76/255 < 0.3
    left, right, sil = strips_and_silhouette(a)
    assert decode_strips(left, right) == [None] * 8 and sil == 0.0
    # a row entirely on one side is clamped past the middle, never cut
    lo, hi = decode_strips(*strips_and_silhouette(a8_with([((56, 64), (2, 8))], s))[:2])[0]
    assert lo <= 2 / s and hi == 17 / 32


def test_silhouette_contains_coverage():
    a = a8_with([((0, 4), (0, 4)), ((30, 34), (30, 34))])
    _, _, sil = strips_and_silhouette(a)
    assert np.hypot(0.5 / 64 - 0.5, 0.5 / 64 - 0.5) <= sil


def test_smooth_fill():
    img = np.full((2, 24, 24, 1), 9.0)  # 24: not a power of two; cell 1 has no known texel
    known = np.zeros((2, 24, 24), bool)
    img[0, 0, 0], known[0, 0, 0] = 1.0, True
    img[0, 23, 23], known[0, 23, 23] = 2.0, True
    out = smooth_fill(img, known)[..., 0]
    assert out[0, 0, 0] == 1.0 and out[0, 23, 23] == 2.0  # known texels kept
    assert out[0, 0, 1] == 1.0 and out[0, 23, 22] == 2.0  # neighbours take the near seed
    assert ((out[0] >= 1.0) & (out[0] <= 2.0)).all()  # holes are blends of the seeds
    assert (out[1] == 9.0).all()  # empty cell unchanged


def test_nearest_fill():
    img = np.full((2, 24, 24, 1), 9.0)
    known = np.zeros((2, 24, 24), bool)
    img[0, 2, 2], known[0, 2, 2] = 1.0, True
    img[0, 20, 18], known[0, 20, 18] = 2.0, True
    out = nearest_fill(img, known)[..., 0]
    yy, xx = np.mgrid[0:24, 0:24]
    expect = np.where((yy - 2) ** 2 + (xx - 2) ** 2 <= (yy - 20) ** 2 + (xx - 18) ** 2, 1.0, 2.0)
    tie = (yy - 2) ** 2 + (xx - 2) ** 2 == (yy - 20) ** 2 + (xx - 18) ** 2
    assert (out[0][~tie] == expect[~tie]).all()  # every texel copies its nearest seed
    assert (out[1] == 9.0).all()  # empty cell unchanged


def test_unpremultiply():
    out = unpremultiply(np.array([[[0.25, 0.5, 0.0]]]), np.array([[0.5]]))
    assert np.allclose(out, [0.5, 1.0, 0.0])


def test_png_decodes():
    rgba = np.random.default_rng(0).integers(0, 256, (5, 7, 4), dtype=np.uint8)
    data = png(rgba)
    w, h = struct.unpack(">II", data[16:24])
    length = struct.unpack(">I", data[33:37])[0]  # IDAT follows the 8-byte signature and 25-byte IHDR
    raw = np.frombuffer(zlib.decompress(data[41:41 + length]), np.uint8).reshape(h, 1 + w * 4)
    assert (w, h) == (7, 5) and (raw[:, 0] == 1).all()
    rows = raw[:, 1:].copy()
    for x in range(4, w * 4):
        rows[:, x] += rows[:, x - 4]  # undo Sub filter
    assert (rows.reshape(h, w, 4) == rgba).all()


# --- baker + GLB + inspect ------------------------------------------------------------------------
def small_baker(grid=2, cell=8):
    b = Baker(radius=1.0, center=[0, 1, 0], grid=grid, cell=cell)
    for v in b.views():
        alpha = np.zeros((cell, cell))
        alpha[2:6, 3:5] = 1.0
        b.add_view(v["i"], v["j"], np.full((cell, cell, 3), 0.5), alpha,
                   np.tile(v["direction"], (cell, cell, 1)), np.full((cell, cell), 1.5))
    return b


def test_glb_round_trip_and_determinism():
    data = small_baker().glb()
    assert data == small_baker().glb()
    report = inspect(data)
    assert report["ok"], report
    gltf, _ = read(data)
    ext = gltf["meshes"][0]["extensions"]["OCTIM_octahedral_impostor"]
    assert ext["grid"] == 2 and gltf["nodes"][0]["translation"] == [0.0, 1.0, 0.0]


@pytest.mark.skipif(not shutil.which("ktx"), reason="needs the ktx tool (KTX-Software)")
def test_ktx2_writes_v2_with_depth_atlas():
    data = small_baker().glb("ktx2")
    report = inspect(data)
    assert report["ok"], report
    gltf, _ = read(data)
    ext = gltf["meshes"][0]["extensions"]["OCTIM_octahedral_impostor"]
    assert ext["version"] == 2 and ext["depth"] == [{"index": 2}] and ext["pageCells"] == 2
    assert gltf["extensionsRequired"] == ["KHR_texture_basisu"]
    assert {i["mimeType"] for i in gltf["images"]} == {"image/ktx2"}
    assert all(tuple(v["size"]) == (16, 16) for v in report["images"].values())


@pytest.mark.skipif(not shutil.which("ktx"), reason="needs the ktx tool (KTX-Software)")
def test_ktx2_pages():
    data = small_baker(grid=3).glb("ktx2", max_page=16)  # 24 texels -> 2x2 pages of 2x2 views, one row/column padded
    report = inspect(data)
    assert report["ok"], report
    gltf, _ = read(data)
    ext = gltf["meshes"][0]["extensions"]["OCTIM_octahedral_impostor"]
    assert ext["pageCells"] == 2 and [len(ext[k]) for k in ("albedo", "normalDepth", "depth")] == [4, 4, 4]
    assert all(tuple(v["size"]) == (16, 16) for v in report["images"].values())


def test_pages_layout_and_fallback_uv():
    grid, s, cells = 3, 8, 2
    atlas = np.zeros((grid * s, grid * s, 1), np.uint8)
    for j in range(grid):
        for i in range(grid):
            atlas[(grid - 1 - j) * s:(grid - j) * s, i * s:(i + 1) * s] = 1 + j * grid + i
    out = pages(atlas, grid, cells)
    assert out.shape == (4, cells * s, cells * s, 1)
    for j in range(grid):
        for i in range(grid):
            lj, li = j % cells, i % cells
            assert (out[(j // cells) * 2 + i // cells, (cells - 1 - lj) * s, li * s] == 1 + j * grid + i).all()
    assert out[1, :s, s:].max() == 0  # padded view (i = 3) stays empty
    _, uv_full, _, _, p0 = strip_card(1.0, grid, "hemi")
    _, uv_page, _, _, page = strip_card(1.0, grid, "hemi", cells)
    fi, fj = np.floor(uv_full[0, 0] * grid + 1e-6), np.floor((1 - uv_full[0, 1]) * grid + 1e-6)
    assert p0 == 0 and page == (fj // cells) * 2 + fi // cells
    assert np.allclose(uv_page[:, 0] * cells + (fi // cells) * cells, uv_full[:, 0] * grid)


def test_v1_rejects_depth_atlas():
    gltf, bin_ = read(small_baker().glb())
    gltf["meshes"][0]["extensions"]["OCTIM_octahedral_impostor"]["depth"] = {"index": 1}
    js = json.dumps(gltf).encode() + b" " * (-len(json.dumps(gltf)) % 4)
    data = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js \
        + struct.pack("<II", len(bin_), 0x004E4942) + bin_
    assert not inspect(data)["ok"]


def test_depth_and_fill_values():
    b = small_baker()
    # distance 1.5 with R = 1 -> depth (1.5 - 1) / 2 = 0.25; empty texels are filled from it
    assert (b.normal_depth[..., 3] == round(0.25 * 255)).all()
    assert (b.albedo[..., 3] > 0).sum() == 4 * 8  # 4 views x 8 covered texels


def test_background_depth_on_edges_is_filled():
    b = Baker(radius=1.0, center=[0, 0, 0], grid=2, cell=8)
    alpha = np.zeros((8, 8))
    alpha[2:6, 2:6] = 1.0
    alpha[2, 2] = 0.25
    dist = np.full((8, 8), 1.5)
    dist[2, 2] = 1e10  # Cycles reports background depth on some partial texels
    for v in b.views():
        b.add_view(v["i"], v["j"], np.full((8, 8, 3), 0.5), alpha, np.tile(v["direction"], (8, 8, 1)), dist)
    assert (b.normal_depth[..., 3] == round(0.25 * 255)).all()
    assert inspect(b.glb())["ok"]


def test_half_resolution_file():
    b = small_baker(cell=16)
    files = b.glbs(half=True)
    assert set(files) == {"", "_half"} and b.glbs().keys() == {""}
    full, half = inspect(files[""]), inspect(files["_half"])
    assert full["ok"] and half["ok"], half
    assert tuple(full["images"]["albedo"]["size"]) == (32, 32) and tuple(half["images"]["albedo"]["size"]) == (16, 16)
    assert half["strip_area"] == full["strip_area"]  # strips and silhouette are per view, in cell units
    with pytest.raises(ValueError):
        small_baker(cell=8).glb(half=True)  # 4 px views would break the multiple-of-8 rule


def test_half_res_renormalizes_normals():
    nd = np.zeros((2, 2, 4), np.uint8)
    nd[0, 0, :3], nd[1, 1, :3] = (255, 128, 128), (128, 255, 128)  # +X and +Y average to a short vector
    nd[..., 3] = [[10, 20], [30, 40]]
    alb, out = half_res(np.full((2, 2, 4), 100, np.uint8), nd)
    n = out[0, 0, :3] / 127.5 - 1
    assert alb.shape == (1, 1, 4) and abs(np.linalg.norm(n) - 1) < 0.02 and out[0, 0, 3] == 25


def test_baker_rejects_bad_input():
    with pytest.raises(ValueError):
        Baker(radius=1, center=[0, 0, 0], cell=12)
    with pytest.raises(ValueError):
        Baker(radius=1, center=[0, 0, 0], alpha_cutoff=0.2)
    b = Baker(radius=1, center=[0, 0, 0], grid=2, cell=8)
    with pytest.raises(ValueError):
        b.add_view(0, 0, np.zeros((8, 8, 3)), np.zeros((4, 4)), np.zeros((8, 8, 3)), np.zeros((8, 8)))
    with pytest.raises(RuntimeError):
        b.glb()


def test_inspect_spec_sample():
    report = inspect((SPEC / "samples" / "octim_gnome.glb").read_bytes())
    assert report["ok"], report
    assert 0 < report["strip_area"]["mean"] < 1


def test_inspect_rejects_newer_version():
    data = small_baker().glb()
    patched = data.replace(b'"version":1', b'"version":9', 1)
    assert not inspect(patched)["ok"]


# --- CLI ------------------------------------------------------------------------------------------
def test_cli_views_encode_inspect(tmp_path, capsys):
    assert main(["views", "--radius", "1", "--center", "0", "1", "0", "--grid", "2"]) == 0
    assert len(json.loads(capsys.readouterr().out)["views"]) == 4
    n, s = 2, 16
    alpha = np.zeros((n, n, s, s))
    alpha[..., 2:6, 2:6] = 1
    np.savez(tmp_path / "p.npz", color=np.full((n, n, s, s, 3), 0.5), alpha=alpha,
             normal=np.tile([0, 0, 1.0], (n, n, s, s, 1)), distance=np.full((n, n, s, s), 1.0))
    (tmp_path / "c.json").write_text(json.dumps({"radius": 1, "center": [0, 1, 0]}))
    out = tmp_path / "o.glb"
    assert main(["encode", str(tmp_path / "p.npz"), "--config", str(tmp_path / "c.json"), "-o", str(out), "--half"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    assert inspect((tmp_path / "o_half.glb").read_bytes())["ok"]
    assert main(["inspect", str(out)]) == 0
    capsys.readouterr()
    (tmp_path / "bad.glb").write_bytes(b"nope")
    assert main(["inspect", str(tmp_path / "bad.glb")]) == 1


def test_spec_sample_self_checks(tmp_path):
    """Regenerates the analytic sample: its self-checks pin atlas placement, j-flip and depth sign."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_sample", SPEC / "tools" / "make_sample.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    import sys
    argv, sys.argv = sys.argv, ["make_sample", str(tmp_path)]
    try:
        mod.main()
    finally:
        sys.argv = argv
    assert inspect((tmp_path / "tree.glb").read_bytes())["ok"]
