# M04: Web decoder and reference renderer

**State:** Planned
**Goal:** A zero-dependency TypeScript package that decodes the `.glb` and draws it in vanilla WebGPU with a WebGL2 fallback.

## Relations
- Depends on: [M01](M01_FORMAT_SPEC.md)
- Enables: [M05](M05_ENGINE_ADAPTERS.md)

## Requirements
- [ ] R1: `decode(ArrayBuffer)` returns params, strip table, silhouettes and image blobs; API-agnostic, no deps.
- [ ] R2: Images decoded with `createImageBitmap` (`premultiplyAlpha: 'none'`, `colorSpaceConversion: 'none'`) for WebP/PNG; KTX2 path optional and lazy-loaded.
- [ ] R3: WGSL renderer: 3-frame blend, depth parallax, silhouette strips, roll fix.
- [ ] R4: GLSL ES 3.0 renderer with the same output for WebGL2.
- [ ] R5: Instanced drawing of many impostors (per-instance transform).
- [ ] R6: Rejects unknown major versions with a clear error.

## Verification (built right)
- [ ] V1: Unit tests decode the M01 reference sample and match its params.
- [ ] V2: WebGPU and WebGL2 screenshots of the sample differ by < 1 % pixels.
- [ ] V3: Strip shaded area within the kvyverse range (about 42–72 % of the full card).

## Validation (built the right thing)
- [ ] VA1: User drops a baked `.glb` into a demo page; signal: correct look from all angles, no popping.

## Log
- 2026-11-30: Created.
