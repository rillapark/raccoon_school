// Raccoon characters, drawn from part grids and composed into 24x24 frames.
// Every agent shares the same poses; palette, headwear and outfit differ.

import { Canvas, mirror } from "./canvas.mjs";

export const FRAME = 24;

const BASE = {
  k: "#2a2135", // outline
  g: "#8e8a9e", // fur
  G: "#c7c3d6", // light fur (belly)
  d: "#4a4458", // dark fur (mask, tail rings, paws)
  w: "#f5f1e8", // white
  e: "#140f1c", // pupils / nose
  n: "#1c1524",
  p: "#fbfaf5", // paper
  P: "#a9a3b8", // paper lines
  s: "#6ec3ff", // sweat
  S: "#c8ecff",
  r: "#9a6a3c", // stamp handle
  y: "#f2c14e", // gold / sparks
  v: "#3fae7a", // visor green
  b: "#1f1a2a", // mortarboard
};

// ---- parts (positions are in frame pixels) ------------------------------------

const HEAD = [
  "..kk........kk..",
  ".kgdk......kdgk.",
  ".kggkkkkkkkkggk.",
  "kggggggggggggggk",
  "kgwwwggggggwwwgk",
  "kdddddwggwdddddk",
  "kddwedwggwdewddk",
  "kdddddggggdddddk",
  ".kgggwwwwwwgggk.",
  ".kggwwwnnwwwggk.",
  "..kkgwwwwwwgkk..",
  "....kkkkkkkk....",
];
const HEAD_AT = [4, 2];

/** Replacements for HEAD rows 5 and 6 (eyes). */
const EYES = {
  open: ["kdddddwggwdddddk", "kddwedwggwdewddk"],
  closed: ["kdddddwggwdddddk", "kddkkdwggwdkkddk"],
  up: ["kddwedwggwdewddk", "kdddddwggwdddddk"],
  worried: ["kdwwddwggwddwwdk", "kdwedwwggwwdewdk"],
};

const TAIL = [
  "...kk.",
  "..kddk",
  "..kggk",
  ".kddk.",
  ".kggk.",
  "kddk..",
  "kggk..",
  "kkk...",
];

const BODY = [
  ".kcqqqqqqck.",
  "kccqqqqqqcck",
  "kcccccccccck",
  "kcCGGGGGGCck",
  "kcCGGGGGGCck",
  "kcCGGGGGGCck",
  ".kkkkkkkkkk.",
];

const LEGS_STAND = [
  ".kggk..kggk.",
  ".kggk..kggk.",
  ".kddk..kddk.",
  ".kkkk..kkkk.",
];
const LEGS_STEP = [
  ".kggk..kggk.",
  ".kddk..kggk.",
  ".kkkk..kddk.",
  ".......kkkk.",
];

const ARM_L_DOWN = ["kg", "kg", "kg", "kd", "kk"];
const ARM_R_DOWN = mirror(ARM_L_DOWN);

const ARM_R_UP = [
  "..kk.",
  ".kddk",
  ".kggk",
  ".kggk",
  ".kggk",
  ".kggk",
  ".kggk",
  "kggk.",
  "kggk.",
  "kgk..",
  "kgk..",
  "kk...",
];
const ARM_L_UP = mirror(ARM_R_UP);

const ARM_CHIN = [
  "kkkk...",
  "kdddk..",
  ".kgggk.",
  "..kgggk",
  "...kggk",
  "....kgk",
  "....kkk",
];

const ARM_L_TYPE = ["k...", "kg..", "kgdd", "kkkk"];
const ARM_R_TYPE = mirror(ARM_L_TYPE);

const ARM_L_HOLD = ["kg", "kg", "kk"];
const ARM_R_HOLD = mirror(ARM_L_HOLD);
const PAW_L = ["kdd", "kkk"];
const PAW_R = mirror(PAW_L);

const PAPER = [
  "kkkkkkkk",
  "kppppppk",
  "kpPPPPpk",
  "kppppppk",
  "kpPPPPpk",
  "kppppppk",
  "kpPPPppk",
  "kppppppk",
  "kkkkkkkk",
];

const STAMP = [
  ".kkk.",
  ".krk.",
  ".krk.",
  "kkkkk",
  "kiiik",
  "kkkkk",
];

const SPARKS = ["y.....y", ".y...y."];
const SWEAT = [".s.", "sSs", "sss", ".s."];

// ---- per-agent looks ---------------------------------------------------------

