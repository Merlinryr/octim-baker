# OCTIM_octahedral_impostor

**Version:** 2 · **Status:** Accepted · **Written against:** glTF 2.0

A single `.glb` holds a complete octahedral impostor: two view atlases (three in v2), a silhouette strip table and a strip-card mesh. Engines that know the extension draw a 3-view blended impostor. Other glTF viewers draw a flat card showing the front view.

Background: [research note](../docs/research/2026-11-30_OCTAHEDRAL_IMPOSTORS.md). Schema: [schema/OCTIM_octahedral_impostor.schema.json](schema/OCTIM_octahedral_impostor.schema.json). Demo sample and test vectors: [samples/](samples/). [tools/make_sample.py](tools/make_sample.py) builds an analytic reference sample with self-checks.

The key words MUST, SHOULD and MAY are used as in RFC 2119.

## 1. Conventions

- Axes are glTF axes: right-handed, +Y up, units in metres.
- All directions point **from the capture center towards the camera**.
- `N` = `grid` (views per side). `S` = cell size in pixels. `R` = `radius`. `C` = `center`.
- View index `k = j * N + i` for cell `(i, j)`.
- `sgn(x)` = +1 if `x >= 0`, else −1.

## 2. Extension object

The extension sits on a **mesh**: `meshes[m].extensions.OCTIM_octahedral_impostor`. The name MUST be listed in `extensionsUsed`. It SHOULD NOT be in `extensionsRequired`, so plain viewers still load the fallback.

| Property | Type | Required | Meaning |
|---|---|---|---|
| `version` | integer | yes | `1`, or `2` (separate `depth`, atlas pages). |
| `layout` | `"hemi"` \| `"full"` | yes | View mapping (§3). |
| `grid` | integer ≥ 2 | yes | `N`, views per side. |
| `radius` | number > 0 | yes | `R`, capture-sphere radius, in mesh units. |
| `center` | number[3] | yes | `C`, capture-sphere center in the **source object's** space. Informative: the mesh is already centered on it (§7). |
| `alphaCutoff` | number in [0, 1] | no, default 0.5 | Alpha-test threshold for the blended coverage. |
| `albedo` | textureInfo (v1), textureInfo[] (v2, one per page) | yes | Albedo + coverage atlas (§4.2). |
| `normalDepth` | textureInfo (v1), textureInfo[] (v2) | yes | Normal (+ depth in v1) atlas (§4.3). |
| `depth` | textureInfo[] | v2 only, required | Depth atlas (§4.6). MUST be absent in v1. |
| `pageCells` | integer in [1, N] | v2 only, required | Views per page side (§4.7). MUST be absent in v1. |
| `strips` | accessor index | yes | Strip table (§5). |
| `silhouette` | accessor index | yes | Silhouette radius per view (§6). |

`textureInfo` is the core glTF object (`index`, optional `texCoord` ignored). Unknown properties MUST be ignored.

**Versioning.** A decoder MUST reject a `version` greater than the one it implements. New optional properties do not bump the version. Any change to existing semantics does.

## 3. View grid

Each atlas cell `(i, j)`, with `0 <= i, j < N`, holds the view from direction `f(i, j)`.

### 3.1 Cell → direction

```
ex = i / (N-1) * 2 - 1,   ey = j / (N-1) * 2 - 1

hemi:  px = (ex + ey) / 2,  py = (ex - ey) / 2,  pz = 1 - |px| - |py|
full:  px = ex, py = ey,    pz = 1 - |ex| - |ey|
       if pz < 0:  px = (1 - |ey|) * sgn(ex),  py = (1 - |ex|) * sgn(ey)

f = normalize(px, pz, -py)
```

### 3.2 Direction → grid point

The decoder turns the view direction `d` (object space, unit) into a continuous grid point `g` in `[0, N-1]²`:

```
ax = d.x,  ay = -d.z,  az = d.y

hemi:  az = max(az, 0)
       s  = max(|ax| + |ay| + az, 1e-8)
       p  = (ax, ay) / s
       q  = (p.x + p.y, p.x - p.y)
full:  p  = (ax, ay) / (|ax| + |ay| + |az|)
       if az < 0:  p = ((1 - |p.y|) * sgn(p.x), (1 - |p.x|) * sgn(p.y))
       q  = p

g = (q * 0.5 + 0.5) * (N - 1)
```

`hemi` views from below the horizon reuse the horizon views.

### 3.3 Frame basis

Each view's image axes:

```
right = normalize(cross((0,1,0), f))      // if |cross| < 1e-6: right = (1,0,0)
up    = cross(f, right)
```

`samples/test_vectors.json` lists `f`, `right`, `up` for chosen cells of both layouts at `N` = 8 and 9.

## 4. Atlases

### 4.1 Layout

