# 

**********

![Source mesh, atlas of 64 views, impostor with strips](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ae11dd4bffbd025d895c7-e702a0d28443140b3381100d791676ce48f7d2b8e94f18f9395e18c1e449a923)

**

## 

#### 

**

![Albedo atlas](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad39fd4bffbd025d895b6-5e194a63399243a1445238d02d6565d5475d48fe8471ed894280774362a58355)

**

#### 

![One picture with eight strips](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad39fd4bffbd025d895b3-5d61be5f53d7849631f14bf69b5581b33fe860243ad8789af3ceb06c53523723)

**

#### 

![Camera direction to grid point](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ae11dd4bffbd025d895c9-8490289f0d8c5bc15a7a9b45a59f5911fef27983965b20d147d15dfc93fa8ca2)

****

#### 

![Full card and cut card](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad39fd4bffbd025d895b2-016a0184d1b360dc61ced19b4a69d5bf7575b6f583f672ca3e76df8c218b4bdf)

**

#### 

## 

|  |  |
| --- | --- |
| `impostor_albedo_alpha.webp` |  |
| `impostor_normal_depth.webp` | `n * 0.5 + 0.5` |
| `impostor_data.json` |  |

*impostor_data.json (shortened)*

```json
{
  "grid": 8,
  "radius": 3.721,
  "center": [-0.039, 3.39, 0.064],
  "packed": [[2843189228, 914911778], [2843189228, 914911778], ...],
  "silhouette": [0.5039, 0.5039, ...]
}
```

### 

`R = 3.721``center``2R × 2R``2R``center`

### 

`(i, j)``i``j``flipY = true``(i, j) / 8`

*frameDirection.ts*

```ts
// direction from the tree center towards the camera of cell (i, j), three.js axes (y up)
function frameDirection(i: number, j: number): THREE.Vector3 {
	const ex = (i / 7) * 2 - 1;
	const ey = (j / 7) * 2 - 1;
	const px = (ex + ey) / 2;
	const py = (ex - ey) / 2;
	return new THREE.Vector3(px, 1 - Math.abs(px) - Math.abs(py), -py).normalize();
}
```

`normalize(cross(up, dir))``cross(dir, x)``up = (0, 1, 0)`

### 

`packed``r``4r``4r + 3`

*decode.ts*

```ts
const q = (word: number, row: number): number => (word >>> (row * 4)) & 15;

const left = q(packed[frame][0], row) / 32;          // 0 .. 15/32
const right = (q(packed[frame][1], row) + 17) / 32;  // 17/32 .. 1
// q = (15, 0) is reserved: the row is empty
```

![Bit layout](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad5d1d4bffbd025d895c0-d28dbd750ec9bca6c4d3a798c08874dd873f0559e291864da0007797e3b2e75d)

**

## 

`positionNode``colorNode``normalNode`

### 

`uv.x``uv.y`

*createStripGeometry.ts*

```ts
function createStripGeometry(R: number): THREE.BufferGeometry {
	const position: number[] = [];
	const uv: number[] = [];
	const index: number[] = [];
	for (let row = 0; row < 8; row++) {
		const first = position.length / 3;
		for (const [side, top] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
			position.push(side ? R : -R, -R + (2 * R * (row + top)) / 8, 0);
			uv.push(side, row * 2 + top);                 // uv.y = 2 * row + top
		}
		index.push(first, first + 1, first + 2, first, first + 2, first + 3);
	}
	const g = new THREE.BufferGeometry();
	g.setAttribute("position", new THREE.Float32BufferAttribute(position, 3));
	g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
	g.setIndex(index);
	return g;
}
```

### 

`frameDirection`

*step 2: pick a frame*

```ts
// direction from the impostor center to the camera, object space, y up
const d = normalize(modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz);

// hemi-octahedral encode (atlas axes: z up)
const b = vec3(d.x, d.z.negate(), max(d.y, 0));
const p = b.xy.div(abs(b.x).add(abs(b.y)).add(b.z));
const grid = vec2(p.x.add(p.y), p.x.sub(p.y)).mul(0.5).add(0.5).mul(7);   // 0..7

const ij = clamp(round(grid), 0, 7);                 // nearest picture

// direction of picture ij and its image axes (same math as frameDirection)
const frameDir = (ij) => {
	const e = ij.div(7).mul(2).sub(1);
	const q = vec2(e.x.add(e.y), e.x.sub(e.y)).mul(0.5);
	const f = normalize(vec3(q.x, q.y, float(1).sub(abs(q.x)).sub(abs(q.y))));
	return vec3(f.x, f.z, f.y.negate());             // back to y up
};
const f = frameDir(ij);
const right = normalize(cross(vec3(0, 1, 0), f));
const up = cross(f, right);
```

### 

`2R × 2R`

*step 3: card and atlas lookup*

```ts
const R = float(radius);                              // 3.721

const side = uv().x;                                  // 0 left, 1 right
const row = floor(uv().y.mul(0.5));                   // 0..7
const y = row.add(uv().y.sub(row.mul(2))).div(8);     // 0..1 bottom to top
const x = side;                                       // step 4 replaces this line

const position = right.mul(x.mul(2).sub(1).mul(R))
	.add(up.mul(y.mul(2).sub(1).mul(R)));

const atlasUV = vertexStage(ij.add(vec2(x, y)).div(8));
const color = albedoMap.sample(atlasUV);              // rgb + coverage

material.positionNode = position;
material.colorNode = color;                           // alpha feeds alphaTest
material.alphaTest = 0.5;
```

`vertexStage`

### 

`x = side``uniformArray`^

*step 4: on the CPU*

```ts
// [leftLo, leftHi, rightLo, rightHi] per picture, every value below 65536
const halves = data.packed.flatMap(([left, right]) =>
	[left & 0xffff, left >>> 16, right & 0xffff, right >>> 16]);
```

*step 4: in the shader*

```ts
const BOUNDS = uniformArray(halves, "float");

// 4-bit value of `row` in the word stored at BOUNDS[k] and BOUNDS[k + 1]
const nibble = (k, row) => {
	const word = uint(BOUNDS.element(k)).bitOr(uint(BOUNDS.element(k.add(1))).shiftLeft(uint(16)));
	return word.shiftRight(uint(row).mul(uint(4))).bitAnd(uint(15));
};

const k = int(ij.y).mul(8).add(int(ij.x)).mul(4);     // first value of this picture
const qLeft = nibble(k, row);
const qRight = nibble(k.add(2), row);
const xLeft = float(qLeft).div(32);
const xRight = float(qRight).add(17).div(32);
const empty = qLeft.equal(uint(15)).and(qRight.equal(uint(0)));

const x = select(empty, float(0.5), mix(xLeft, xRight, side));   // empty rows collapse
```

`x`

### 

`normalNode`

*step 5: normals*

```ts
const n = normalize(normalMap.sample(atlasUV).rgb.mul(2).sub(1));
material.normalNode = normalize(cameraViewMatrix.mul(vec4(modelNormalMatrix.mul(n), 0)).xyz);
```

### 

`g``g`

![Three weighted frames](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ae11dd4bffbd025d895c8-270028ca079487d2a4d5389b70f6a7573856b1fc06363e10b168fe788f7a9577)

****

1. 
2. 
3. 