const MORTARBOARD = [
  "kkkkkkkkkkkkkkkkkkkk",
  "kbbbbbbbbbbbbbbbbbbk",
  "kkkkkkkkkkkkkkkkkkyk",
  "....kbbbbbbbbbbk..y.",
  "....kkkkkkkkkkkk..y.",
];
const NEWSBOY_CAP = [
  "....kkkkkkkk......",
  "..kkccccccccckk...",
  ".kccccccccccccck..",
  "kkkkkkkkkkkkkkkkk.",
];
const GLASSES = ["aaaa....aaaa", "a..aaaaaa..a", "aaaa....aaaa"];
const HEADBAND = ["kaaaaaaaaaaaaaak", "................"];
const KNOT = ["aa", ".a"];
const VISOR = ["kvvvvvvvvvvvvvvvvk", ".kkkkkkkkkkkkkkkk."];

const SCARF = [
  "aaaaaaaaaa",
  "aaaaaaaaaa",
  ".......aa.",
  ".......aa.",
  ".......kk.",
];
const ROBE_FRONT = ["ccccyycccc", "ccccyycccc", "ccccyycccc"];
const SHIRT_TIE = ["wwaaww", "wwaaww", "wwaaww", "wwaaww", "wwaaww"];

/** Look of each agent: colors (c clothing, C shade, q collar, a accent) and overlays. */
export const LOOKS = {
  principal: {
    colors: { c: "#6d4bb3", C: "#4b3480", q: "#f2c14e", a: "#f2c14e" },
    head: [{ grid: MORTARBOARD, at: [2, 0] }],
    body: [{ grid: ROBE_FRONT, at: [7, 16] }],
  },
  job_analyst: {
    colors: { c: "#3d7bd9", C: "#2a5aa6", q: "#9fd0ff", a: "#9fd0ff" },
    head: [{ grid: NEWSBOY_CAP, at: [3, 1] }],
    body: [{ grid: SCARF, at: [7, 13] }],
  },
  researcher: {
    colors: { c: "#2f9e6a", C: "#1f7350", q: "#f5f1e8", a: "#f2c14e" },
    head: [{ grid: GLASSES, at: [6, 7] }],
    body: [],
  },
  planner: {
    colors: { c: "#e08a2e", C: "#b0661c", q: "#f5f1e8", a: "#ffe08a" },
    head: [{ grid: HEADBAND, at: [4, 5] }, { grid: KNOT, at: [20, 5] }],
    body: [],
  },
  reviewer: {
    colors: { c: "#3f3f52", C: "#2b2b3a", q: "#f5f1e8", a: "#d94141" },
    head: [{ grid: VISOR, at: [3, 4] }],
    body: [{ grid: SHIRT_TIE, at: [9, 14] }],
  },
  guest: {
    colors: { c: "#7a7f8c", C: "#5b606b", q: "#f5f1e8", a: "#f5f1e8" },
    head: [],
    body: [],
  },
};

// ---- frames ------------------------------------------------------------------

const PASS_INK = "#2fb36a";
const REJECT_INK = "#d94141";

/** Arm/prop layouts, drawn on top of the head. */
const ARMS = {
  down: [[ARM_L_DOWN, 4, 14], [ARM_R_DOWN, 18, 14]],
  chin: [[ARM_L_DOWN, 4, 14], [ARM_CHIN, 13, 10]],
  chinUp: [[ARM_L_DOWN, 4, 14], [ARM_CHIN, 13, 9]],
  type1: [[ARM_L_TYPE, 5, 12], [ARM_R_TYPE, 15, 13]],
  type2: [[ARM_L_TYPE, 5, 13], [ARM_R_TYPE, 15, 12]],
  carry: [[ARM_L_HOLD, 4, 14], [ARM_R_HOLD, 18, 14], [PAPER, 8, 13], [PAW_L, 6, 16], [PAW_R, 15, 16]],
  reach1: [[ARM_L_UP, 1, 3], [ARM_R_UP, 18, 4]],
  reach2: [[ARM_L_UP, 1, 4], [ARM_R_UP, 18, 3]],
  raise1: [[ARM_L_DOWN, 4, 14], [ARM_R_UP, 18, 3]],
  raise2: [[ARM_L_DOWN, 4, 14], [ARM_R_UP, 19, 3]],
  put1: [[ARM_L_UP, 1, 4], [ARM_R_UP, 18, 4], [PAPER, 8, 1]],
  put2: [[ARM_L_UP, 1, 3], [ARM_R_UP, 18, 3], [PAPER, 8, 0]],
  stamp1: [[ARM_L_DOWN, 4, 14], [ARM_R_UP, 18, 3], [STAMP, 18, 0]],
  stamp2: [[ARM_L_DOWN, 4, 14], [ARM_R_DOWN, 18, 14], [STAMP, 19, 9]],
  stamp3: [[ARM_L_DOWN, 4, 14], [ARM_R_DOWN, 18, 14], [STAMP, 19, 15], [SPARKS, 17, 21]],
  sweat1: [[ARM_L_DOWN, 4, 14], [ARM_R_DOWN, 18, 14], [SWEAT, 19, 3]],
  sweat2: [[ARM_L_DOWN, 4, 14], [ARM_R_DOWN, 18, 14], [SWEAT, 20, 5]],
};