- Both atlases are square and have the same cell layout. For each atlas, `S` = width / `N` MUST be an integer and a multiple of 8 (strip rows are eighths of a cell).
- `normalDepth` MAY be smaller than `albedo` (e.g. half size). Strips and silhouettes are defined on `albedo`.
- Cell `(i, j)` covers image pixels `x ∈ [i*S, (i+1)*S)` and `y ∈ [(N-1-j)*S, (N-j)*S)`, with y counted from the **top** of the image. So `j = 0` is the bottom row of cells.
- Inside a cell, image right is `+right` and image up is `+up`. The cell spans `[-R, R]` on both axes, centered on `C`.
- A point at cell coordinates `(u, v)` ∈ [0,1]² (v up) has glTF UV `((i + u) / N, 1 - (j + v) / N)`.
- Each view is an **orthographic** projection along `-f`.

### 4.2 `albedo`

- RGB: surface color without lighting, sRGB (like glTF `baseColorTexture`).
- A: coverage, linear, **straight (not premultiplied)**.

### 4.3 `normalDepth`

- RGB: unit surface normal in object space (glTF axes), stored as `n * 0.5 + 0.5`. Linear.
- A (v1 only; ignored in v2, see §4.6): depth along the view, linear:

  ```
  depth = 0.5 - dot(P - C, f) / (2R)       // clamped to [0, 1]
  ```

  So 0 is the front of the capture sphere, 0.5 the plane through `C`, and 1 the back.

### 4.4 Empty texels

Texels with coverage 0 MUST NOT be left black. Writers MUST fill RGB of both atlases, and the depth, from the covered texels of the **same cell**. Any such fill is valid. For RGB a smooth one (low-frequency away from the outline) is RECOMMENDED because it compresses far better; the reference ([python/octim](../python/octim/pixels.py)) uses push-pull: coverage-weighted 2x2 averages down to 1x1, then each hole takes the next coarser value. For depth, writers SHOULD copy the nearest covered texel: the parallax step reads depth just outside the outline, and an averaged fill jumps there (notches and stray fragments at the silhouette, measured on a 12×12, 512 px gnome). Without this, filtering, mips and the parallax step read garbage at the outline. A cell with no coverage at all gets depth 0.5.

### 4.5 Images and sampling

- `albedo` (and `normalDepth` in v1) MUST have an alpha channel. PNG (core). WebP (`EXT_texture_webp`) or KTX2 (`KHR_texture_basisu`) MAY be used with those extensions, listed in `extensionsRequired`. JPEG MUST NOT be used.
- KTX2 MUST only be used in v2. Writers SHOULD use UASTC (ETC1S loses too much: albedo 28.6 dB, normals 10° mean on the reference gnome) and SHOULD NOT apply RDO to `depth`. KTX2 `albedo` uses an sRGB format, the others a UNORM one.
- 8 bits per channel. Writers SHOULD keep RGB under zero alpha intact (e.g. lossless WebP with `exact`).
- Decoders MUST decode the images **without alpha premultiplication**. `normalDepth` and `depth` MUST also be decoded without colour-space conversion. Premultiplying scales the normals by depth and erases the filled texels of §4.4. In browsers: `createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' })`.
- Samplers SHOULD clamp to edge. Decoders MUST clamp lookups inside the cell.
- Mips: decoders SHOULD sample mip `clamp(log2(S * max(|∂(u,v)/∂x|, |∂(u,v)/∂y|)), 0, 3)`, with `(u, v)` the cell coordinates before the parallax shift (the shift jumps at depth edges). `S` is a multiple of 8, so levels 0–3 of a 2x2 box chain never mix cells; higher levels do and MUST NOT be sampled. KTX2 writers SHOULD store levels 0–3 made with a box filter; decoders generate them for PNG and WebP.

### 4.6 `depth` (v2)

- R: the depth of §4.3, same convention. Other channels are ignored. Linear.
- Same size and cell layout as `albedo`. Decoders MUST read depth from here when `version` is 2.
- Why: block compression (KTX2) shares precision between RGB and A, so depth packed in `normalDepth`.A comes back with ~11/255 error; alone it keeps ~1/255.

### 4.7 Pages (v2)

In v2 each atlas is split into pages, so no texture has to hold the whole grid (devices often cap textures at 4096 or less).

- `P` = `pageCells`, `M = ceil(N / P)` pages per side. Each atlas array has `M²` entries, page `p = pj * M + pi`.
- View `(i, j)` lives in page `(floor(i / P), floor(j / P))` at local cell `(i mod P, j mod P)`, laid out inside the page like §4.1 with `P` in place of `N`.
- All pages of all atlases have one size, `P * S` square. Cells past the grid (`i` or `j` ≥ `N`) are never sampled; writers SHOULD leave them zero.
- Writers SHOULD pick the fewest pages that respect their size limit, split evenly: `M = ceil(N*S / limit)`, `P = ceil(N / M)`. The reference uses limit 2048.
- Runtimes MAY upload the pages as one array texture (layer = `p`), round the view's cell to an integer before picking the page, and keep the same per-page UV maths. One page (`P = N`) is the v1 layout.

