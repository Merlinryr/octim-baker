# M07: Texture compression

**State:** In progress
**Goal:** Smaller impostor files and GPU-compressed atlases that load on every device, without an 8K atlas.

## Relations
- Depends on: [M01](M01_FORMAT_SPEC.md), [M02](M02_PYTHON_CORE.md), [M05](M05_ENGINE_ADAPTERS.md)
- Enables: none

## Requirements
- [x] R1: Empty texels use a smooth (push-pull) fill for RGB and a nearest-texel fill for depth (spec §4.4).
- [x] R2: Optional separate `depth` atlas (spec v2); writers use it with KTX2, PNG/WebP files stay v1.
- [x] R3: Python core writes KTX2 (`KHR_texture_basisu`, UASTC + zstd; depth without RDO); `inspect` validates it.
- [x] R4: three.js adapter loads KTX2 atlases and the `depth` atlas; M04 renderers reject them with a clear error.
- [x] R5: Atlas split into pages ≤ 2048², uploaded into one texture array at load time. KTX2 only; PNG/WebP stay one v1 texture (deferred: no use for the goals, and the M04 renderers read v1).
- [x] R6: Low-memory devices load a half-resolution file (`<output>_half.glb`, opt-in at bake) instead of mip level 1 (decided 2026-11-30: no size cost to the full file).

## Verification (built right)
- [x] V1: Gnome KTX2 vs PNG, three.js WebGPU + WebGL2, parallax on, 5 angles: < 1 % pixel diff. 0.14–0.35 % of object pixels differ by > 16/255, mean 1.6–2.4/255, same on both backends.
- [ ] V2: GPU memory of the atlases ≤ 1/3 of RGBA8 (formats read back from the loaded textures). Now 3/8: all three land as BC7; three's KTX2Loader has no BC4/EAC-R11 target for depth.
- [ ] V3: File size of the gnome ≤ 50 % of the 4181 kB baseline with V1 holding. Now 3317 kB (79 %, with mips 0–3).
- [x] V4: A grid × cell bake above 4096 loads with no texture larger than 2048². Gnome upscaled ×4 to 8192² (cell 512): 16 pages of 2048², three arrays of 64 MB (192 MB as BC7), renders on WebGPU and WebGL2.
- [ ] V5: Loads on a device limited to 4096² textures.

## Validation (built the right thing)
- [ ] VA1: User ships a forest of impostors on desktop and mobile; signal: no visible loss, loads on their target phones.

## Log
- 2026-11-30: Created. Spike on the gnome (2048², grid 16, 18 % texels visible), errors from `ktx extract --transcode rgba8`:
  - Packed normal+depth in UASTC: depth p99 11/255 (8.6 % R). Depth alone: p99 1/255. Normals alone: 3.2° mean, same as packed.
  - ETC1S: albedo 28.6 dB, normals 10.5° mean. Rejected.
  - Split, smooth fill, UASTC RDO 1 + zstd, with mips: 3981 kB (−5 %). Half-res normals: 2850 kB (−32 %), 8.4° mean. Half-res depth: p99 11/255, rejected.
  - Encode time ~9 s per 2048² texture.
- 2026-11-30: R1 done (`smooth_fill`): tree PNG −19 %, gnome WebP −14 %.
- 2026-11-30: R2–R4. Spec v2 adds `depth` (§4.6); PNG/WebP stay v1. `glb.write(..., image_format="ktx2")` runs `ktx create` (UASTC q2 + zstd 18; RDO 1 on albedo/normal), 3 encodes in parallel, no mips (the shaders read level 0). three.js: KTX2 through `parser.getDependency("texture")` + `setKTX2Loader`. M04 renderers and `decodeImages` reject KTX2/v2. Blender: `KTX2` image option. Gnome re-encoded from its atlases (`web/demo/local/gnome_{png,webp,ktx2}.glb`): 5177 / 3680 / 2327 kB, KTX2 encode 4.9 s.
- 2026-11-30: Against the committed sample (nearest fill, 4181 kB), three/WebGPU, 5 angles, % object pixels > 16/255: smooth-fill PNG 0.29–1.50 %, KTX2 0.37–1.75 %. Above 1 % only on the steep views (pitch 0.6 and 1.2): a thin sliver on the hat tip's outline, where parallax now reads averaged fill depth. Not judged visible.
- 2026-11-30: R5. Spec §4.7 (folded into v2, which changed shape after the KTX2 commit): atlas fields are per-page arrays + `pageCells`; reference picks `M = ceil(W / 2048)` pages per side, `P = ceil(N / M)`. Fallback material points at the page with the front view. three.js stacks transcoded pages into a `CompressedArrayTexture` (one 2D texture when there is one page); same per-page UV maths for every file. Paged vs single-page KTX2 gnome, 12 angles incl. seams: 0.04–0.11 % of object pixels > 16/255, identical on WebGPU and WebGL2 (4 even pages and 9 padded pages). 8K encode 4.8 s / 7817 kB but from nearest-upscaled content, not representative.
- 2026-11-30: R6 options measured on the KTX2 gnome (base 2321 kB): base + half level 3097 kB (+33 %), full mips 3505 kB (+51 %), separate half file 775 kB. User chose the separate file. `Baker.glbs(half=True)` → `{"": full, "_half": half}`; `half_res` = 2x2 box per atlas (normals renormalized), needs cell % 16. CLI `encode --half`, Blender "Half-res file for phones". The app picks the file; no runtime change. Half vs full render at the demo distance: 7.8 % of object pixels > 16/255 (softer, as expected at 4x the cell's size); loads as 1024² on three/WebGPU.
- 2026-11-30: Depth back to nearest fill (R1 amended). First Blender KTX2 bake (gnome 12×12 hemi, 512 px) showed hat notches and stray fragments near the hand, parallax on only. Same atlases as PNG: same glitch on M04 and three (not KTX2). Depth refilled nearest: gone. Push-pull leaves block averages against the outline, where parallax reads depth. Cost: KTX2 13143 → 14406 kB (+10 %); fill 0.16 s per 512 px view (jump flooding, int32, in place; 2.7× the old version).
- 2026-12-01: Mips (gap vs the kvyverse shader, which picks the mip from the unshifted uv). Spec §4.5: LOD = `log2(S · max |∂uv|)` from cell uv before the parallax shift, clamped to [0, 3]: `S` is a multiple of 8, so a box chain stays inside cells up to level 3. KTX2 ships levels 0–3 (`ktx create --generate-mipmap --mipmap-filter box --levels 4`); sampler minFilter 9987 for every format. Runtimes: three.js generates mips for PNG/WebP, raw WebGL2 `generateMipmap`, raw WebGPU a 2x2 box pass (`textureLoad`, linear for sRGB). Demo gnome re-encoded from its own transcoded KTX2 (the lossless source was lost): 2210 → 3317 kB (+50 %), half 748 → 1140 kB. All three paths render; shimmer reduction not measured.
