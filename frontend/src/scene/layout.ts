// Classroom layout (docs/SPEC.md §10). Art is drawn at 1/2 size and shown at
// SCALE x, so one tile is 32 screen px. The canvas is 30 x 19 tiles.

import sprites from "../generated/sprites.json";

export const SCALE = 2;
export const CELL = sprites.tileSize * SCALE; // 32
export const COLS = 30;
export const ROWS = 19;
export const WIDTH = COLS * CELL; // 960
export const HEIGHT = ROWS * CELL; // 608

export interface Point {
  x: number;
  y: number;
}

/** Where each character stands at its desk (feet position). */
export const DESKS: Record<string, Point> = {
  principal: { x: 128, y: 216 },
  job_analyst: { x: 208, y: 368 },
  researcher: { x: 464, y: 368 },
  planner: { x: 704, y: 368 },
  reviewer: { x: 464, y: 528 },
};

/** The desk's bottom edge sits this far below the character's feet, hiding its legs. */
export const DESK_DROP = 24;

export const FURNITURE = {
  blackboard: { x: WIDTH / 2, y: 0 }, // top-center
  bookshelves: [{ x: 848, y: 200 }, { x: 912, y: 200 }], // bottom-center
  lockers: [{ x: 848, y: 500 }, { x: 912, y: 500 }], // bottom-center; [0] is 릴라씨's
};

/** Spots characters walk to. */
export const SPOTS = {
  bookshelf: { x: 880, y: 244 },
  blackboard: { x: WIDTH / 2, y: 172 },
  locker: { x: 848, y: 540 },
} satisfies Record<string, Point>;

export const LABELS = [
  { x: 10, y: 102, text: "교무실" },
  { x: 818, y: 206, text: "도서관" },
  { x: 800, y: 384, text: "릴라씨 사물함" },
];

const T = Object.fromEntries(sprites.tiles.map((name, i) => [name, i])) as Record<string, number>;

/** Tile indices for the floor/wall layer. */
export function buildFloor(): number[][] {
  const windows = new Set([2, 5, 24, 27]);
  return Array.from({ length: ROWS }, (_, row) =>
    Array.from({ length: COLS }, (_, col) => {
      if (row === 0) return T.wall;
      if (row === 1) return windows.has(col) ? T.window : T.wall;
      if (row === 2) return T.wallBase;
      if (col <= 7 && row <= 8) return T.carpet; // 교무실
      return row % 2 === 0 ? T.floorA : T.floorB;
    }),
  );
}

/** Fallback spots for agents added later without a desk in this layout. */
export function deskFor(agentId: string, index: number): Point {
  return DESKS[agentId] ?? { x: 96 + index * 96, y: 592 };
}

/** Stand beside someone's desk on the side you come from, clear of them. */
export function besides(p: Point, from: Point): Point {
  return { x: p.x + (from.x < p.x ? -72 : 72), y: p.y + 4 };
}
