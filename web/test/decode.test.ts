import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { decode, nearestView, stripRow } from "../src/decode";
import { cardIndices, cardVertices } from "../src/card";

const sample = readFileSync(fileURLToPath(new URL("../../spec/samples/tree.glb", import.meta.url)));
const buffer = () => sample.buffer.slice(sample.byteOffset, sample.byteOffset + sample.byteLength) as ArrayBuffer;

describe("decode", () => {
  it("reads the spec sample", async () => {
    const imp = decode(buffer());
    expect(imp).toMatchObject({ version: 1, layout: "hemi", grid: 8, alphaCutoff: 0.5 });
    expect(imp.radius).toBeCloseTo(1.89819, 4);
    expect(imp.strips.length).toBe(128);
    expect(imp.silhouette.length).toBe(64);
    // same words as the Python reference decoder (python -m octim inspect)
    expect([imp.strips[112], imp.strips[113]]).toEqual([4203252975, 125264384]);
    const area = Array.from({ length: 64 }, (_, k) =>
      Array.from({ length: 8 }, (_, r) => stripRow(imp, k, r)).reduce((s, e) => s + (e ? e[1] - e[0] : 0), 0) / 8);
    expect(area.reduce((a, b) => a + b) / 64).toBeCloseTo(0.2707, 3);
    expect(Math.min(...imp.silhouette)).toBeCloseTo(0.2812, 3);
    expect(imp.albedo.type).toBe("image/png");
    const png = new Uint8Array(await imp.albedo.arrayBuffer());
    expect(Array.from(png.slice(1, 4))).toEqual([0x50, 0x4e, 0x47]);
  });

  it("marks empty rows", () => {
    const imp = decode(buffer());
    expect(stripRow(imp, 56, 0)).toBeNull(); // front view: bottom row of the capture sphere is empty
    const trunk = stripRow(imp, 56, 1)!;
    expect(trunk[0]).toBeLessThanOrEqual(0.5);
    expect(trunk[1]).toBeGreaterThanOrEqual(17 / 32);
  });

  it("finds the nearest view (spec test vectors)", () => {
    const vectors = JSON.parse(readFileSync(fileURLToPath(new URL("../../spec/samples/test_vectors.json", import.meta.url)), "utf8"));
    for (const v of vectors) {
      if (v.dir[1] < -0.999) continue; // full layout: the four corners all mean straight down
      expect(nearestView({ grid: v.grid, layout: v.layout } as any, v.dir)).toEqual(v.cell);
    }
  });

  it("rejects bad input", () => {
    expect(() => decode(new ArrayBuffer(8))).toThrow(/not a GLB/);
    const bytes = new Uint8Array(buffer());
    const at = Buffer.from(bytes).indexOf('"version":1'); // same length, patched in place
    bytes[at + 10] = "9".charCodeAt(0);
    expect(() => decode(bytes.buffer as ArrayBuffer)).toThrow(/newer/);
  });
});

describe("card", () => {
  it("has 8 strips of 4 vertices and 16 triangles", () => {
    expect(cardVertices.length).toBe(64);
    expect(cardIndices.length).toBe(48);
    expect(Math.max(...cardVertices.filter((_, i) => i % 2 === 1))).toBe(15);
  });
});
