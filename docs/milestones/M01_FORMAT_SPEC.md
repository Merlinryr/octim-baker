# M01: Impostor format spec

**State:** Done
**Goal:** A written, versioned spec for a single-file impostor: GLB with a vendor glTF extension.

## Relations
- Depends on: none. Research: [2026-11-30_OCTAHEDRAL_IMPOSTORS](../research/2026-11-30_OCTAHEDRAL_IMPOSTORS.md)
- Enables: [M02](M02_PYTHON_CORE.md), [M04](M04_WEB_RUNTIME.md)

## Requirements
- [x] R1: Extension name uses a vendor prefix (not `EXT_`/`KHR_`): `OCTIM_octahedral_impostor`.
- [x] R2: Spec defines grid size, layout (hemi/full octahedral), radius, center, cell size, axis convention (y-up), depth convention `(Z−R)/2R`.
- [x] R3: Spec defines two atlases (albedo+alpha sRGB, normal+depth linear), stored as glTF images (WebP/PNG; KTX2 optional).
- [x] R4: Spec defines the strip table (8 rows × 4-bit left/right per view, empty marker) and per-view silhouette radius as accessors.
- [x] R5: The GLB contains a strip-card mesh, so plain glTF viewers show a flat card.
- [x] R6: Spec has a version field and states forward-compatibility rules.
- [x] R7: One reference `.glb` sample with a JSON schema for the extension object. Spec: [spec/README.md](../../spec/README.md).

## Verification (built right)
- [x] V1: Reference sample passes `gltf-validator` with no errors (unknown extension warning only).
- [x] V2: Extension object validates against the JSON schema.

## Validation (built the right thing)
- [x] VA1: User reads the spec and can hand-decode the sample; signal: no open questions.

## Log
- 2026-11-30: Created. GLB + custom extension chosen over a new binary format.
- 2026-11-30: Spec v1 draft, schema, analytic sample `spec/samples/tree.glb` + test vectors. Validator: 0 errors, 0 warnings. Strip/silhouette rules match kvyverse (alpha > 0.3).
- 2026-11-30: Spec reviewed and accepted by the user. Done.
- 2026-11-30: Spec v2 (`depth` atlas, pages, KTX2 only in v2) added for M07; v1 files stay valid.
