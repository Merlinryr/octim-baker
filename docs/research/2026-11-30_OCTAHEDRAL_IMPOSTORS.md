# Octahedral impostors with silhouette strips

**Date:** 2026-11-30
**Status:** Open

## Description
How octahedral impostors are baked and rendered, what the late-2026 "GTA 6 strip" variant adds, and how to build both in WebGPU/WebGL.
Raw code capture of the kvyverse tutorial (full `ImpostorStrips` TSL shader, full `bake_impostor.py`): [OCTAHEDRAL_IMPOSTORS.md](OCTAHEDRAL_IMPOSTORS.md). Its prose was lost in the scrape; this note replaces the prose.

## Problem
How does the technique work exactly, what are the current optimizations, and what is the shortest path to a WebGPU/WebGL baker + renderer?

## Research

**Origin and core idea (2018)**
- Capture the object from many directions, store every view in one atlas, draw one card that shows the view closest to the camera. Shipped in Fortnite BR (map 2.0) and the Apple Park AR demo. [Brucks, *Octahedral Impostors*, shaderbits.com, 2018](https://shaderbits.com/blog/octahedral-impostors), plugin: [ictusbrucks/ImpostorBaker](https://github.com/ictusbrucks/ImpostorBaker)
- Views sit on the vertices of a virtual N×N grid. The grid is mapped to directions with an octahedral (full sphere) or hemi-octahedral (upper hemisphere) mapping. Spacing is near-uniform, unlike pitch/yaw rings, which waste views near the pole. Hemi gives more views near the horizon, where trees are seen. — Brucks 2018
- Grid sizes: 12×12 for Fortnite's main pines, 8×8 for small farm trees. — Brucks 2018
- The card must be locked to the frame's capture basis (right = cross(up, dir), up = cross(dir, right)). A free camera-facing sprite spins wildly near the top view. — Brucks 2018
- **3-frame blend:** find the grid quad (`floor(grid)`), split it on the diagonal, take the 3 corners of the triangle that contains the view point, weight them barycentrically. Each of the 3 frames is read through a *virtual frame projection*: the card point is projected onto that frame's plane. The result is no popping and a slight blur. — Brucks 2018
- **Depth parallax:** one bump-offset step using baked depth. Works on dense trees that form a shell. Gives noise on sparse trees. **Pixel depth offset** fixes intersections with the ground but smears TAA. — Brucks 2018
- Brucks' baker already auto-cuts a card mesh from the combined alpha of all frames, with a manual override. It fails on thin objects and on fully empty rows. — Brucks 2018
- Fortnite numbers: about 270k always-loaded HLOD verts saved (about 10 MB). Standing in a forest: about 500k triangles saved. Cost: about 600 extra draw calls for the whole island. Textures per tree: 2048² base color/alpha + 1024² normal/depth = 6.8 MB. On mobile, 1024² ASTC = 341 KB each. — Brucks 2018
- Ortho size = bounding-sphere diameter, so no per-view bounds are needed. Select frames with the view vector to the *object center*, so all vertices agree. Do the ray–plane UV per fragment to avoid distortion. The author lists stochastic 1-sample blend + TAA as unexplored in that article. [Arycama, *Imposter Baking and Rendering (WIP)*, 2024](https://arycama.github.io/2024/10/05/Imposters.html)

**The 2026 "strip" variant (attributed to GTA 6)**
- Evidence for Rockstar: one fan-posted wireframe of a GTA 6 palm, a card cut into 8 horizontal bands of 2 triangles each. No Rockstar statement. Treat it as an inference. [Popescu, *Eight quads, not one*, vault80.com, 2026-11-27](https://vault80.com/blog/impostors-eight-quads/)
- Unity URP recreation: 8 strips per view, each with a 4-bit left edge and a 4-bit right edge, packed into 2 uints = 8 bytes/view. The vertex shader reads the 3 blended views, merges their strips and moves the vertices. No CPU work. [@TruestoryStd on X, 2026-11-28](https://x.com/TruestoryStd/status/2126707814534176974)
- New vs 2018: the per-view (not global) silhouette, its 8-byte encoding, and the vertex-shader union over the 3 blended frames. Hemi-oct grid, 3-frame blend and parallax are all Brucks 2018.

**kvyverse three.js TSL tutorial (reference implementation)** — [kvy, *Octahedral Tree Impostors*, kvyverse.com, 2026-11 (CC BY 4.0)](https://kvyverse.com/octahedral-tree-impostors). No GTA mention in the parts read.
- Asset: Quaternius tree, 6,265 tris, becomes 16 tris (8 strips × 2).
- **Bake (Blender 5):**
  - 8×8 hemi-oct grid, 256 px cells, 2048² atlases.
  - Orthographic camera with `ortho_scale = 2R`, where R = max vertex distance from the bbox center. Every frame then has the same world scale.
  - Passes: Diffuse Color (unlit albedo), Normal, Z, Alpha, written to EXR by the compositor.
  - Principled BSDFs are made dielectric during the bake, because metals have a black diffuse pass.
  - Post-processing: un-premultiply, convert normals to y-up, dilate color into empty texels, fill empty depth with the nearest surface.
  - Outputs:
    - `albedo_alpha`: sRGB, A = coverage.
    - `normal_depth`: world normal `n*0.5+0.5`, A = depth `(Z−R)/2R` (0 front, 0.5 center plane, 1 back), linear.
    - `impostor_data.json`: grid, radius, center, packed strips, silhouette radius per frame.
  - Ship as lossless WebP with `exact`, so RGB under alpha=0 survives.
- **Grid ↔ direction (y-up):**
  - Cell (i, j) → `e = (i,j)/7·2−1`, `p = ((ex+ey)/2, (ex−ey)/2)`, `dir = normalize(p.x, 1−|p.x|−|p.y|, −p.y)`.
  - Inverse: `b = (d.x, −d.z, max(d.y,0))`, `p = b.xy/(|b.x|+|b.y|+b.z)`, `g = ((p.x+p.y, p.x−p.y)·0.5+0.5)·7`.
  - Frame basis: `r = normalize(cross(up, f))`, `u = cross(f, r)`.
- **Per-frame plane projection** (card point P, view dir d, frame basis f/r/u): `Pk = P − d·(P·f)/max(d·f, 0.05)`, then `uv = (Pk·r, Pk·u)/2R + 0.5`, sampled at `(cell + clamp(uv, 0.002, 0.998))/8`.
- **Strip encoding:**
  - Per row, the left edge is quantized to 1/32 steps in [0, 15/32]. The right edge is stored as `q−17`, covering [17/32, 1].
  - 4 bits each: 16 steps on the half-width give 1/32 precision, instead of 1/16 over the full width.
  - `(15, 0)` marks an empty row. Edges are snapped outward.
  - A row that sits entirely on one side is clamped past the middle (slightly wider, never cut off).
- **Runtime steps:**
  1. Object-space view dir → hemi-oct grid point `g`.
  2. Base cell = `clamp(floor(g),0,6)`. Weights `(1−max(t), |tx−ty|, min(t))`.
  3. Camera-facing card.
  4. Per frame: project the card point onto the frame plane → per-frame UV.
  5. Blend albedo/normal weighted by `alpha × weight`, alpha-test 0.5.
  6. Strips = union of the 3 frames' row edges ± 1/32.
- **Depth parallax:** `uv = uv0 + off·(0.5 − depth)`, with `off = (v·r, v·u)/(v·f)`. Three details are required:
  - The ray goes from each card point to the camera, not a single direction.
  - It is computed per fragment. Per-vertex values break the trunk at row seams.
  - Depth is filled into empty texels.

  Also: the mip level comes from the *unshifted* UV gradients, because the shift jumps at depth edges.
- **Measured outline overlap vs the real mesh (IoU, mean of 5 views, 8°–68° elevation):**

  | Setup | IoU |
  |---|---|
  | No depth | 0.823 |
  | One view direction for the whole card | 0.836 |
  | Per-point ray | 0.944 |
  | Second step | 0.954 |

  The demo keeps one step: 3 extra texture reads, 9 instead of 6.
- **Fragment area as a share of the full card (mean over 64 views):**

  | Setup | Share |
  |---|---|
  | Opaque pixels (floor) | 22.7 % |
  | Ideal 8 strips, 1 view | 33.8 % |
  | Demo, nearest view | 40–55 % |
  | Demo, 3-frame blend | 42–72 % |

  No frame times are given.
- **Roll fix:** near the hemisphere top, the 3 frames are rotated against the card, so row bands stop being horizontal. The fix computes `sinRoll` in the card plane, widens the edges by `0.5·sinRoll` together with the neighbour rows, and drops strips above about 14° (`sinRoll > 0.24`). It intersects the result with a per-frame silhouette-circle chord. Cleaner alternative: bake image axes that rotate smoothly over the grid.
- **Limitations listed:**
  - Only left/right edges are stored (top/bottom trim possible).
  - Single depth step gives stretched leaves at sharp depth edges. More steps (POM-like) would fix it.
  - Depth of the flat card is written, not corrected depth.
  - Hard-surface objects show blending more.
  - Very close up, outline edges may clip.
  - The shader is per object; per-object values should move to instance attributes for forests.

**How much the strips really save**
- Different metric from kvyverse. On procedural silhouettes at 512 px (fragment multiplier, lower is better): spruce 8 bands ×1.78 vs convex hull ×1.85; palm bands ×3.76 vs hull ×3.54; 16 bands beat the hull. In a palm-forest heat map, the bands removed about 9 % of fragments vs plain quads. — Popescu 2026
- Why bands over a hull: each band stays a rectangle, so its UVs are an atlas sub-range and mips are untouched. The table is 16 numbers. The vertex cost is negligible. — Popescu 2026
- Thin bands add 2×2-quad edge waste at the seams. — Popescu 2026
- Gain depends on the shader:
  - Alpha test disables early-Z for the draw.
  - With a cheap depth prepass, the gain is small.
  - Deferred G-buffer without a prepass gains the most.
  - Measure first. The author's rule: under 0.2 ms gain, revert. Moving the swap distance gained more than any trim.

  — Popescu 2026
- Convex hull over the union of all sprites: about 30 % of pixels saved with 5 vertices. Forum user quoted by Popescu 2026 (thread: [*A forest of octahedral impostors*](https://discourse.threejs.org/t/a-forest-of-octahedral-impostors/85735), not opened).

**Web implementations**
- [agargaro/octahedral-impostor](https://github.com/agargaro/octahedral-impostor) (`@three.ez/octahedron-imposter` 0.0.1, MIT, last commit 2025-11-03, "wip"):
  - WebGL only: GLSL patched into `onBeforeCompile`.
  - **Bakes at runtime on the GPU** into a `WebGLRenderTarget` with 2 MRT outputs (albedo, normalDepth). It renders one ortho viewport per cell.
  - Options: `renderer`, `target`, `useHemiOctahedron`, `spritesPerSide` (default 16), `textureSize`, `cameraFactor`, `alphaClamp` (default 0.4), `transparent`, `baseType`.
  - Blends 3 frames with flat varyings. It reads the dominant frame first and discards early.
  - Parallax is commented out. The card is a plain `PlaneGeometry`.
- three.js `WebGPURenderer` falls back to a WebGL 2 backend. TSL compiles to WGSL or GLSL, so one TSL material covers both. `forceWebGL: true` tests the fallback. [three.js manual, *WebGPURenderer*](https://threejs.org/manual/#webgpurenderer)
- Older engine ports: [MaxRoetzler/IMP](https://github.com/MaxRoetzler/IMP) (Unity, depth parallax), [luezpz/URPIMP](https://github.com/luezpz/URPIMP), [SIsilicon/Godot-Octahedral-Impostors](https://github.com/SIsilicon/Godot-Octahedral-Impostors).

## Conclusion
- An octahedral impostor is an N×N hemi-oct atlas of ortho views with albedo+alpha and normal+depth. It is drawn as one card that blends the 3 nearest views through per-frame plane projection, plus one depth-parallax step. The 2026 "GTA 6" addition is a per-view 8-strip silhouette (8 bytes/view), merged over the 3 frames in the vertex shader. For one tree, kvyverse measures the strips at about 42–72 % of the full card's area. Popescu measures about 9 % fewer fragments in a procedural palm-forest scene. The two metrics are not comparable. The real gain depends on prepass/deferred and must be measured.
- Proposed path for this repo (not yet validated):
  - **Bake:** the only complete bake pipeline read is kvyverse's Blender script. A browser GPU bake exists only for `WebGLRenderer` (agargaro, without parallax). Blender vs in-browser baking is an open choice.
  - **Post-pass (either way):** un-premultiply, dilate color, fill depth, then emit the strip table and silhouette radii from the baked alpha. Parallax depends on the depth fill.
  - **Render:** one TSL `MeshStandardNodeMaterial`, as kvyverse does. WebGPU first, WebGL2 through the same renderer.
- Not verified, research before building:
  - MRT atlas bake under `WebGPURenderer`, and whether its depth is good enough for parallax.
  - GPU texture compression of the atlases (KTX2/Basis vs lossless WebP) and mip bleed between cells.
  - Instanced/indirect drawing for forests: WebGPU indirect draws vs WebGL2 instancing.
  - Corrected depth output (pixel depth offset) in TSL.
- Milestones: [M01 format spec](../milestones/M01_FORMAT_SPEC.md), [M02 Python core](../milestones/M02_PYTHON_CORE.md), [M04 web runtime](../milestones/M04_WEB_RUNTIME.md).
