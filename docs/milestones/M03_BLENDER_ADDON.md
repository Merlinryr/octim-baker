# M03: Blender addon

**State:** In progress
**Goal:** A Blender extension bakes a selected object to an impostor `.glb` in one click or one headless command.

## Relations
- Depends on: [M02](M02_PYTHON_CORE.md)
- Enables: [M05](M05_ENGINE_ADAPTERS.md) (real test assets)

## Requirements
- [x] R1: Blender 4.2+ extension that vendors the M02 package (manifest min 4.2; only 5.2 tested).
- [x] R2: Panel exposes grid size, cell size, layout, texture format, output path; sensible defaults.
- [x] R3: Renders unlit albedo, normal, depth, alpha per view (orthographic, `ortho_scale = 2R`); restores scene state after.
- [x] R4: Handles metallic materials (dielectric swap during bake, restored after).
- [x] R5: Headless: `blender -b file.blend --python-expr`/CLI entry with a JSON config.
- [x] R6: Progress and cancel in the UI; clear error on non-mesh or empty selection (errors tested headless; progress bar and Esc need a window, so not automated).

## Verification (built right)
- [x] V1: Headless bake of a test tree yields a `.glb` that passes the M01 checks.
- [x] V2: Scene is unchanged after bake (materials, camera, render settings).
- [ ] V3: Kvyverse's tree (Quaternius CC0) baked with its settings gives a strip table equal to its published `impostor_data.json` (moved from M02 V2). Needs the full kvyverse `impostor_data.json`; the repo only has a shortened excerpt.

## Validation (built the right thing)
- [ ] VA1: User bakes 3 different assets (tree, rock, hard-surface) without docs; signal: usable results, no manual fixes.

## Log
- 2026-11-30: Created. Blender first.
- 2026-11-30: Rust dropped; vendors the Python core.
- 2026-11-30: Extension in `blender/octim_blender` (bake generator, panel, modal operator, headless `cli.py`), `blender/build.py` vendors the core and builds the zip. Renders a multilayer EXR per view with Cycles in a temporary scene, read with the bundled OpenImageIO (Blender 5 writes one part per pass). Core now fills background depth on edge texels. Headless test passes in Blender 5.2; 8x8 x 256 px bake in ~19 s. R6 (progress/cancel UI) not tested interactively. V3 blocked (needs full kvyverse data).
- 2026-11-30: R6 ticked. Headless test now checks the non-mesh error and the disabled button on empty selection.
- 2026-11-30: Panel gains the `KTX2` image option and "Half-res file for phones" (M07).
