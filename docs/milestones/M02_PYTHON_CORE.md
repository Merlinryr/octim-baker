# M02: Python core and CLI

**State:** Planned
**Goal:** One pure Python package turns raw rendered passes into a spec-compliant `.glb`, shared by both addons and a CLI.

## Relations
- Depends on: [M01](M01_FORMAT_SPEC.md)
- Enables: [M03](M03_BLENDER_ADDON.md), [M06](M06_C4D_PLUGIN.md)

## Requirements
- [ ] R1: Input: per-view passes (color, alpha, normal, depth) plus bake params. Output: one `.glb` per M01.
- [ ] R2: Post-process: un-premultiply, color dilation, depth fill, normal axis conversion, atlas assembly.
- [ ] R3: Strip table and silhouette radii computed from alpha.
- [ ] R4: No DCC imports (`bpy`, `c4d`) in the core; addons vendor the same package.
- [ ] R5: Uses numpy when present (bundled in Blender); C4D path decided here: install numpy via `c4dpy -m pip`, or a pure-Python fallback.
- [ ] R6: CLI (`python -m <package>`) with JSON config in and JSON report out (agent friendly); non-zero exit on error.
- [ ] R7: Deterministic output: same input gives byte-identical `.glb`.

## Verification (built right)
- [ ] V1: `pytest` covers strip packing, empty-row marker, dilation, hemi-oct mapping round trip.
- [ ] V2: Kvyverse sample passes give a strip table equal to its published `impostor_data.json`.
- [ ] V3: Post-process of a 2048² atlas finishes in < 10 s in Blender's Python.

## Validation (built the right thing)
- [ ] VA1: An agent bakes from the CLI with only `--help` as guidance; signal: valid `.glb` on first try.

## Log
- 2026-11-30: Created as a Rust core.
- 2026-11-30: Rust dropped; pure Python core. Open risk: numpy in C4D.
