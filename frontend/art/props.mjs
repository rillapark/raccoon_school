// Classroom tiles, furniture and effect sprites, drawn procedurally.

import { Canvas, rng } from "./canvas.mjs";

export const TILE = 16;
const K = "#2a2135";

// ---- floor and wall tiles ------------------------------------------------------

/** Tile indices used by the frontend tilemap (keep in sync with layout.ts). */
export const TILES = ["floorA", "floorB", "carpet", "wallBase", "wall", "window"];

function planks(c, ox, seed) {
  const r = rng(seed);
  c.rect(ox, 0, TILE, TILE, "#b07d4f");
  for (let row = 0; row < 4; row++) {
    const y = row * 4;
    c.rect(ox, y + 3, TILE, 1, "#8f6038"); // seam between planks
    const cut = (row * 7 + seed * 3) % TILE;
    c.rect(ox + cut, y, 1, 3, "#8f6038");
    for (let n = 0; n < 2; n++) c.set(ox + Math.floor(r() * TILE), y + 1 + Math.floor(r() * 2), "#c28c5c");
  }
}

function wall(c, ox, withBase) {
  c.rect(ox, 0, TILE, TILE, "#e6dcc8");
  for (let x = 0; x < TILE; x += 4) c.rect(ox + x, 0, 1, TILE, "#ddd1ba");
  if (withBase) {
    c.rect(ox, 12, TILE, 4, "#7a5533");
    c.rect(ox, 12, TILE, 1, K);
    c.rect(ox, 13, TILE, 1, "#9a6d45");
  }
}

export function buildTiles() {
  const c = new Canvas(TILE * TILES.length, TILE);
  planks(c, 0, 1);
  planks(c, TILE, 2);
  // carpet (office)
  c.rect(TILE * 2, 0, TILE, TILE, "#5a4b86");
  for (let y = 1; y < TILE; y += 4) for (let x = (y % 8) + 1; x < TILE; x += 8) c.set(TILE * 2 + x, y, "#7a69a8");
  wall(c, TILE * 3, true);
  wall(c, TILE * 4, false);
  // window
  wall(c, TILE * 5, false);
  c.rect(TILE * 5 + 2, 2, 12, 12, "#f5f1e8");
  c.rect(TILE * 5 + 3, 3, 10, 10, "#9fd3f0");
  c.rect(TILE * 5 + 7, 3, 2, 10, "#f5f1e8");
  c.rect(TILE * 5 + 3, 7, 10, 1, "#f5f1e8");
  c.set(TILE * 5 + 4, 4, "#e6f6ff");
  c.set(TILE * 5 + 5, 5, "#e6f6ff");
  c.frame(TILE * 5 + 2, 2, 12, 12, "#8f8a9e");
  return c;
}

// ---- furniture -----------------------------------------------------------------

/** 48x20: items on top, desktop, front panel, feet. */
export function buildDesk({ top = "#c08a55", light = "#d9a46c", panel = "#9a6a3c", trim = null } = {}, width = 48) {
  const c = new Canvas(width, 20);
  // items on the desk: a mug and a paper stack
  c.rect(8, 1, 4, 4, "#f5f1e8");
  c.frame(7, 0, 6, 5, K);
  c.set(13, 2, K);
  c.rect(width - 18, 2, 8, 3, "#fbfaf5");
  c.frame(width - 19, 1, 10, 4, K);
  c.rect(width - 18, 3, 6, 1, "#a9a3b8");
  // desktop
  c.rect(0, 5, width, 4, top);
  c.rect(1, 5, width - 2, 1, light);
  c.frame(0, 5, width, 4, K);
  // front panel
  c.rect(2, 9, width - 4, 9, panel);
  c.frame(2, 9, width - 4, 9, K);
  c.frame(6, 11, width - 12, 5, "#7d5430");
  if (trim) c.rect(6, 13, width - 12, 1, trim);
  // feet
  c.rect(3, 18, 3, 2, K);
  c.rect(width - 6, 18, 3, 2, K);
  return c;
}

export function buildBookshelf() {
  const c = new Canvas(32, 48);
  const r = rng(7);
  c.rect(0, 0, 32, 48, "#6b4423");
  c.frame(0, 0, 32, 48, K);
  const colors = ["#d94141", "#3d7bd9", "#2fb36a", "#f2c14e", "#8b5cf6", "#e08a2e", "#f5f1e8"];
  for (let shelf = 0; shelf < 4; shelf++) {
    const top = 2 + shelf * 11;
    c.rect(2, top, 28, 9, "#3b2414");
    let x = 3;
    while (x < 28) {
      const w = 2 + Math.floor(r() * 2);
      const h = 5 + Math.floor(r() * 4);
      const color = colors[Math.floor(r() * colors.length)];
      if (x + w > 29) break;
      c.rect(x, top + 9 - h, w, h, color);
      c.rect(x, top + 9 - h, 1, h, "#00000033");
      x += w + (r() < 0.2 ? 1 : 0);
    }
    c.rect(1, top + 9, 30, 2, "#8b5a2b");
    c.rect(1, top + 9, 30, 1, "#a8743f");
  }
  return c;
}

