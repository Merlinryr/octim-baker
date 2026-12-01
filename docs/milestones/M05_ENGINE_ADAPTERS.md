# M05: three.js and Babylon adapters

**State:** In progress
**Goal:** Thin adapters load the impostor `.glb` through each engine's glTF loader.

## Relations
- Depends on: [M04](M04_WEB_RUNTIME.md)
- Enables: none

## Requirements
- [x] R1: three.js: `GLTFLoader.register` plugin producing a TSL node material (WebGPURenderer, WebGL2 fallback).
- [ ] R2: Babylon: glTF loader extension producing an impostor material.
- [ ] R3: Adapters reuse the M04 decoder and constants. Shader math may be ported to the engine's language (relaxed 2026-11-30: three.js cannot run the M04 WGSL/GLSL on both backends); V1 keeps the ports in sync. three.js: done.
- [ ] R4: Instancing supported in each engine. three.js: done (position + uniform scale, like M04).

## Verification (built right)
- [ ] V1: Same sample renders matching screenshots in three.js and Babylon (< 1 % pixel diff vs M04). three.js on WebGPU and WebGL2: gnome (hemi 16×16) 0.11–0.83 % over 5 angles; full-layout 8×8 tree (spec sample tool, layout patched) 0.000 % over 5 angles incl. 2 below the horizon; blend, strips or parallax off 0.65–0.75 %; instance scale 2 0.195 %. The outlines match; the gnome's difference is the output curve (M04 `pow(1/2.2)` vs three sRGB, 9–11/255).

## Validation (built the right thing)
- [ ] VA1: User adds a forest of impostors to an existing three.js scene in under 10 lines; signal: works first try.

## Log
- 2026-11-30: Created.
- 2026-11-30: three.js r187 spike (`web/demo/local/spike.html`, not committed). Native-code nodes: WebGPU `wgslFn` with a `texture_2d<u32>` param read in the vertex stage works. WebGL fallback: `glslFn` cannot take a sampler param (three emits `<name>_sampler`, which GLSL does not declare); fetching the texel in TSL and passing the value works on WebGL but drew nothing on WebGPU (no error). So keeping one copy of the math (R3) needs different glue per backend. Approach pending user decision.
- 2026-11-30: Decision: TSL port, R3 relaxed. `web/src/three.ts` (entry `octim-web/three`): `OctimLoaderPlugin` (`loadMesh` hook, `decodeGltf` on buffer 0, atlases through `decodeImages`), TSL material, `setInstances`. Strip table as an RGBA32F texture (a TSL `textureLoad` of an integer texture drew nothing on WebGPU in the spike). Demo: `?api=three|three-webgl`, `?compare=webgpu,three`. 10k instances render; fps not comparable in the browser pane (M04 alone varied 31–120 fps between runs).
- 2026-12-01: three.js material lit by the scene (gap vs the kvyverse shader, which uses `MeshStandardNodeMaterial` + `normalNode`). `MeshStandardNodeMaterial` (roughness 1, metalness 0): `positionNode` = local card position (lights, fog and shadows see the card), `colorNode` = blended albedo, `normalNode` = blended baked normal to view space through a `property` the colour pass fills (colour is built before normal in `NodeMaterial.setup`). Own light uniforms removed; the demo drives a `PointLight` on the bulb + 0.35 ambient (π factors match the old look). Debug card stays unlit (`MeshBasicNodeMaterial`). V1 now compares different lighting: the three.js path no longer matches the M04 single-light shading pixel for pixel; not re-measured.
