# M04: Web decoder and reference renderer

**State:** In progress
**Goal:** A zero-dependency TypeScript package that decodes the `.glb` and draws it in vanilla WebGPU with a WebGL2 fallback.

## Relations
- Depends on: [M01](M01_FORMAT_SPEC.md)
- Enables: [M05](M05_ENGINE_ADAPTERS.md)

## Requirements
- [x] R1: `decode(ArrayBuffer)` returns params, strip table, silhouettes and image blobs; API-agnostic, no deps.
- [x] R2: Images decoded with `createImageBitmap` (`premultiplyAlpha: 'none'`, `colorSpaceConversion: 'none'`) for WebP/PNG; KTX2 path optional and lazy-loaded (KTX2 is decoded to a Blob; the M04 renderers reject KTX2/v2 with a clear error, the three.js adapter transcodes it, see M07 R4).
- [x] R3: WGSL renderer: 3-frame blend, depth parallax, silhouette strips, roll fix.
- [x] R4: GLSL ES 3.0 renderer with the same output for WebGL2.
- [x] R5: Instanced drawing of many impostors (per-instance transform).
- [x] R6: Rejects unknown major versions with a clear error.

## Verification (built right)
- [x] V1: Unit tests decode the M01 reference sample and match its params.
- [x] V2: WebGPU and WebGL2 screenshots of the sample differ by < 1 % pixels (0-2 pixels of ~125k covered, 5 camera angles incl. top, horizon, below horizon).
- [x] V3: Strip shaded area within the kvyverse range (about 42–72 % of the full card): 50 % (spec sample), 69 % (Blender tree), one angle each.

## Validation (built the right thing)
- [ ] VA1: User drops a baked `.glb` into a demo page; signal: correct look from all angles, no popping.

## Log
- 2026-11-30: Created.
- 2026-11-30: `web/` package: zero-dep decoder, WGSL + GLSL ES 3.00 shaders (3-view blend, strips with roll fix and silhouette circle, one-step depth parallax), WebGPU and WebGL2 renderers with instancing, Vite demo (`?compare`, `?src`, debug card). 4 vitest tests (now 6). Mip 0 only; fps not measured (hidden browser pane throttles).
- 2026-11-30: VA1 first try (gnome, 8×8 full, 256 px, 16 samples, cutoff 0.5, PNG; 2048² atlas, R 0.99, ~240 fps WebGPU, strips 27–32 % of card). Close-up shows ghosting (hat band, hand over legs, doubled belt), ragged outline and blur: views ~25–30° apart, and each 256 px view fills ~1300 px on screen. The bake itself is valid. Next try: hemi layout if the camera never goes below, 16 views/side (or 12), 512 px for close-ups; 16 × 256 is 4096², 12 × 512 is 6144² (9 KTX2 pages of 2048², spec §4.7), 16 × 512 is 8192². Not re-baked yet.