![Weights inside one grid cell](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad5d1d4bffbd025d895c2-20a13c8c363330423aab77304b0d55b954e357db3e91c726b6053acde2901412)

**

*step 6: three pictures and their weights*

```ts
const base = clamp(floor(grid), 0, 6);
const t = clamp(grid.sub(base), 0, 1);
const ijA = base;
const ijB = base.add(select(t.x.greaterThan(t.y), vec2(1, 0), vec2(0, 1)));
const ijC = base.add(vec2(1, 1));
const w = vec3(float(1).sub(max(t.x, t.y)), abs(t.x.sub(t.y)), min(t.x, t.y));   // sums to 1

const axes = (ij) => {
	const f = frameDir(ij);
	const r = normalize(cross(vec3(0, 1, 0), f));
	return { f, r, u: cross(f, r) };
};
const A = axes(ijA), B = axes(ijB), C = axes(ijC);
```

![Card point projected into a picture](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad5d1d4bffbd025d895c1-4eb6592e54341c3999561eb7adb833f689513e97f0b4c7ba1071ebd16499f4d2)

*_*

*step 6: camera-facing card and per-picture coordinates*

```ts
// the card faces the camera (the tiny x nudge keeps it defined from straight above)
const rightC = normalize(cross(vec3(0, 1, 0), d.add(vec3(0.0001, 0, 0))));
const upC = cross(d, rightC);
const P = rightC.mul(x.mul(2).sub(1).mul(R)).add(upC.mul(y.mul(2).sub(1).mul(R)));

// slide P along the view direction onto the plane of picture k, read its image coordinates
const pictureUV = ({ f, r, u }) => {
	const Pk = P.sub(d.mul(dot(P, f).div(max(dot(d, f), 0.05))));
	return vec2(dot(Pk, r), dot(Pk, u)).div(R.mul(2)).add(0.5);
};
const uvA = vertexStage(pictureUV(A)), uvB = vertexStage(pictureUV(B)), uvC = vertexStage(pictureUV(C));
const cellA = vertexStage(ijA), cellB = vertexStage(ijB), cellC = vertexStage(ijC);
const wv = vertexStage(w);

material.positionNode = P;
```

*step 6: blend in the fragment stage*

```ts
const read = (map, cell, q) => map.sample(cell.add(clamp(q, 0.002, 0.998)).div(8));
const inside = (q) => step(0, q.x).mul(step(q.x, 1)).mul(step(0, q.y)).mul(step(q.y, 1));

const cA = read(albedoMap, cellA, uvA), cB = read(albedoMap, cellB, uvB), cC = read(albedoMap, cellC, uvC);
const aA = cA.a.mul(inside(uvA)).mul(wv.x);
const aB = cB.a.mul(inside(uvB)).mul(wv.y);
const aC = cC.a.mul(inside(uvC)).mul(wv.z);
const alpha = aA.add(aB).add(aC);
const rgb = cA.rgb.mul(aA).add(cB.rgb.mul(aB)).add(cC.rgb.mul(aC)).div(max(alpha, 0.0001));
material.colorNode = vec4(rgb, alpha);

// normals: same weights
const nOf = (cell, q) => read(normalMap, cell, q).rgb.mul(2).sub(1);
const n = normalize(nOf(cellA, uvA).mul(aA).add(nOf(cellB, uvB).mul(aB)).add(nOf(cellC, uvC).mul(aC)));
material.normalNode = normalize(cameraViewMatrix.mul(vec4(modelNormalMatrix.mul(n), 0)).xyz);
```

### 

*step 7: union of three outlines*

```ts
// (left, right) of this row in one picture; an empty row returns (1, 0) and drops out of min/max
const rowEdges = (ij) => {
	const k = int(ij.y).mul(8).add(int(ij.x)).mul(4);
	const qL = nibble(k, row), qR = nibble(k.add(2), row);
	const empty = qL.equal(uint(15)).and(qR.equal(uint(0)));
	return select(empty, vec2(1, 0), vec2(float(qL).div(32), float(qR).add(17).div(32)));
};
const eA = rowEdges(ijA), eB = rowEdges(ijB), eC = rowEdges(ijC);
const left = min(eA.x, min(eB.x, eC.x)).sub(1 / 32);
const rightEdge = max(eA.y, max(eB.y, eC.y)).add(1 / 32);
const x = select(left.greaterThan(rightEdge), float(0.5), clamp(mix(left, rightEdge, side), 0, 1));
```

![Views from 45 degrees and from above](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad39fd4bffbd025d895bd-db0f6c2b8e62874c5e04effd22489190687ae7bc217b552428fe36a358bb189d)

**

### 

![Mesh, impostor without depth, impostor with depth](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0c9ebfd4bffbd025d89617-71b66299537e9876a287625531823a2d5782267ff76d7c90b1077088dd59dc56)

******

`2R``2R``depth = (Z - R) / 2R``Z``h = 2R * (0.5 - depth)``k`

*step 8*

```
uv  = uv0 + off * (0.5 - depth)
off = (dot(v, r), dot(v, u)) / dot(v, f)
```

`uv0``f, r, u``v``uv0`

*step 8: depth parallax (replaces the lookups of step 6)*

```ts
// per fragment: the card point and the ray from it to the camera
const Pf = vertexStage(P);
const v = normalize(modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz.sub(Pf));

const pictureUV = ({ f, r, u }) => {
	const Pk = Pf.sub(v.mul(dot(Pf, f).div(max(dot(v, f), 0.05))));
	return vec2(dot(Pk, r), dot(Pk, u)).div(R.mul(2)).add(0.5);
};
const offset = ({ f, r, u }) => vec2(dot(v, r), dot(v, u)).div(max(dot(v, f), 0.05));

// read the depth at the plane lookup, move along the ray; the mip level comes from the
// unshifted coordinate, because the shift jumps at depth edges
const lookup = (pic, cell) => {
	const uv0 = pictureUV(pic);
	const gx = dFdx(uv0).div(8), gy = dFdy(uv0).div(8);
	const depth = read(normalMap, cell, uv0).grad(gx, gy).a;
	return { uv: uv0.add(offset(pic).mul(float(0.5).sub(depth))), gx, gy };
};
const a = lookup(A, cellA), b = lookup(B, cellB), c = lookup(C, cellC);

// the blend of step 6, at the shifted coordinates
const cA = read(albedoMap, cellA, a.uv).grad(a.gx, a.gy);   // same for B, C and the normals
const aA = cA.a.mul(inside(a.uv)).mul(wv.x);
```

- ****`d`
- ****`v``uv0``off``vertexStage``v``uv0``off`
- ****

|  |  |
| --- | --- |
| ** |  |
| `d` |  |
| ** |  |
|  |  |

`ImpostorStripsParallax`**

### 

`MeshStandardNodeMaterial`

*setup.ts*

```ts
import * as THREE from "three/webgpu";
import { texture } from "three/tsl";

const albedoTex = await new THREE.TextureLoader().loadAsync("impostor_albedo_alpha.webp");
const normalTex = await new THREE.TextureLoader().loadAsync("impostor_normal_depth.webp");
albedoTex.colorSpace = THREE.SRGBColorSpace;
normalTex.colorSpace = THREE.NoColorSpace;            // data, not color
for (const t of [albedoTex, normalTex]) t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;

const albedoMap = texture(albedoTex);
const normalMap = texture(normalTex);
const radius = data.radius;

const material = new THREE.MeshStandardNodeMaterial({ roughness: 1, alphaTest: 0.5 });
// ... nodes from steps 2 to 8 ...
material.positionNode = P;
material.colorNode = vec4(rgb, alpha);
material.normalNode = normalView;

const impostor = new THREE.Mesh(createStripGeometry(data.radius), material);
impostor.position.fromArray(data.center);             // the card is centered on the capture sphere
scene.add(impostor);
```

