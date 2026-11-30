# M03: Blender addon

**State:** Planned
**Goal:** A Blender extension bakes a selected object to an impostor `.glb` in one click or one headless command.

## Relations
- Depends on: [M02](M02_PYTHON_CORE.md)
- Enables: [M05](M05_ENGINE_ADAPTERS.md) (real test assets)

## Requirements
- [ ] R1: Blender 4.2+ extension that vendors the M02 package.
- [ ] R2: Panel exposes grid size, cell size, layout, texture format, output path; sensible defaults.
- [ ] R3: Renders unlit albedo, normal, depth, alpha per view (orthographic, `ortho_scale = 2R`); restores scene state after.
- [ ] R4: Handles metallic materials (dielectric swap during bake, restored after).
- [ ] R5: Headless: `blender -b file.blend --python-expr`/CLI entry with a JSON config.
- [ ] R6: Progress and cancel in the UI; clear error on non-mesh or empty selection.

## Verification (built right)
- [ ] V1: Headless bake of a test tree yields a `.glb` that passes the M01 checks.
- [ ] V2: Scene is unchanged after bake (materials, camera, render settings).
- [ ] V3: Kvyverse's tree (Quaternius CC0) baked with its settings gives a strip table equal to its published `impostor_data.json` (moved from M02 V2). Needs the full kvyverse `impostor_data.json`; the repo only has a shortened excerpt.

## Validation (built the right thing)
- [ ] VA1: User bakes 3 different assets (tree, rock, hard-surface) without docs; signal: usable results, no manual fixes.

## Log
- 2026-11-30: Created. Blender first.
- 2026-11-30: Rust dropped; vendors the Python core.
