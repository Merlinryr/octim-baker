# octim-web

Decode and render `OCTIM_octahedral_impostor` `.glb` files ([spec](../spec/README.md)) with WebGPU or WebGL2. No runtime dependencies.

```ts
import { decode, decodeImages, instanceData, WebGPUImpostorRenderer, WebGL2ImpostorRenderer } from "octim-web";

const impostor = decode(await (await fetch("tree.glb")).arrayBuffer());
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

## Develop

```
npm install
npm test             # decoder tests against spec/samples/tree.glb
npm run dev          # demo on http://localhost:5180  (?api=webgl2, ?compare, ?src=file.glb, ?cam=yaw,pitch,dist)
npm run build        # dist/
```

In the demo, `octimDiff()` (with `?compare`) returns the WebGPU vs WebGL2 pixel difference and
`octimCard()` the share of the full card that the strips rasterize.

## Limits

- Atlases are sampled at mip level 0 only (no mip chain).
- Instances have position and uniform scale only, no rotation.
- KTX2 images are decoded to a `Blob` but not transcoded.