## 5. Strip table

The card is cut into 8 horizontal rows. Each view stores, per row, where the silhouette starts and ends.

- **Accessor:** `componentType` 5123 (UNSIGNED_SHORT), `type` VEC4, `count` N·N, in view order `k`.
- The accessor's bufferView MUST start at a byte offset that is a multiple of 4.
- Each element is `(L & 0xFFFF, L >> 16, R & 0xFFFF, R >> 16)`. Read as little-endian bytes, that is the same as two uint32 words `[L, R]`, so a decoder MAY view the buffer as `Uint32Array`.
- Row `r` (0 = bottom, 7 = top) covers cell `v ∈ [r/8, (r+1)/8)`. Its 4-bit codes are `qL = (L >> 4r) & 15` and `qR = (R >> 4r) & 15`.

**Decoding (cell u units):**

```
left  = qL / 32              // 0 .. 15/32
right = (qR + 17) / 32       // 17/32 .. 1
(qL, qR) == (15, 0)          // row is empty
```

**Writing**, from the 8-bit coverage of the cell:

- A texel counts if its alpha / 255 is > 0.3. This MUST stay below `alphaCutoff`: a blend of views that are all ≤ 0.3 can never pass the cutoff, so nothing visible is cut.
- For row `r`, let `x0` and `x1` be the first and last counted column, in pixels.
- `qL = clamp(floor(x0 / S * 32), 0, 15)`.
- `qR = clamp(ceil((x1 + 1) / S * 32), 17, 32) - 17`.
- A row with no counted texel is written as `(15, 0)`. A real row that encodes to `(15, 0)` is written as `(14, 0)`.
- Edges therefore only round outward. The left edge never passes 15/32 and the right edge never passes below 17/32, which is 1/32 precision on each half.

**Runtime (informative):** take the union of the 3 blended views' row edges, widen by 1/32, and handle rotated views near the top. See the research note.

## 6. Silhouette

- **Accessor:** `componentType` 5126 (FLOAT), `type` SCALAR, `count` N·N, view order `k`.
- Value, in cell units (1 = cell width): `ceil(dmax * S + 1) / S`, where `dmax` is the largest distance from the cell center to the center of a counted texel (§5). It is 0 for a cell with no counted texel.
- It is a circle **centered on the cell center** that holds every counted texel with at least one texel to spare.
- The width of that circle at any row stays valid however the view is rotated, which bounds the strips near the top.

## 7. Mesh and fallback

- The mesh carrying the extension MUST have exactly one primitive: the **strip card**, centered on `C`. The writer SHOULD put the mesh on a node translated by `C`, so it sits where the source object was.
  - 8 strips × 4 vertices = 32 vertices, 16 triangles, `mode` 4.
  - Indices UNSIGNED_SHORT. Strip `r` uses vertices `4r .. 4r+3` in order (left-bottom, right-bottom, right-top, left-top), as triangles `(0,1,2)` and `(0,2,3)`.
  - `POSITION`: `(R * (2*side - 1), R * (2*(r + top)/8 - 1), 0)`. The card lies in the z = 0 plane and faces +Z.
  - `_STRIP` (FLOAT VEC2): `(side, 2r + top)`, with `side, top ∈ {0, 1}`. The runtime moves the vertices from this. A vertex sits on boundary `b = r + top`. The runtime SHOULD place it from the union of rows `b-1` and `b` (clamped to 0..7), so the two strips meeting at a boundary share its vertices and leave no crack.
  - `TEXCOORD_0`: UVs of the **fallback cell** `floor(g(+Z) + 0.5)` (§3.2): cell `(0, N-1)` for `hemi`, cell `(floor(N/2), 0)` for `full`.
- In v2, `TEXCOORD_0` addresses the fallback cell inside its page (§4.7).
- The primitive's material is the fallback: `baseColorTexture` = albedo (v2: the page that holds the fallback cell), `alphaMode` MASK, `alphaCutoff` = `alphaCutoff`, `doubleSided` true, metallic 0, roughness 1.
- A plain viewer shows the front view on a flat card. An impostor runtime ignores the material and `TEXCOORD_0`.

## 8. Decoder checklist (informative)

1. Parse the GLB and find the mesh with the extension. Check `version`.
2. Decode the images without premultiplication (§4.5). Upload `albedo` as sRGB, `normalDepth` and `depth` as linear data. In v2, read depth from `depth`.R.
3. Read `strips` as `Uint32Array(N*N*2)` and `silhouette` as `Float32Array(N*N)`.
4. Draw the `_STRIP` mesh with an impostor shader. Uniforms: `N`, `layout`, `R`, `alphaCutoff`, strips, silhouette.

## 9. Changes

- v1 (2026-11-30): first version.
- v2 (2026-11-30): `depth` atlas and atlas pages (`pageCells`, texture arrays); KTX2 allowed only in v2. v1 files stay valid; the reference writes v2 for KTX2 only.
