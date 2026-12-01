# octim-web

Decode and render `OCTIM_octahedral_impostor` `.glb` files ([spec](../spec/README.md)) with WebGPU or WebGL2. No runtime dependencies.

```ts
import { decode, decodeImages, instanceData, WebGPUImpostorRenderer, WebGL2ImpostorRenderer } from "octim-web";

const impostor = decode(await (await fetch("octim_gnome.glb")).arrayBuffer());
const images = await decodeImages(impostor);             // no premultiplication, no colour conversion

// WebGPU
const r = await WebGPUImpostorRenderer.create(device, canvasFormat, impostor, images);
r.setInstances(instanceData([[0, 0, 0], [5, 0, 0]]));    // capture-center positions (+ uniform scale)
r.draw(renderPass, { viewProj, cameraPosition });         // column-major, WebGPU depth range 0..1

// WebGL2 (same parameters, GL depth range -1..1)
const g = new WebGL2ImpostorRenderer(gl, impostor, images);
g.draw({ viewProj, cameraPosition });
```

`flags` in `draw` toggles `FLAG_BLEND | FLAG_STRIPS | FLAG_PARALLAX` (default all) and `FLAG_DEBUG_CARD`.
The renderers need a depth buffer (`depth24plus` by default for WebGPU, `DEPTH_TEST` enabled for WebGL2).

## three.js

`octim-web/three` is a `GLTFLoader` plugin. The impostor mesh comes out as an instanced mesh with a TSL material. It needs `WebGPURenderer` (WebGPU, or its WebGL2 fallback with `forceWebGL`); the classic `WebGLRenderer` cannot run node materials. `three` (r187+) is an optional peer dependency, so the core stays dependency-free.

```ts
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { instanceData } from "octim-web";
import { OctimLoaderPlugin, setInstances } from "octim-web/three";

const gltf = await new GLTFLoader().register((p) => new OctimLoaderPlugin(p)).loadAsync("tree.glb");
const tree = gltf.scene.getObjectByProperty("type", "Mesh") as THREE.Mesh;
setInstances(tree, instanceData([[0, 0, 0], [5, 0, 0], [0, 0, 5]]));   // local positions + uniform scale
scene.add(gltf.scene);
```

- KTX2 files (spec v2): also call `GLTFLoader.setKTX2Loader(new KTX2Loader().setTranscoderPath(...).detectSupport(renderer))`. The M04 renderers reject them. Atlas pages (spec §4.7) load as one `CompressedArrayTexture` per atlas.
- The material is a `MeshStandardNodeMaterial` (roughness 1, metalness 0) fed with the baked albedo and normals, so scene lights, environment maps and fog light it like any mesh. Lights hit the card plane, not the parallax surface: point lights closer than about the impostor radius are slightly off. The raw WebGPU/WebGL2 renderers keep their own single-light shading.
- Output is linear, so three applies its colour space and tone mapping.
- Frustum culling is off for the mesh, since the card is moved in the vertex shader. Instances have no rotation.
- `OctimLoaderPlugin(parser, { blend, strips, parallax })` turns features off (all on by default). To change them later, assign a new `createImpostorMaterial(impostor, images, options)`.

## Develop

```
npm install
npm test             # decoder tests against spec/samples/octim_gnome.glb
npm run dev          # demo on http://localhost:5180  (?api=webgl2|three|three-webgl, ?compare[=webgpu,three], ?src=file.glb, ?cam=yaw,pitch,dist)
npm run build        # dist/
```

In the demo, `octimDiff()` (with `?compare`) returns the WebGPU vs WebGL2 pixel difference and
`octimCard()` the share of the full card that the strips rasterize.

## Limits

- Instances have position and uniform scale only, no rotation.
- KTX2 images are decoded to a `Blob` but not transcoded.
