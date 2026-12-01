# M02: Python core and CLI

**State:** In progress
**Goal:** One pure Python package turns raw rendered passes into a spec-compliant `.glb`, shared by both addons and a CLI.

## Relations
- Depends on: [M01](M01_FORMAT_SPEC.md)
- Enables: [M03](M03_BLENDER_ADDON.md), [M06](M06_C4D_PLUGIN.md)

## Requirements
- [x] R1: Input: per-view passes (color, alpha, normal, depth) plus bake params. Output: one `.glb` per M01.
- [x] R2: Post-process: un-premultiply, color dilation, depth fill, normal axis conversion, atlas assembly.
- [x] R3: Strip table and silhouette radii computed from alpha.
- [x] R4: No DCC imports (`bpy`, `c4d`) in the core; addons vendor the same package.
- [x] R5: Requires numpy (bundled in Blender). C4D: install once with `c4dpy -m ensurepip` then `c4dpy -m pip install numpy` ([Maxon forum](https://developers.maxon.net/forum/post/72922)); no pure-Python fallback. Unverified on a real C4D (forum search only); checked in M06.
- [x] R6: CLI (`python -m <package>`) with JSON config in and JSON report out (agent friendly); non-zero exit on error.
- [x] R7: Deterministic output: same input gives byte-identical `.glb` (checked in one environment; PNG bytes depend on the zlib build).

## Verification (built right)
- [x] V1: `pytest` (27 tests) covers strip packing, empty-row marker, dilation, hemi-oct mapping round trip.
- [ ] V2: Moved to M03 V3, pending your confirmation: kvyverse's tree baked through M03 gives a strip table equal to its published `impostor_data.json` (needs Blender passes; moved to M03). Meanwhile the spec sample is encoded by the core and passes its self-checks.
- [x] V3: Post-process of a 2048² atlas finishes in < 10 s (4.8 s measured in CPython 3.13; recheck in Blender's Python in M03).

## Validation (built the right thing)
- [ ] VA1: An agent bakes from the CLI with only `--help` as guidance; signal: valid `.glb` on first try.

## Log
- 2026-11-30: Created as a Rust core.
- 2026-11-30: Rust dropped; pure Python core. Open risk: numpy in C4D.
- 2026-11-30: Core in `python/octim` (grid, pixels, glb, baker, check, CLI `views`/`encode`/`inspect`), 17 pytest tests, PNG encoder without Pillow, optional WebP. Fill uses nearest texel (jump flooding). `spec/tools/make_sample.py` now encodes through the core. VA1 open. Usage in `python/README.md`.
- 2026-11-30: Fill is now push-pull (`smooth_fill`) instead of nearest texel; spec §4.4 allows any same-cell fill and recommends a smooth one. Atlas size: analytic tree PNG -19%, gnome WebP -14% / PNG -9%. First step of the KTX2 plan (smaller files, less GPU memory).
- 2026-11-30: KTX2 output (spec v2, separate depth atlas, pages ≤ 2048²) and opt-in half-res file (`glb(half=True)`, CLI `encode --half`); details in M07.
- 2026-11-30: Depth uses `nearest_fill` again (colour and normals keep `smooth_fill`); see M07 log.