const step = (n) => (n % 2 === 0 ? LEGS_STAND : n === 1 ? LEGS_STEP : mirror(LEGS_STEP));

/** Frame name -> spec. Order defines the column in the sheet. */
export const FRAMES = {
  stand: { eyes: "open", arms: "down" },
  sleep1: { eyes: "closed", arms: "down" },
  sleep2: { eyes: "closed", arms: "down", headDy: 1 },
  think1: { eyes: "up", arms: "chin" },
  think2: { eyes: "up", arms: "chinUp" },
  ...Object.fromEntries([0, 1, 2, 3].map((n) => [`walk${n + 1}`, { eyes: "open", arms: "down", legs: step(n) }])),
  ...Object.fromEntries([0, 1, 2, 3].map((n) => [`carry${n + 1}`, { eyes: "open", arms: "carry", legs: step(n) }])),
  type1: { eyes: "open", arms: "type1" },
  type2: { eyes: "open", arms: "type2" },
  reach1: { eyes: "up", arms: "reach1" },
  reach2: { eyes: "up", arms: "reach2" },
  ...Object.fromEntries([1, 2, 3].map((n) => [`stampPass${n}`, { eyes: "open", arms: `stamp${n}`, ink: PASS_INK }])),
  ...Object.fromEntries([1, 2, 3].map((n) => [`stampReject${n}`, { eyes: "open", arms: `stamp${n}`, ink: REJECT_INK }])),
  raise1: { eyes: "open", arms: "raise1" },
  raise2: { eyes: "open", arms: "raise2" },
  sweat1: { eyes: "worried", arms: "sweat1" },
  sweat2: { eyes: "worried", arms: "sweat2" },
  put1: { eyes: "up", arms: "put1" },
  put2: { eyes: "up", arms: "put2" },
};

/** Animations over frame names. `repeat: -1` loops until the next event. */
export const ANIMS = {
  rest: { frames: ["stand"], frameRate: 1, repeat: 0 },
  sleep: { frames: ["sleep1", "sleep2"], frameRate: 2, repeat: -1 },
  think: { frames: ["think1", "think2"], frameRate: 3, repeat: -1 },
  walk: { frames: ["walk1", "walk2", "walk3", "walk4"], frameRate: 8, repeat: -1 },
  carry: { frames: ["carry1", "carry2", "carry3", "carry4"], frameRate: 8, repeat: -1 },
  type: { frames: ["type1", "type2"], frameRate: 6, repeat: -1 },
  rummage: { frames: ["reach1", "reach2"], frameRate: 5, repeat: -1 },
  stampPass: { frames: ["stampPass1", "stampPass2", "stampPass3"], frameRate: 8, repeat: 0 },
  stampReject: { frames: ["stampReject1", "stampReject2", "stampReject3"], frameRate: 8, repeat: 0 },
  raise: { frames: ["raise1", "raise2"], frameRate: 3, repeat: -1 },
  sweat: { frames: ["sweat1", "sweat2"], frameRate: 3, repeat: -1 },
  put: { frames: ["put1", "put2"], frameRate: 4, repeat: 1 },
};

function head(eyes) {
  const rows = [...HEAD];
  [rows[5], rows[6]] = EYES[eyes];
  return rows;
}

export function composeFrame(spec, look) {
  const palette = { ...BASE, ...look.colors, i: spec.ink ?? "#d94141" };
  const c = new Canvas(FRAME, FRAME);
  const headDy = spec.headDy ?? 0;
  c.grid(TAIL, 17, 11, palette, "tail");
  c.grid(spec.legs ?? LEGS_STAND, 6, 20, palette, "legs");
  c.grid(BODY, 6, 13, palette, "body");
  look.body.forEach((o) => c.grid(o.grid, o.at[0], o.at[1], palette, "outfit"));
  c.grid(head(spec.eyes), HEAD_AT[0], HEAD_AT[1] + headDy, palette, "head");
  look.head.forEach((o) => c.grid(o.grid, o.at[0], o.at[1] + headDy, palette, "headwear"));
  ARMS[spec.arms].forEach(([grid, x, y]) => c.grid(grid, x, y, palette, `arms:${spec.arms}`));
  return c;
}

/** One row per agent, one column per frame. */
export function buildRaccoonSheet() {
  const agents = Object.keys(LOOKS);
  const frames = Object.keys(FRAMES);
  const sheet = new Canvas(frames.length * FRAME, agents.length * FRAME);
  agents.forEach((agent, row) => {
    frames.forEach((name, col) => sheet.blit(composeFrame(FRAMES[name], LOOKS[agent]), col * FRAME, row * FRAME));
  });
  return { sheet, agents, frames };
}