**`output = { positionNode, colorNode, normalNode }``uniforms.albedo``uniforms.normalDepth``uniforms.radius``LinearSRGBColorSpace``center`

**Full shader · ImpostorStrips (TSL material shader)**

*ImpostorStrips*

```ts
// Octahedral impostor with 3-frame blending and an 8-row cutout.
// Atlas: 8x8 hemi-octahedral frames (baked in Blender, Z-up), frame (i,j) at uv cell (i/8, j/8), j=0 at the bottom.
// Per frame: uint2 = (8 x minX, 8 x maxX), 4 bits each, step 1/32, maxX stored as q-17.
// Here each uint is split into two 16-bit halves: [minLo, minHi, maxLo, maxHi] per frame.
// Mesh: 8 strips x 4 verts; uv.x = side (0 left, 1 right; +2 = full-quad comparison mesh), uv.y = row*2 + top.
// Blending (Shaderbits): the 3 grid frames around the view direction, weights from the grid triangle,
// each frame sampled through a virtual projection of the camera-facing quad onto that frame's plane.
// Strips: union over the 3 frames of (row bounds widened by roll) ∩ (silhouette circle chord).
// Uniforms: albedo, normalDepth (texture), radius, cutout (0..1), blend (0 = nearest frame, 1 = 3-frame blend).
const {
	float, int, uint, vec2, vec3, vec4, uv, uniformArray,
	cameraPosition, modelWorldMatrixInverse, modelNormalMatrix, cameraViewMatrix,
	normalize, abs, max, min, clamp, round, floor, cross, dot, select, vertexStage, mix, step,
} = TSL;

const GRID = 8;
const G1 = GRID - 1;
const MARGIN = 1 / 32;
const BOUNDS = uniformArray([/* 256 numbers: "packed" split into 16-bit halves */], "float");
// per frame: radius of the circle around the frame center that holds every opaque pixel (frame-uv units)
const RADIUS = uniformArray([/* 64 numbers: "silhouette" */], "float");

const radius = float(uniforms.radius);
const cutout = float(uniforms.cutout);
const blendOn = float(uniforms.blend).greaterThan(0.5);
const albedo = uniforms.albedo as THREE.TextureNode;
const normalDepth = uniforms.normalDepth as THREE.TextureNode;
const Y = vec3(0, 1, 0);

// --- view direction in object space -> hemi-octahedral grid -------------------------------
const d3 = normalize(modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz);
// three (Y-up) -> Blender (Z-up): bx = x, by = -z, bz = y; below the horizon clamps to it
const db = vec3(d3.x, d3.z.negate(), max(d3.y, 0.0));
const p = db.xy.div(abs(db.x).add(abs(db.y)).add(db.z));
const grid = vec2(p.x.add(p.y), p.x.sub(p.y)).mul(0.5).add(0.5).mul(G1);

// 3 frames of the grid triangle containing the view, and their weights
const base = clamp(floor(grid), 0.0, float(G1 - 1));
const f = clamp(grid.sub(base), 0.0, 1.0);
const offB = select(f.x.greaterThan(f.y), vec2(1, 0), vec2(0, 1));
const nearest = clamp(round(grid), 0.0, float(G1));
const ijA = select(blendOn, base, nearest);
const ijB = select(blendOn, base.add(offB), nearest);
const ijC = select(blendOn, base.add(vec2(1, 1)), nearest);
const w = select(
	blendOn,
	vec3(float(1).sub(max(f.x, f.y)), abs(f.x.sub(f.y)), min(f.x, f.y)),
	vec3(1, 0, 0),
);

// frame direction (decode, Blender -> three) and the basis the frame was rendered with
const frameDir = (ij: THREE.Node<"vec2">): THREE.Node<"vec3"> => {
	const e = ij.div(G1).mul(2).sub(1);
	const fp = vec2(e.x.add(e.y).mul(0.5), e.x.sub(e.y).mul(0.5));
	const fb = normalize(vec3(fp.x, fp.y, float(1).sub(abs(fp.x)).sub(abs(fp.y))));
	return vec3(fb.x, fb.z, fb.y.negate());
};
const fA = frameDir(ijA), fB = frameDir(ijB), fC = frameDir(ijC);
const rA = normalize(cross(Y, fA)), rB = normalize(cross(Y, fB)), rC = normalize(cross(Y, fC));
const uA = cross(fA, rA), uB = cross(fB, rB), uC = cross(fC, rC);

// camera-facing quad basis (tiny x nudge keeps it defined straight from above)
const rightC = normalize(cross(Y, d3.add(vec3(0.0001, 0, 0))));
const upC = cross(d3, rightC);

// --- strip bounds: union over the 3 frames --------------------------------------------------
// uv.x >= 2 marks the full-quad comparison mesh (same 8 strips, never cut)
const noCut = step(1.5, uv().x);
const side = uv().x.sub(noCut.mul(2));
const rowF = floor(uv().y.mul(0.5));
const top = uv().y.sub(rowF.mul(2));
const ys = rowF.add(top).div(8);

// 4-bit value of row `row` from the packed uint at BOUNDS[base4], BOUNDS[base4 + 1]
const unpackRow = (base4: THREE.Node<"int">, row: THREE.Node<"float">): THREE.Node<"uint"> => {
	const lo = uint(BOUNDS.element(base4) as unknown as THREE.Node<"float">);
	const hi = uint(BOUNDS.element(base4.add(1)) as unknown as THREE.Node<"float">);
	return lo.bitOr(hi.shiftLeft(uint(16))).shiftRight(uint(row).mul(uint(4))).bitAnd(uint(15));
};
// (xMin, xMax) of one row of one frame; an empty row gives (1, 0), the neutral element of the union
const packedRow = (fi: THREE.Node<"int">, row: THREE.Node<"float">): THREE.Node<"vec2"> => {
	const qMin = unpackRow(fi, row);
	const qMax = unpackRow(fi.add(2), row);
	const empty = qMin.equal(uint(15)).and(qMax.equal(uint(0)));
	return select(empty, vec2(1, 0), vec2(float(qMin).div(32), float(qMax).add(17).div(32)));
};
const unite = (a: THREE.Node<"vec2">, b: THREE.Node<"vec2">): THREE.Node<"vec2"> => vec2(min(a.x, b.x), max(a.y, b.y));

// Roll = rotation of a frame's image around the view axis relative to the camera quad, measured in the
// camera plane (yaw between frames is not roll: the virtual projection only foreshortens it, which shrinks).
// Two bounds that are both conservative, intersected:
//  - rows: this row (plus its neighbours once there is any roll), widened by 0.5*sin(roll);
//    dropped beyond ~14 deg, where content can come from further rows;
//  - circle: chord of the circle that holds the frame's whole silhouette (RADIUS), valid for any roll.
const rowLo = rowF.div(8).sub(0.5);
const rowHi = rowF.add(1).div(8).sub(0.5);
const rowDist = max(float(0), max(rowLo, rowHi.negate())); // center -> nearest point of the row band
const rowBounds = (ij: THREE.Node<"vec2">, rk: THREE.Node<"vec3">): THREE.Node<"vec2"> => {
	const fid = int(ij.y).mul(GRID).add(int(ij.x));
	const fi = fid.mul(4);
	const rkC = normalize(rk.sub(d3.mul(dot(rk, d3))).add(rightC.mul(0.0001)));
	const sinRoll = TSL.sqrt(max(float(1).sub(dot(rkC, rightC).mul(dot(rkC, rightC))), 0.0));
	const own = packedRow(fi, rowF);
	const near = unite(own, unite(packedRow(fi, max(rowF.sub(1), 0.0)), packedRow(fi, min(rowF.add(1), 7.0))));
	const rowsSet = select(sinRoll.greaterThan(0.01), near, own);
	const grow = sinRoll.mul(0.5);
	const rowsWide = select(rowsSet.x.greaterThan(rowsSet.y), rowsSet, vec2(rowsSet.x.sub(grow), rowsSet.y.add(grow)));
	const rows = select(sinRoll.greaterThan(0.24), vec2(0, 1), rowsWide);
	const R = float(RADIUS.element(fid) as unknown as THREE.Node<"float">);
	const half = TSL.sqrt(max(R.mul(R).sub(rowDist.mul(rowDist)), 0.0));
	const circle = select(R.greaterThan(rowDist), vec2(float(0.5).sub(half), float(0.5).add(half)), vec2(1, 0));
	return vec2(max(rows.x, circle.x), min(rows.y, circle.y));
};
const bA = rowBounds(ijA, rA), bB = rowBounds(ijB, rB), bC = rowBounds(ijC, rC);
const uMin = min(bA.x, min(bB.x, bC.x)).sub(MARGIN);
const uMax = max(bA.y, max(bB.y, bC.y)).add(MARGIN);
const rowEmpty = uMin.greaterThan(uMax);
const xCut = select(rowEmpty, float(0.5), clamp(mix(uMin, uMax, side), 0.0, 1.0));
const xs = mix(side, xCut, cutout.mul(float(1).sub(noCut)));

const P = rightC.mul(xs.mul(2).sub(1).mul(radius)).add(upC.mul(ys.mul(2).sub(1).mul(radius)));

// --- virtual frame projection: where P lands in each frame's image ----------------------------
const frameUV = (fk: THREE.Node<"vec3">, rk: THREE.Node<"vec3">, uk: THREE.Node<"vec3">): THREE.Node<"vec2"> => {
	const t = dot(P, fk).div(max(dot(d3, fk), 0.05));
	const Pk = P.sub(d3.mul(t));
	return vec2(dot(Pk, rk), dot(Pk, uk)).div(radius.mul(2)).add(0.5);
};
const uvA = vertexStage(frameUV(fA, rA, uA));
const uvB = vertexStage(frameUV(fB, rB, uB));
const uvC = vertexStage(frameUV(fC, rC, uC));
const cellA = vertexStage(ijA), cellB = vertexStage(ijB), cellC = vertexStage(ijC);
const wv = vertexStage(w);

// --- fragment: sample 3 frames, blend ------------------------------------------------------
const inside = (q: THREE.Node<"vec2">): THREE.Node<"float"> =>
	step(0.0, q.x).mul(step(q.x, 1.0)).mul(step(0.0, q.y)).mul(step(q.y, 1.0));
const atlas = (cell: THREE.Node<"vec2">, q: THREE.Node<"vec2">): THREE.Node<"vec2"> =>
	cell.add(clamp(q, 0.002, 0.998)).div(GRID);

const cA = albedo.sample(atlas(cellA, uvA)), cB = albedo.sample(atlas(cellB, uvB)), cC = albedo.sample(atlas(cellC, uvC));
const aA = cA.a.mul(inside(uvA)).mul(wv.x);
const aB = cB.a.mul(inside(uvB)).mul(wv.y);
const aC = cC.a.mul(inside(uvC)).mul(wv.z);
const alpha = aA.add(aB).add(aC);
const inv = float(1).div(max(alpha, 0.0001));
const rgb = cA.rgb.mul(aA).add(cB.rgb.mul(aB)).add(cC.rgb.mul(aC)).mul(inv);

const nA = normalDepth.sample(atlas(cellA, uvA)).rgb.mul(2).sub(1);
const nB = normalDepth.sample(atlas(cellB, uvB)).rgb.mul(2).sub(1);
const nC = normalDepth.sample(atlas(cellC, uvC)).rgb.mul(2).sub(1);
const nObj = normalize(nA.mul(aA).add(nB.mul(aB)).add(nC.mul(aC)).add(vec3(0, 0.0001, 0)));
const nView = normalize(cameraViewMatrix.mul(vec4(modelNormalMatrix.mul(nObj), 0)).xyz);

output = {
	positionNode: P,
	colorNode: vec4(rgb, alpha),
	normalNode: nView,
};
```

