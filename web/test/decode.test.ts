import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { blendViews, decode, nearestView, stripRow, viewDir } from "../src/decode";
import { cardIndices, cardVertices } from "../src/card";

const sample = readFileSync(fileURLToPath(new URL("../../spec/samples/octim_gnome.glb", import.meta.url)));
const buffer = () => sample.buffer.slice(sample.byteOffset, sample.byteOffset + sample.byteLength) as ArrayBuffer;

describe("decode", () => {
  it("reads the demo sample", async () => {
    const imp = decode(buffer());
    expect(imp).toMatchObject({ version: 1, layout: "hemi", grid: 16, alphaCutoff: 0.5 });
    expect(imp.radius).toBeCloseTo(0.99463, 4);
    expect(imp.strips.length).toBe(512);
    expect(imp.silhouette.length).toBe(256);
    expect([imp.strips[496], imp.strips[497]]).toEqual([4292656059, 860116291]); // front view, regression pin
    const area = Array.from({ length: 256 }, (_, k) =>
      Array.from({ length: 8 }, (_, r) => stripRow(imp, k, r)).reduce((s, e) => s + (e ? e[1] - e[0] : 0), 0) / 8);
    expect(area.reduce((a, b) => a + b) / 256).toBeCloseTo(0.2565, 3); // python -m octim inspect
    expect(Math.min(...imp.silhouette)).toBeCloseTo(0.2422, 3);
    expect(imp.pageCells).toBe(16);
    expect(imp.albedo.length).toBe(1);
    expect(imp.albedo[0].type).toBe("image/webp");
    const webp = new Uint8Array(await imp.albedo[0].arrayBuffer());
    expect(String.fromCharCode(...webp.slice(8, 12))).toBe("WEBP");
  });

  it("marks empty rows", () => {
    const imp = decode(buffer());
    expect(stripRow(imp, 248, 0)).toEqual([0.34375, 0.625]); // front view: feet
    expect(Array.from({ length: 256 }, (_, k) => stripRow(imp, k, 0)).filter((e) => e === null).length).toBe(54);
  });

  it("finds the nearest view (spec test vectors)", () => {
    const vectors = JSON.parse(readFileSync(fileURLToPath(new URL("../../spec/samples/test_vectors.json", import.meta.url)), "utf8"));
    for (const v of vectors) {
      if (v.dir[1] < -0.999) continue; // full layout: the four corners all mean straight down
      expect(nearestView({ grid: v.grid, layout: v.layout } as any, v.dir)).toEqual(v.cell);
    }
  });

  it("maps views to directions and back, and blends with full weight on a view", () => {
    for (const layout of ["hemi", "full"]) {
      const imp = { grid: 8, layout } as any;
      for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) {
        // compare directions: full-layout border cells mirror each other (same direction, two cells)
        const d = viewDir(imp, i, j), same = (c: number[]) => viewDir(imp, c[0], c[1]).forEach((v, k) => expect(v).toBeCloseTo(d[k]));
        same(nearestView(imp, d));
        const { cells, weights } = blendViews(imp, d);
        expect(weights.reduce((a, b) => a + b)).toBeCloseTo(1);
        same(cells[weights.indexOf(Math.max(...weights))]);
      }
    }
  });

  it("rejects bad input", () => {
    expect(() => decode(new ArrayBuffer(8))).toThrow(/not a GLB/);
    const bytes = new Uint8Array(buffer());
    const at = Buffer.from(bytes).indexOf('"version":1'); // same length, patched in place
    bytes[at + 10] = "9".charCodeAt(0);
    expect(() => decode(bytes.buffer as ArrayBuffer)).toThrow(/newer/);
    bytes[at + 10] = "2".charCodeAt(0); // v2 without its depth atlas
    expect(() => decode(bytes.buffer as ArrayBuffer)).toThrow(/needs a depth atlas/);
  });
});

describe("card", () => {
  it("has 8 strips of 4 vertices and 16 triangles", () => {
    expect(cardVertices.length).toBe(64);
    expect(cardIndices.length).toBe(48);
    expect(Math.max(...cardVertices.filter((_, i) => i % 2 === 1))).toBe(15);
  });
});
