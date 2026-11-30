# M06: Cinema 4D plugin

**State:** Planned
**Goal:** A C4D Python plugin bakes the same `.glb` as the Blender addon.

## Relations
- Depends on: [M02](M02_PYTHON_CORE.md), [M03](M03_BLENDER_ADDON.md) (feature parity reference)
- Enables: none

## Requirements
- [ ] R1: Python plugin vendors the M02 package; detects missing numpy and shows the `c4dpy -m pip install numpy` steps.
- [ ] R2: Same options and defaults as M03.
- [ ] R3: Renders the four passes per view via multi-pass; restores the document after.
- [ ] R4: Headless bake via `c4dpy` with a JSON config.

## Verification (built right)
- [ ] V1: Same asset baked in Blender and C4D gives matching params and strip tables.
- [ ] V2: Bake runs on Windows and macOS with the numpy choice made in M02.

## Validation (built the right thing)
- [ ] VA1: A C4D user bakes an asset without docs; signal: usable `.glb`, no manual fixes.

## Log
- 2026-11-30: Created. Risk: numpy availability in C4D.
- 2026-11-30: Rust dropped; vendors the Python core.
