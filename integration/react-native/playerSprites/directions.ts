/**
 * 8-way facings for the 360 sprites. Movement and dribbling are drawn from
 * every side; everything else is side-on. Screen terms: E is to the right,
 * S is down the screen (toward the camera: you see the front), N is up the
 * screen (away from the camera: you see the back).
 */
import raw from './spriteData.json';
import type { AnimName, SpriteData } from './types';

const ANIMS = (raw as unknown as SpriteData).anims as Record<string, { frameCount: number }>;

export type Facing8 = 'E' | 'SE' | 'S' | 'SW' | 'W' | 'NW' | 'N' | 'NE';
/** Clockwise on screen, starting at E (right). */
export const FACINGS: Facing8[] = ['E', 'SE', 'S', 'SW', 'W', 'NW', 'N', 'NE'];
/** Facings stored as mirror images of another. */
export const MIRRORED: Partial<Record<Facing8, Facing8>> = { W: 'E', SW: 'SE', NW: 'NE' };

/** The facing for a screen velocity (vy > 0 is down the screen). */
export function facing8(vx: number, vy: number): Facing8 {
  const a = Math.atan2(vy, vx);
  return FACINGS[((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8];
}

/** One 45-degree step from cur toward target, the short way round (cur if already there). */
/** The facing for a no-look pass toward `passDir`: he looks the other way and slings it behind him. */
export function noLookFacing(passDir: Facing8): Facing8 {
  return FACINGS[(FACINGS.indexOf(passDir) + 4) % 8];
}

export function stepToward(cur: Facing8, target: Facing8): Facing8 {
  const i = FACINGS.indexOf(cur);
  const j = FACINGS.indexOf(target);
  if (i === j) return cur;
  const d = (j - i + 8) % 8;
  return FACINGS[(i + (d <= 4 ? 1 : 7)) % 8];
}

/** Is the facing on the left half (it is drawn mirrored, or straight W)? */
export function facesLeft(dir: Facing8): boolean {
  return dir === 'W' || dir === 'SW' || dir === 'NW';
}

/** Does this animation have the extra facings in the sprite data? */
export function hasFacings(anim: string): boolean {
  return `${anim}@S` in ANIMS;
}

/**
 * Every animation now has its own facings; this is only a fallback for
 * sprite data built before that. Signature variants share their classic version's facings: run styles use
 * run, dribble styles use the classic dribble, crossover variants the classic
 * crossover, idle variants idle. Returns null when there is no such version.
 */
export function classicFor(anim: string): string | null {
  if (/^run_(upright|power|bounce|glide|loose)$/.test(anim)) return 'run';
  let m = anim.match(/^dribble(_run)?_(low|high|rhythm|protect)(_far)?$/);
  if (m) return `dribble${m[1] ?? ''}${m[3] ?? ''}`;
  m = anim.match(/^crossover_(quick|wide|double|hesi)_(up|down)$/);
  if (m) return `crossover_${m[2]}`;
  if (anim === 'idle_hips' || anim === 'idle_knees') return 'idle';
  return null;
}

/**
 * Which stored frames to draw for an animation at a facing, and whether to
 * mirror them. Side-only animations face whichever way the facing leans
 * (straight N or S keep `sideFlip`, the side the player last faced).
 */
export function spriteAnim(anim: AnimName, dir: Facing8, sideFlip = false): { anim: AnimName; flip: boolean } {
  const side = (): { anim: AnimName; flip: boolean } => ({
    anim, flip: dir === 'N' || dir === 'S' ? sideFlip : facesLeft(dir),
  });
  if (dir === 'E' || dir === 'W') return { anim, flip: dir === 'W' };
  const base = hasFacings(anim) ? anim : classicFor(anim);
  if (!base || !hasFacings(base)) return side();
  const drawn = MIRRORED[dir] ?? dir;
  const name = drawn === 'E' ? base : `${base}@${drawn}`;
  if (!(name in ANIMS)) {
    // celebrations and moods are drawn E and S only: S toward the camera, side-on otherwise
    return dir === 'S' || dir === 'SE' || dir === 'SW' ? { anim: `${base}@S` as AnimName, flip: false } : side();
  }
  return { anim: name as AnimName, flip: dir in MIRRORED };
}