**Full shader · ImpostorStripsParallax (TSL material shader)**

*ImpostorStripsParallax*

```ts
// Octahedral impostor with 3-frame blending, an 8-row cutout and depth parallax correction.
// Same as ImpostorStrips, except where each frame is sampled:
//  - the ray to each quad vertex comes from the camera position (dv), not the direction to the center (d3),
//    so the frame lookup follows the perspective of the real camera;
//  - the surface is not assumed to lie on the frame plane through the center: the baked depth
//    (normalDepth.a, 0.5 = that plane) moves the sample along that ray to where the surface really is,
//    so the 3 blended frames show the same point.
// Atlas: 8x8 hemi-octahedral frames (baked in Blender, Z-up), frame (i,j) at uv cell (i/8, j/8), j=0 at the bottom.
// Per frame: uint2 = (8 x minX, 8 x maxX), 4 bits each, step 1/32, maxX stored as q-17.
// Here each uint is split into two 16-bit halves: [minLo, minHi, maxLo, maxHi] per frame.
// Mesh: 8 strips x 4 verts; uv.x = side (0 left, 1 right; +2 = full-quad comparison mesh), uv.y = row*2 + top.
// Blending (Shaderbits): the 3 grid frames around the view direction, weights from the grid triangle,
// each frame sampled through a virtual projection of the camera-facing quad onto that frame's plane.
// Strips: union over the 3 frames of (row bounds widened by roll) ∩ (silhouette circle chord).
// Uniforms: albedo, normalDepth (texture, depth dilated into empty texels), radius, cutout (0..1),
// blend (0 = nearest frame, 1 = 3-frame blend).
const {
	float, int, uint, vec2, vec3, vec4, uv, uniformArray,
	cameraPosition, modelWorldMatrixInverse, modelNormalMatrix, cameraViewMatrix,
	normalize, abs, max, min, clamp, round, floor, cross, dot, select, vertexStage, mix, step, dFdx, dFdy,
} = TSL;

const GRID = 8;
const G1 = GRID - 1;
const MARGIN = 1 / 32;
const BOUNDS = uniformArray([/* 256 numbers: "packed" split into 16-bit halves */], "float");
// per frame: radius of the circle around the frame center that holds every opaque pixel (frame-uv units)
const RADIUS = uniformArray([/* 64 numbers: "silhouette" */], "float");

const radius = float(uniforms.radius);
const cutout = float(uniforms.cutout);
const blendOn = float(uniforms.blend).greaterThan(0.5);
const albedo = uniforms.albedo as THREE.TextureNode;
const normalDepth = uniforms.normalDepth as THREE.TextureNode;
const Y = vec3(0, 1, 0);

// --- view direction in object space -> hemi-octahedral grid -------------------------------
const d3 = normalize(modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz);
// three (Y-up) -> Blender (Z-up): bx = x, by = -z, bz = y; below the horizon clamps to it
const db = vec3(d3.x, d3.z.negate(), max(d3.y, 0.0));
const p = db.xy.div(abs(db.x).add(abs(db.y)).add(db.z));
const grid = vec2(p.x.add(p.y), p.x.sub(p.y)).mul(0.5).add(0.5).mul(G1);

// 3 frames of the grid triangle containing the view, and their weights
const base = clamp(floor(grid), 0.0, float(G1 - 1));
const f = clamp(grid.sub(base), 0.0, 1.0);
const offB = select(f.x.greaterThan(f.y), vec2(1, 0), vec2(0, 1));
const nearest = clamp(round(grid), 0.0, float(G1));
const ijA = select(blendOn, base, nearest);
const ijB = select(blendOn, base.add(offB), nearest);
const ijC = select(blendOn, base.add(vec2(1, 1)), nearest);
const w = select(
	blendOn,
	vec3(float(1).sub(max(f.x, f.y)), abs(f.x.sub(f.y)), min(f.x, f.y)),
	vec3(1, 0, 0),
);

// frame direction (decode, Blender -> three) and the basis the frame was rendered with
const frameDir = (ij: THREE.Node<"vec2">): THREE.Node<"vec3"> => {
	const e = ij.div(G1).mul(2).sub(1);
	const fp = vec2(e.x.add(e.y).mul(0.5), e.x.sub(e.y).mul(0.5));
	const fb = normalize(vec3(fp.x, fp.y, float(1).sub(abs(fp.x)).sub(abs(fp.y))));
	return vec3(fb.x, fb.z, fb.y.negate());
};
const fA = frameDir(ijA), fB = frameDir(ijB), fC = frameDir(ijC);
const rA = normalize(cross(Y, fA)), rB = normalize(cross(Y, fB)), rC = normalize(cross(Y, fC));
const uA = cross(fA, rA), uB = cross(fB, rB), uC = cross(fC, rC);

// camera-facing quad basis (tiny x nudge keeps it defined straight from above)
const rightC = normalize(cross(Y, d3.add(vec3(0.0001, 0, 0))));
const upC = cross(d3, rightC);

// --- strip bounds: union over the 3 frames --------------------------------------------------
// uv.x >= 2 marks the full-quad comparison mesh (same 8 strips, never cut)
const noCut = step(1.5, uv().x);
const side = uv().x.sub(noCut.mul(2));
const rowF = floor(uv().y.mul(0.5));
const top = uv().y.sub(rowF.mul(2));
const ys = rowF.add(top).div(8);

// 4-bit value of row `row` from the packed uint at BOUNDS[base4], BOUNDS[base4 + 1]
const unpackRow = (base4: THREE.Node<"int">, row: THREE.Node<"float">): THREE.Node<"uint"> => {
	const lo = uint(BOUNDS.element(base4) as unknown as THREE.Node<"float">);
	const hi = uint(BOUNDS.element(base4.add(1)) as unknown as THREE.Node<"float">);
	return lo.bitOr(hi.shiftLeft(uint(16))).shiftRight(uint(row).mul(uint(4))).bitAnd(uint(15));
};
// (xMin, xMax) of one row of one frame; an empty row gives (1, 0), the neutral element of the union
const packedRow = (fi: THREE.Node<"int">, row: THREE.Node<"float">): THREE.Node<"vec2"> => {
	const qMin = unpackRow(fi, row);
	const qMax = unpackRow(fi.add(2), row);
	const empty = qMin.equal(uint(15)).and(qMax.equal(uint(0)));
	return select(empty, vec2(1, 0), vec2(float(qMin).div(32), float(qMax).add(17).div(32)));
};
const unite = (a: THREE.Node<"vec2">, b: THREE.Node<"vec2">): THREE.Node<"vec2"> => vec2(min(a.x, b.x), max(a.y, b.y));

// Roll = rotation of a frame's image around the view axis relative to the camera quad, measured in the
// camera plane (yaw between frames is not roll: the virtual projection only foreshortens it, which shrinks).
// Two bounds that are both conservative, intersected:
//  - rows: this row (plus its neighbours once there is any roll), widened by 0.5*sin(roll);
//    dropped beyond ~14 deg, where content can come from further rows;
//  - circle: chord of the circle that holds the frame's whole silhouette (RADIUS), valid for any roll.
const rowLo = rowF.div(8).sub(0.5);
const rowHi = rowF.add(1).div(8).sub(0.5);
const rowDist = max(float(0), max(rowLo, rowHi.negate())); // center -> nearest point of the row band
const rowBounds = (ij: THREE.Node<"vec2">, rk: THREE.Node<"vec3">): THREE.Node<"vec2"> => {
	const fid = int(ij.y).mul(GRID).add(int(ij.x));
	const fi = fid.mul(4);
	const rkC = normalize(rk.sub(d3.mul(dot(rk, d3))).add(rightC.mul(0.0001)));
	const sinRoll = TSL.sqrt(max(float(1).sub(dot(rkC, rightC).mul(dot(rkC, rightC))), 0.0));
	const own = packedRow(fi, rowF);
	const near = unite(own, unite(packedRow(fi, max(rowF.sub(1), 0.0)), packedRow(fi, min(rowF.add(1), 7.0))));
	const rowsSet = select(sinRoll.greaterThan(0.01), near, own);
	const grow = sinRoll.mul(0.5);
	const rowsWide = select(rowsSet.x.greaterThan(rowsSet.y), rowsSet, vec2(rowsSet.x.sub(grow), rowsSet.y.add(grow)));
	const rows = select(sinRoll.greaterThan(0.24), vec2(0, 1), rowsWide);
	const R = float(RADIUS.element(fid) as unknown as THREE.Node<"float">);
	const half = TSL.sqrt(max(R.mul(R).sub(rowDist.mul(rowDist)), 0.0));
	const circle = select(R.greaterThan(rowDist), vec2(float(0.5).sub(half), float(0.5).add(half)), vec2(1, 0));
	return vec2(max(rows.x, circle.x), min(rows.y, circle.y));
};
const bA = rowBounds(ijA, rA), bB = rowBounds(ijB, rB), bC = rowBounds(ijC, rC);
const uMin = min(bA.x, min(bB.x, bC.x)).sub(MARGIN);
const uMax = max(bA.y, max(bB.y, bC.y)).add(MARGIN);
const rowEmpty = uMin.greaterThan(uMax);
const xCut = select(rowEmpty, float(0.5), clamp(mix(uMin, uMax, side), 0.0, 1.0));
const xs = mix(side, xCut, cutout.mul(float(1).sub(noCut)));

const P = rightC.mul(xs.mul(2).sub(1).mul(radius)).add(upC.mul(ys.mul(2).sub(1).mul(radius)));
// The quad point per fragment: P is linear over each triangle, so its varying is exact.
const Pf = vertexStage(P);
// From that point toward the camera (object space), per fragment. uv0 and the parallax offset depend on it
// non-linearly; computed per vertex and interpolated, they would not meet at the borders between strips of
// different widths (a step across the trunk).
const dv = normalize(modelWorldMatrixInverse.mul(vec4(cameraPosition, 1)).xyz.sub(Pf));

// --- virtual frame projection: where P lands in each frame's image ----------------------------
const frameUV = (fk: THREE.Node<"vec3">, rk: THREE.Node<"vec3">, uk: THREE.Node<"vec3">): THREE.Node<"vec2"> => {
	const t = dot(Pf, fk).div(max(dot(dv, fk), 0.05));
	const Pk = Pf.sub(dv.mul(t));
	return vec2(dot(Pk, rk), dot(Pk, uk)).div(radius.mul(2)).add(0.5);
};
const uvA = frameUV(fA, rA, uA);
const uvB = frameUV(fB, rB, uB);
const uvC = frameUV(fC, rC, uC);
const cellA = vertexStage(ijA), cellB = vertexStage(ijB), cellC = vertexStage(ijC);
const wv = vertexStage(w);

// --- depth parallax --------------------------------------------------------------------------
// A surface point at height h above frame k's plane (along fk) is hit by the view ray at
//   uv = uv0 + off_k * h / (2R),  off_k = (dv.rk, dv.uk) / (dv.fk)
// and the bake stores depth = 0.5 - h / (2R) (camera at 2R, ortho range 2R), so h / (2R) = 0.5 - depth.
// One step: depth is read at uv0 (the flat-plane guess), then the frame is sampled at the shifted uv.
// Empty texels hold the depth of the nearest surface (dilated in the bake), so the shift stays smooth there.
const parallaxOffset = (fk: THREE.Node<"vec3">, rk: THREE.Node<"vec3">, uk: THREE.Node<"vec3">): THREE.Node<"vec2"> =>
	vec2(dot(dv, rk), dot(dv, uk)).div(max(dot(dv, fk), 0.05));
const pxA = parallaxOffset(fA, rA, uA);
const pxB = parallaxOffset(fB, rB, uB);
const pxC = parallaxOffset(fC, rC, uC);

// --- fragment: sample 3 frames, blend ------------------------------------------------------
const inside = (q: THREE.Node<"vec2">): THREE.Node<"float"> =>
	step(0.0, q.x).mul(step(q.x, 1.0)).mul(step(0.0, q.y)).mul(step(q.y, 1.0));
const atlas = (cell: THREE.Node<"vec2">, q: THREE.Node<"vec2">): THREE.Node<"vec2"> =>
	cell.add(clamp(q, 0.002, 0.998)).div(GRID);

// Mip level from the unshifted uv: the shift jumps at depth edges and would pick a blurry mip there.
const gxA = dFdx(uvA).div(GRID), gyA = dFdy(uvA).div(GRID);
const gxB = dFdx(uvB).div(GRID), gyB = dFdy(uvB).div(GRID);
const gxC = dFdx(uvC).div(GRID), gyC = dFdy(uvC).div(GRID);

const shifted = (cell: THREE.Node<"vec2">, q0: THREE.Node<"vec2">, off: THREE.Node<"vec2">, gx: THREE.Node<"vec2">, gy: THREE.Node<"vec2">): THREE.Node<"vec2"> => {
	const depth = normalDepth.sample(atlas(cell, q0)).grad(gx, gy).a;
	return q0.add(off.mul(float(0.5).sub(depth)));
};
const qA = shifted(cellA, uvA, pxA, gxA, gyA);
const qB = shifted(cellB, uvB, pxB, gxB, gyB);
const qC = shifted(cellC, uvC, pxC, gxC, gyC);

const cA = albedo.sample(atlas(cellA, qA)).grad(gxA, gyA);
const cB = albedo.sample(atlas(cellB, qB)).grad(gxB, gyB);
const cC = albedo.sample(atlas(cellC, qC)).grad(gxC, gyC);
const aA = cA.a.mul(inside(qA)).mul(wv.x);
const aB = cB.a.mul(inside(qB)).mul(wv.y);
const aC = cC.a.mul(inside(qC)).mul(wv.z);
const alpha = aA.add(aB).add(aC);
const inv = float(1).div(max(alpha, 0.0001));
const rgb = cA.rgb.mul(aA).add(cB.rgb.mul(aB)).add(cC.rgb.mul(aC)).mul(inv);

const nA = normalDepth.sample(atlas(cellA, qA)).grad(gxA, gyA).rgb.mul(2).sub(1);
const nB = normalDepth.sample(atlas(cellB, qB)).grad(gxB, gyB).rgb.mul(2).sub(1);
const nC = normalDepth.sample(atlas(cellC, qC)).grad(gxC, gyC).rgb.mul(2).sub(1);
const nObj = normalize(nA.mul(aA).add(nB.mul(aB)).add(nC.mul(aC)).add(vec3(0, 0.0001, 0)));
const nView = normalize(cameraViewMatrix.mul(vec4(modelNormalMatrix.mul(nObj), 0)).xyz);

output = {
	positionNode: P,
	colorNode: vec4(rgb, alpha),
	normalNode: nView,
};
```

