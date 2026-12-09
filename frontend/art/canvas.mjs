// Tiny RGBA canvas used to author pixel art in code (no external assets).

export function parseHex(hex) {
  const h = hex.replace("#", "");
  const n = parseInt(h.slice(0, 6), 16);
  const a = h.length === 8 ? parseInt(h.slice(6, 8), 16) : 255;
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255, a];
}

export class Canvas {
  constructor(width, height) {
    this.width = width;
    this.height = height;
    this.data = new Uint8Array(width * height * 4);
  }

  set(x, y, hex) {
    if (hex == null || x < 0 || y < 0 || x >= this.width || y >= this.height) return;
    const [r, g, b, a] = parseHex(hex);
    const i = (y * this.width + x) * 4;
    this.data.set([r, g, b, a], i);
  }

  rect(x, y, w, h, hex) {
    for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) this.set(xx, yy, hex);
  }

  /** Outline of a rectangle, 1px. */
  frame(x, y, w, h, hex) {
    this.rect(x, y, w, 1, hex);
    this.rect(x, y + h - 1, w, 1, hex);
    this.rect(x, y, 1, h, hex);
    this.rect(x + w - 1, y, 1, h, hex);
  }

  /** Draw a character grid; '.' is transparent, other chars index `palette`. */
  grid(rows, x, y, palette, name = "grid") {
    checkGrid(rows, name);
    rows.forEach((row, dy) => {
      [...row].forEach((ch, dx) => {
        if (ch === "." || ch === " ") return;
        const color = palette[ch];
        if (color === undefined) throw new Error(`${name}: no color for '${ch}'`);
        this.set(x + dx, y + dy, color);
      });
    });
  }

  /** Copy another canvas into this one at (dx, dy). */
  blit(src, dx, dy) {
    for (let y = 0; y < src.height; y++) {
      for (let x = 0; x < src.width; x++) {
        const i = (y * src.width + x) * 4;
        if (src.data[i + 3] === 0) continue;
        const tx = dx + x, ty = dy + y;
        if (tx < 0 || ty < 0 || tx >= this.width || ty >= this.height) continue;
        this.data.set(src.data.subarray(i, i + 4), (ty * this.width + tx) * 4);
      }
    }
  }
}

export function checkGrid(rows, name) {
  const width = rows[0]?.length ?? 0;
  rows.forEach((row, i) => {
    if (row.length !== width) throw new Error(`${name}: row ${i} has ${row.length} cols, expected ${width}`);
  });
}

export const mirror = (rows) => rows.map((r) => [...r].reverse().join(""));

/** Deterministic pseudo-random numbers so generated art never changes by itself. */
export function rng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 2 ** 32;
  };
}