/** Two frames side by side: closed, open. */
export function buildLocker() {
  const c = new Canvas(64, 48);
  for (const [ox, open] of [[0, false], [32, true]]) {
    c.rect(ox + 1, 0, 30, 48, "#6b8fb3");
    c.frame(ox + 1, 0, 30, 48, K);
    if (open) {
      c.rect(ox + 4, 3, 24, 42, "#22303f");
      c.rect(ox + 4, 16, 24, 2, "#4f6b88");
      c.rect(ox + 8, 34, 12, 9, "#fbfaf5"); // notes inside
      c.frame(ox + 8, 34, 12, 9, K);
      c.rect(ox + 1, 3, 4, 42, "#86a9cc"); // door swung open (edge-on)
      c.frame(ox + 1, 3, 4, 42, K);
    } else {
      c.frame(ox + 3, 3, 26, 42, "#4f6b88");
      for (let i = 0; i < 3; i++) c.rect(ox + 9, 7 + i * 3, 14, 1, "#2a3a4c");
      c.rect(ox + 24, 22, 2, 6, "#d9dde5"); // handle
      c.frame(ox + 23, 21, 4, 8, K);
      c.rect(ox + 8, 30, 5, 4, "#ff8fb1"); // heart sticker
      c.set(ox + 8, 30, "#6b8fb3");
      c.set(ox + 12, 30, "#6b8fb3");
      c.set(ox + 10, 30, "#6b8fb3");
      c.rect(ox + 9, 34, 3, 1, "#ff8fb1");
    }
  }
  return c;
}

export function buildBlackboard() {
  const c = new Canvas(176, 48);
  c.rect(0, 0, 176, 44, "#8b5a2b");
  c.frame(0, 0, 176, 44, K);
  c.rect(4, 4, 168, 36, "#2f5d46");
  c.frame(4, 4, 168, 36, "#1f3f2f");
  const r = rng(11);
  for (let i = 0; i < 40; i++) c.set(5 + Math.floor(r() * 166), 5 + Math.floor(r() * 34), "#3b6e55");
  // chalk tray with chalk
  c.rect(10, 44, 156, 3, "#6b4423");
  c.frame(10, 44, 156, 3, K);
  c.rect(130, 43, 6, 1, "#f5f1e8");
  c.rect(140, 43, 4, 1, "#ffe08a");
  return c;
}

// ---- effects (16x16 frames) ----------------------------------------------------

export const FX = ["zzz1", "zzz2", "stampPass", "stampReject"];

function letterZ(c, x, y, size, color) {
  c.rect(x, y, size, 1, color);
  c.rect(x, y + size - 1, size, 1, color);
  for (let i = 1; i < size - 1; i++) c.set(x + size - 1 - i, y + i, color);
}

function ring(c, ox, color) {
  for (let y = 0; y < 16; y++) {
    for (let x = 0; x < 16; x++) {
      const d = Math.hypot(x - 7.5, y - 7.5);
      if (d > 5.6 && d < 7.6) c.set(ox + x, y, color);
    }
  }
}

export function buildFx() {
  const c = new Canvas(16 * FX.length, 16);
  letterZ(c, 8, 1, 6, "#e6f6ff");
  letterZ(c, 3, 9, 4, "#9fd3f0");
  letterZ(c, 16 + 9, 0, 6, "#9fd3f0");
  letterZ(c, 16 + 4, 8, 4, "#e6f6ff");
  // pass: green ring + check
  const G = "#2fb36a";
  ring(c, 32, G);
  for (const [x, y] of [[4, 8], [5, 9], [6, 10], [7, 9], [8, 8], [9, 7], [10, 6], [11, 5]]) {
    c.rect(32 + x, y, 1, 2, G);
  }
  // reject: red ring + X
  const R = "#d94141";
  ring(c, 48, R);
  for (let i = 0; i < 6; i++) {
    c.rect(48 + 5 + i, 5 + i, 1, 1, R);
    c.rect(48 + 6 + i, 5 + i, 1, 1, R);
    c.rect(48 + 10 - i, 5 + i, 1, 1, R);
    c.rect(48 + 11 - i, 5 + i, 1, 1, R);
  }
  return c;
}