## 

`bake_impostor.py``CommonTree_1`

### 

*bake_impostor.py*

```python
corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
center = sum(corners, Vector()) / 8
radius = max((obj.matrix_world @ v.co - center).length for v in obj.data.vertices)
```

### 

`2R`

*bake_impostor.py*

```python
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2 * radius

def frame_dir(i, j):                          # same as frameDirection(), but z up
    ex, ey = i / (N - 1) * 2 - 1, j / (N - 1) * 2 - 1
    px, py = (ex + ey) * 0.5, (ex - ey) * 0.5
    return Vector((px, py, 1 - abs(px) - abs(py))).normalized()

def place_camera(d):
    right = Vector((0, 0, 1)).cross(d).normalized()
    up = d.cross(right)
    m = Matrix((right, up, d)).transposed().to_4x4()
    m.translation = center + d * radius * 2
    cam.matrix_world = m
```

### 

********

*bake_impostor.py*

```python
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = SIZE      # 256
layer.use_pass_diffuse_color = True
layer.use_pass_normal = True
layer.use_pass_z = True

out = ng.nodes.new("CompositorNodeOutputFile")
out.format.media_type = "IMAGE"
out.format.file_format = "OPEN_EXR"
for name, (socket, src) in {"albedo": ("RGBA", "Diffuse Color"), "normal": ("VECTOR", "Normal"),
                            "depth": ("FLOAT", "Depth"), "alpha": ("FLOAT", "Alpha")}.items():
    out.file_output_items.new(socket, name)
    ng.links.new(rl.outputs[src], out.inputs[name])

for j in range(N):
    for i in range(N):
        place_camera(frame_dir(i, j))
        out.file_name = f"f_{j}_{i}_"
        bpy.ops.render.render(write_still=False)
```

