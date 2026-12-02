/**
 * Media members for post-game interviews: 15 reporters drawn like the
 * coach (front-view portraits with the same five mouth frames, so
 * coachFrame() makes them talk). Data only, so it works in tests.
 */
import meta from './reporters.json';
import { COACH_FRAMES } from '../coach/lines';

export type Reporter = { id: string; name: string; outlet: string; role: string };

export const REPORTERS: Reporter[] = meta.reporters;

/** The frame order of each reporter's strip: the coach's (closed, small, open, wide, blink). */
export const REPORTER_FRAMES = COACH_FRAMES;

export function reporterById(id: string): Reporter | undefined {
  return REPORTERS.find((r) => r.id === id);
}

/**
 * A different set of `n` reporters for each seed (a game id, say), for the
 * post-game press room: the same seed always gives the same faces.
 */
export function pickReporters(seed: number, n = 3): Reporter[] {
  const order = REPORTERS.map((r, i) => ({ r, k: Math.sin((i + 1) * 12.9898 + seed * 78.233) * 43758.5453 }))
    .map(({ r, k }) => ({ r, k: k - Math.floor(k) }))
    .sort((a, b) => a.k - b.k);
  return order.slice(0, Math.min(n, REPORTERS.length)).map(({ r }) => r);
}
