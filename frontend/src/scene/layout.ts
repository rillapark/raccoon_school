// Classroom layout (docs/SPEC.md §10). Pixel coordinates on a 960x600 canvas.

export const WIDTH = 960;
export const HEIGHT = 600;

export interface Point {
  x: number;
  y: number;
}

export interface Area extends Point {
  w: number;
  h: number;
  label: string;
  color: number;
}

export const AREAS = {
  office: { x: 20, y: 20, w: 240, h: 170, label: "교무실", color: 0x3b3355 },
  blackboard: { x: 300, y: 20, w: 400, h: 120, label: "진행판", color: 0x1f3b2d },
  library: { x: 780, y: 20, w: 160, h: 230, label: "도서관", color: 0x4a3426 },
  locker: { x: 800, y: 420, w: 140, h: 160, label: "릴라씨 사물함", color: 0x36506b },
} satisfies Record<string, Area>;

/** Where each character stands at its desk. */
export const DESKS: Record<string, Point> = {
  principal: { x: 140, y: 120 },
  job_analyst: { x: 180, y: 320 },
  researcher: { x: 400, y: 320 },
  planner: { x: 620, y: 320 },
  reviewer: { x: 400, y: 480 },
};

/** Desk furniture is drawn just below the standing spot. */
export const DESK_SIZE = { w: 110, h: 34, offsetY: 44 };

/** Spots characters walk to. */
export const SPOTS = {
  bookshelf: { x: 750, y: 140 },
  blackboard: { x: 500, y: 185 },
  locker: { x: 765, y: 500 },
} satisfies Record<string, Point>;

export const AGENT_COLORS: Record<string, number> = {
  principal: 0x8b5cf6,
  job_analyst: 0x3b82f6,
  researcher: 0x10b981,
  planner: 0xf59e0b,
  reviewer: 0xef4444,
};

/** Fallback spots for agents added later without a desk in this layout. */
export function deskFor(agentId: string, index: number): Point {
  return DESKS[agentId] ?? { x: 120 + index * 110, y: 560 };
}

/** Stand next to someone's desk, clear of their name tag. */
export function besides(p: Point): Point {
  return { x: p.x + 84, y: p.y };
}