### 

- 
- 
- `(x, y, z) → (x, z, −y)`
- `(Z - R) / 2R`

*bake_impostor.py*

```python
rgb = np.where(A[..., None] > 1e-3, C / np.maximum(A[..., None], 1e-3), 0)   # un-premultiply
n = np.stack([Nrm[..., 0], Nrm[..., 2], -Nrm[..., 1]], -1)                    # z up -> y up
n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-4)

solid = A > 0.5
depth = fill_depth(depth, solid & (depth < 0.999))                            # for step 8
albedo_atlas[cell] = np.concatenate([to_srgb(dilate(rgb, solid)), A[..., None]], -1)
normal_atlas[cell] = np.concatenate([dilate(n * 0.5 + 0.5, solid), depth[..., None]], -1)
```

### 

*bake_impostor.py*

```python
for row in range(8):                                     # row 0 = bottom
    band = a[row * SIZE // 8:(row + 1) * SIZE // 8]
    cols = np.where((band > EDGE_ALPHA).any(0))[0]
    if len(cols) == 0:
        qmin, qmax = 15, 0                               # empty-row marker
    else:
        qmin = int(np.clip(np.floor(cols[0] / SIZE * 32), 0, 15))
        qmax = int(np.clip(np.ceil((cols[-1] + 1) / SIZE * 32), 17, 32)) - 17
        if qmin == 15 and qmax == 0:
            qmin = 14                                    # a real strip that looks like the marker
    packed_min |= qmin << (row * 4)
    packed_max |= qmax << (row * 4)
```

