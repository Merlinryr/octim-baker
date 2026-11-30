# M05: three.js and Babylon adapters

**State:** Planned
**Goal:** Thin adapters load the impostor `.glb` through each engine's glTF loader.

## Relations
- Depends on: [M04](M04_WEB_RUNTIME.md)
- Enables: none

## Requirements
- [ ] R1: three.js: `GLTFLoader.register` plugin producing a TSL node material (WebGPURenderer, WebGL2 fallback).
- [ ] R2: Babylon: glTF loader extension producing an impostor material.
- [ ] R3: Adapters reuse the M04 decoder and shader math; no duplicated logic.
- [ ] R4: Instancing supported in each engine.

## Verification (built right)
- [ ] V1: Same sample renders matching screenshots in three.js and Babylon (< 1 % pixel diff vs M04).

## Validation (built the right thing)
- [ ] VA1: User adds a forest of impostors to an existing three.js scene in under 10 lines; signal: works first try.

## Log
- 2026-11-30: Created.