### 

`exact`

*terminal*

```bash
magick impostor_albedo_alpha.png -define webp:lossless=true -define webp:exact=true impostor_albedo_alpha.webp
magick impostor_normal_depth.png -define webp:lossless=true -define webp:exact=true impostor_normal_depth.webp
```

**Full script · bake_impostor.py (Blender 5)**

*bake_impostor.py*

```python
# Bake an 8x8 hemi-octahedral impostor from one mesh object (Blender 5.x).
# Run from the Scripting workspace with the model in the scene. Writes to OUT_DIR:
#   impostor_albedo_alpha.png   RGB albedo (sRGB, no lighting), A coverage
#   impostor_normal_depth.png   RGB world normal (three.js y-up, n*0.5+0.5), A depth (filled into empty texels)
#   impostor_data.json          grid, radius, center, packed strip bounds, silhouette radii
import json
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

OBJECT = "CommonTree_1"   # mesh to bake
N = 8                     # frames per side of the atlas (N x N views)
SIZE = 256                # pixels per frame
OUT_DIR = "/tmp/impostor"
EDGE_ALPHA = 0.3          # alpha that counts as "inside" for the strip bounds

scene = bpy.context.scene
obj = bpy.data.objects[OBJECT]
frames_dir = os.path.join(OUT_DIR, "frames")
os.makedirs(frames_dir, exist_ok=True)

# --- 1. capture sphere: same scale in every frame --------------------------------------------
corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
center = sum(corners, Vector()) / 8
radius = max((obj.matrix_world @ v.co - center).length for v in obj.data.vertices)

# --- 2. orthographic camera and the 64 view directions ---------------------------------------
cam = bpy.data.objects.get("ImpostorCam")
if cam is None:
    cam = bpy.data.objects.new("ImpostorCam", bpy.data.cameras.new("ImpostorCam"))
    scene.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2 * radius
cam.data.clip_start = 0.01
cam.data.clip_end = 4 * radius
scene.camera = cam


def frame_dir(i, j):
    """Hemi-octahedral decode of grid point (i, j) into a unit direction (Blender, z up)."""
    ex, ey = i / (N - 1) * 2 - 1, j / (N - 1) * 2 - 1
    px, py = (ex + ey) * 0.5, (ex - ey) * 0.5
    return Vector((px, py, 1 - abs(px) - abs(py))).normalized()


def place_camera(d):
    """Camera at center + 2R*d looking at the center; right = z x d, up = d x right."""
    right = Vector((0, 0, 1)).cross(d).normalized()
    up = d.cross(right)
    m = Matrix((right, up, d)).transposed().to_4x4()
    m.translation = center + d * radius * 2
    cam.matrix_world = m


# --- 3. render passes written by the compositor ----------------------------------------------
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 64
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = SIZE
scene.render.resolution_percentage = 100
layer = scene.view_layers[0]
layer.use_pass_diffuse_color = True   # base color without lighting
layer.use_pass_normal = True          # world-space normal
layer.use_pass_z = True               # camera depth

ng = bpy.data.node_groups.get("ImpostorBake") or bpy.data.node_groups.new("ImpostorBake", "CompositorNodeTree")
ng.nodes.clear()
for item in list(ng.interface.items_tree):
    ng.interface.remove(item)
rl = ng.nodes.new("CompositorNodeRLayers")
rl.scene = scene
out = ng.nodes.new("CompositorNodeOutputFile")
out.format.media_type = "IMAGE"
out.format.file_format = "OPEN_EXR"
out.format.color_depth = "32"
out.directory = frames_dir + "/"
for name, (socket, src) in {"albedo": ("RGBA", "Diffuse Color"), "normal": ("VECTOR", "Normal"),
                            "depth": ("FLOAT", "Depth"), "alpha": ("FLOAT", "Alpha")}.items():
    out.file_output_items.new(socket, name)
    ng.links.new(rl.outputs[src], out.inputs[name])
ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
ng.links.new(rl.outputs["Image"], ng.nodes.new("NodeGroupOutput").inputs[0])
scene.compositing_node_group = ng

# Only the baked mesh renders. Metals have no diffuse colour (the Diffuse Color pass is black for
# metallic = 1), so for the bake every Principled BSDF of the object is made dielectric; both are restored.
hidden = {o: o.hide_render for o in scene.objects if o.type == "MESH"}
for o in hidden:
    o.hide_render = o is not obj
metallic = []
for mat in {m for m in obj.data.materials if m and m.use_nodes}:
    for node in mat.node_tree.nodes:
        if node.type != "BSDF_PRINCIPLED":
            continue
        socket = node.inputs["Metallic"]
        metallic.append((mat, socket, [link.from_socket for link in socket.links], socket.default_value))
        for link in list(socket.links):
            mat.node_tree.links.remove(link)
        socket.default_value = 0.0

try:
    for j in range(N):
        for i in range(N):
            place_camera(frame_dir(i, j))
            out.file_name = f"f_{j}_{i}_"   # -> f_{j}_{i}_albedo.exr, ..._normal.exr, ...
            bpy.ops.render.render(write_still=False)
finally:
    for o, value in hidden.items():
        o.hide_render = value
    for mat, socket, sources, value in metallic:
        socket.default_value = value
        for src in sources:
            mat.node_tree.links.new(src, socket)


# --- 4. assemble the atlases -------------------------------------------------------------------
def load_exr(path):
    img = bpy.data.images.load(path, check_existing=False)
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(img.size[1], img.size[0], img.channels)   # row 0 = bottom
    bpy.data.images.remove(img)
    return px


def dilate(rgb, solid, iterations=16):
    """Push colors of solid texels into empty ones (no dark fringe under filtering)."""
    rgb, solid = rgb.copy(), solid.copy()
    for _ in range(iterations):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(solid.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            acc += np.roll(rgb * solid[..., None], (dy, dx), (0, 1))
            cnt += np.roll(solid.astype(np.float32), (dy, dx), (0, 1))
        grow = ~solid & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        solid |= grow
    return rgb


def fill_depth(depth, valid):
    """Spread the depth of valid texels into the rest of the frame, nearest first. The parallax step reads
    depth next to the outline; an empty texel must give the nearby surface, not the far end of the range."""
    depth, valid = depth.copy(), valid.copy()
    while valid.any() and not valid.all():
        acc = np.zeros_like(depth)
        cnt = np.zeros_like(depth)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):   # 4 neighbours, no wrap-around
            src = (slice(max(-dy, 0), depth.shape[0] - max(dy, 0)), slice(max(-dx, 0), depth.shape[1] - max(dx, 0)))
            dst = (slice(max(dy, 0), depth.shape[0] - max(-dy, 0)), slice(max(dx, 0), depth.shape[1] - max(-dx, 0)))
            acc[dst] += depth[src] * valid[src]
            cnt[dst] += valid[src]
        grow = ~valid & (cnt > 0)
        depth[grow] = acc[grow] / cnt[grow]
        valid |= grow
    return depth


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


W = N * SIZE
albedo_atlas = np.zeros((W, W, 4), np.float32)
normal_atlas = np.zeros((W, W, 4), np.float32)
alpha_atlas = np.zeros((W, W), np.float32)

for j in range(N):
    for i in range(N):
        f = os.path.join(frames_dir, f"f_{j}_{i}_")
        A = load_exr(f + "alpha.exr")[..., 0]
        C = load_exr(f + "albedo.exr")[..., :3]
        Nrm = load_exr(f + "normal.exr")[..., :3]
        Z = load_exr(f + "depth.exr")[..., 0]

        rgb = np.where(A[..., None] > 1e-3, C / np.maximum(A[..., None], 1e-3), 0)   # pass is premultiplied
        n = np.stack([Nrm[..., 0], Nrm[..., 2], -Nrm[..., 1]], -1)                    # z-up -> y-up
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-4)
        depth = np.clip(np.where(Z < 1e9, (Z - radius) / (2 * radius), 1.0), 0, 1)

        solid = A > 0.5
        cell = (slice(j * SIZE, (j + 1) * SIZE), slice(i * SIZE, (i + 1) * SIZE))
        albedo_atlas[cell] = np.concatenate([to_srgb(dilate(rgb, solid)), A[..., None]], -1)
        # soft edge texels can get the background Z: only solid texels with a real depth are kept
        depth = fill_depth(depth, solid & (depth < 0.999))
        normal_atlas[cell] = np.concatenate([dilate(n * 0.5 + 0.5, solid), depth[..., None]], -1)
        alpha_atlas[cell] = A


def save_png(name, rgba):
    img = bpy.data.images.new(name, W, W, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"   # values are already encoded
    img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
    img.filepath_raw = os.path.join(OUT_DIR, name + ".png")
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


save_png("impostor_albedo_alpha", albedo_atlas)
save_png("impostor_normal_depth", normal_atlas)

# --- 5. strip bounds (8 rows x 2 edges x 4 bits) and silhouette radius per frame ------------------
yy, xx = np.mgrid[0:SIZE, 0:SIZE]
dist_from_center = np.hypot((xx + 0.5) / SIZE - 0.5, (yy + 0.5) / SIZE - 0.5)
packed, silhouette = [], []
for j in range(N):
    for i in range(N):
        a = alpha_atlas[j * SIZE:(j + 1) * SIZE, i * SIZE:(i + 1) * SIZE]
        packed_min = packed_max = 0
        for row in range(8):                                     # row 0 = bottom of the frame
            band = a[row * SIZE // 8:(row + 1) * SIZE // 8]
            cols = np.where((band > EDGE_ALPHA).any(0))[0]
            if len(cols) == 0:
                qmin, qmax = 15, 0                               # empty-row marker
            else:
                qmin = int(np.clip(np.floor(cols[0] / SIZE * 32), 0, 15))                # left edge in [0, 15/32]
                qmax = int(np.clip(np.ceil((cols[-1] + 1) / SIZE * 32), 17, 32)) - 17    # right edge in [17/32, 1]
                if qmin == 15 and qmax == 0:
                    qmin = 14                                    # keep real strips distinct from the marker
            packed_min |= qmin << (row * 4)
            packed_max |= qmax << (row * 4)
        packed.append([packed_min, packed_max])
        inside = a > EDGE_ALPHA
        silhouette.append(float(np.ceil(dist_from_center[inside].max() * SIZE + 1) / SIZE) if inside.any() else 0.0)

data = {
    "grid": N,
    "radius": radius,
    "center": [center.x, center.z, -center.y],   # three.js coordinates (y up)
    "packed": packed,
    "silhouette": [round(r, 4) for r in silhouette],
}
with open(os.path.join(OUT_DIR, "impostor_data.json"), "w") as fh:
    json.dump(data, fh, separators=(",", ":"))
print("done:", OUT_DIR)
```

## 

### 

`discard`

|  |  |
| --- | --- |
|  |  |
|  |  |
|  |  |
|  |  |
|  |  |

![Strip area against camera elevation](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad5d1d4bffbd025d895c3-f555e09995658074b5ee783cc3e3957a21abfb163d7cfb3fed9ac12133170b7c)

**

### 

### 

`cross(up, dir)`

![Rotated picture against card rows](https://assets.kvyverse.com/6894c5d6369bac34bee32744/6b0ad5d1d4bffbd025d895c4-8688b38b06a97a6177724ab421791df657bf13f7de88991d9810a4400b7cbd64)

**

`sinRoll`

- `0.5 · sinRoll`
- `silhouette[k]`

*ImpostorStrips (excerpt)*

```ts
const rowBounds = (ij, rk) => {
	const fid = int(ij.y).mul(8).add(int(ij.x));
	const rkC = normalize(rk.sub(d3.mul(dot(rk, d3))).add(rightC.mul(0.0001)));   // picture x axis in the card plane
	const sinRoll = sqrt(max(float(1).sub(dot(rkC, rightC).mul(dot(rkC, rightC))), 0));
	const own = packedRow(fid.mul(4), rowF);
	const near = unite(own, unite(packedRow(fid.mul(4), max(rowF.sub(1), 0)), packedRow(fid.mul(4), min(rowF.add(1), 7))));
	const set = select(sinRoll.greaterThan(0.01), near, own);
	const grow = sinRoll.mul(0.5);
	const wide = select(set.x.greaterThan(set.y), set, vec2(set.x.sub(grow), set.y.add(grow)));
	const rows = select(sinRoll.greaterThan(0.24), vec2(0, 1), wide);
	const R = float(RADIUS.element(fid));
	const half = sqrt(max(R.mul(R).sub(rowDist.mul(rowDist)), 0));               // circle width at this row
	const circle = select(R.greaterThan(rowDist), vec2(float(0.5).sub(half), float(0.5).add(half)), vec2(1, 0));
	return vec2(max(rows.x, circle.x), min(rows.y, circle.y));                     // overlap of both bounds
};
```

### 

- 
- `uv0`
- 
- 
- 
- 

### 

- [](https://shaderbits.com/blog/octahedral-impostors)
- [](https://www.wolfire.com/blog/2010/10/Imposters/)
- [](https://github.com/MaxRoetzler/IMP)[](https://github.com/luezpz/URPIMP)
- [](https://quaternius.itch.io/stylized-nature-megakit)
- [](https://github.com/mrdoob/three.js/wiki/Three.js-Shading-Language)
