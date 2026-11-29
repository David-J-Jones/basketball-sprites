import type { AnimName, CrossoverStyle, DribbleStyle, ShotAnim, ShotStyle } from './types';

/** Which hand has the ball, in screen terms (see README "Directions"). */
export type BallHand = 'near' | 'far';

/**
 * Dribble moves that switch hands. `_up` goes near -> far, `_down` far -> near.
 * The crossover_<style> ids are the crossover variants (see CROSSOVER_STYLES).
 */
export type HandSwitchMove =
  | 'crossover' | 'crossover_quick' | 'crossover_wide' | 'crossover_double' | 'crossover_hesi'
  | 'behind_back' | 'between_legs';

/** Every hand-switch move, in the order a selection screen would list them. */
export const HAND_SWITCH_MOVES: HandSwitchMove[] = [
  'crossover', 'crossover_quick', 'crossover_wide', 'crossover_double', 'crossover_hesi', 'behind_back', 'between_legs',
];

/** The crossover styles, each with its hand-switch move id. */
export const CROSSOVER_STYLES: Record<CrossoverStyle, HandSwitchMove> = {
  classic: 'crossover',
  quick: 'crossover_quick',
  wide: 'crossover_wide',
  double: 'crossover_double',
  hesi: 'crossover_hesi',
};

/**
 * The hand-switch move to play when a ball handler changes direction on
 * screen. dy < 0: cutting up the screen (away from the camera). dy > 0:
 * cutting down toward the camera. Holds whether or not the sprite is flipped.
 */
export function handSwitch(move: HandSwitchMove, dy: number): AnimName {
  return `${move}_${dy < 0 ? 'up' : 'down'}` as AnimName;
}

/** The crossover for a direction change, in a crossover style (default: the classic one). */
export function crossoverFor(dy: number, style: CrossoverStyle = 'classic'): AnimName {
  return handSwitch(CROSSOVER_STYLES[style], dy);
}

const HAND_SWITCH_RE = new RegExp(`^(${HAND_SWITCH_MOVES.join('|')})_(up|down)$`);

/** The hand holding the ball after a hand-switch move or a won steal (null for any other animation). */
export function handAfter(anim: AnimName): BallHand | null {
  if (anim === 'steal_success') return 'near';           // he comes out of it dribbling with the near hand
  if (/^move_cross_(up|down)$/.test(anim)) return anim.endsWith('_up') ? 'far' : 'near';
  if (/^move_(double_cross|hesi_burst|stepback)(_far)?$/.test(anim)) return anim.endsWith('_far') ? 'far' : 'near';
  if (!HAND_SWITCH_RE.test(anim)) return null;
  return anim.endsWith('_up') ? 'far' : 'near';
}

/**
 * Dribble-button moves: over-the-top versions with a yellow slash behind
 * the ball and a take-off trail (after-images, speed lines, dust).
 * - cross: a wide, low crossover into the other hand, then explode forward
 * - double_cross: across and straight back, then explode forward (same hand)
 * - hesi: stand up like a pull-up, freeze, then explode forward (same hand)
 * - stepback: jab forward, then hop backward to make space (same hand)
 */
export type DribbleButtonMove = 'cross' | 'double_cross' | 'hesi' | 'stepback';
export const DRIBBLE_BUTTON_MOVES: DribbleButtonMove[] = ['cross', 'double_cross', 'hesi', 'stepback'];

/** The animation for a dribble-button move from the hand that has the ball. */
export function dribbleMoveAnim(move: DribbleButtonMove, hand: BallHand): AnimName {
  const far = hand === 'far' ? '_far' : '';
  switch (move) {
    case 'cross':
      return hand === 'near' ? 'move_cross_up' : 'move_cross_down';
    case 'double_cross':
      return `move_double_cross${far}` as AnimName;
    case 'hesi':
      return `move_hesi_burst${far}` as AnimName;
    default:
      return `move_stepback${far}` as AnimName;
  }
}

/**
 * Which way the player takes off on a move's `burstStart` event, along the way
 * he faces: 1 = forward (drive), -1 = backward (step-back). Start the burst
 * of speed then; the trail art already points the right way.
 */
export function burstDirection(anim: AnimName): 1 | -1 | 0 {
  if (!anim.startsWith('move_')) return 0;
  return anim.startsWith('move_stepback') ? -1 : 1;
}

/**
 * How badly a dribble-button move beat the defender: 'slight' (he bites but
 * stays with it), 'beaten' (crossed up, stumbles) or 'broken' (ankles broken:
 * he falls).
 */
export type BeatenLevel = 'slight' | 'beaten' | 'broken';

/**
 * The defender's reaction to a dribble-button move. Play it on the move's
 * `cross` (or the hesi's `hesitate`) event. Every reaction ends back in the
 * defensive stance, except 'def_ankle_break', which ends sitting on the floor
 * dazed: play 'def_get_up' after it when he should rejoin the play.
 */
export function defenderReaction(move: DribbleButtonMove, level: BeatenLevel): AnimName {
  if (level === 'broken') return 'def_ankle_break';
  if (move === 'hesi') return level === 'slight' ? 'def_freeze' : 'def_stumble';
  if (move === 'stepback') return level === 'slight' ? 'def_bite' : 'def_stumble';
  return level === 'slight' ? 'def_bite' : 'def_stumble';
}

/** Hesitation move for the current ball hand (keeps the same hand). */
export function hesitationFor(hand: BallHand): 'hesitation' | 'hesitation_far' {
  return hand === 'far' ? 'hesitation_far' : 'hesitation';
}

/** Inside-out (a fake crossover) for the current ball hand: keeps the same hand, like the hesitation. */
export function insideOutFor(hand: BallHand): 'inside_out' | 'inside_out_far' {
  return hand === 'far' ? 'inside_out_far' : 'inside_out';
}

/**
 * Dribble animation for the ball hand: standing, walking, or running, in the
 * player's dribble style (walking uses the one walk_dribble for every style).
 */
export function dribbleAnim(hand: BallHand, moving: boolean, walking = false, style: DribbleStyle = 'classic'): AnimName {
  const far = hand === 'far' ? '_far' : '';
  const st = style === 'classic' ? '' : `_${style}`;
  if (!moving) return `dribble${st}${far}` as AnimName;
  if (walking) return `walk_dribble${far}` as AnimName;
  return `dribble_run${st}${far}` as AnimName;
}

/**
 * Jump shot for how the shooter is moving along the way he faces (toward the
 * basket). Faster than `threshold` toward the basket: pull-up; away from it:
 * fadeaway; otherwise the set shot.
 */
export function shotFor(speedTowardBasket: number, threshold = 3, style: ShotStyle = 'classic'): ShotAnim {
  const base = style === 'classic' ? 'shoot' : `shoot_${style}`;
  if (speedTowardBasket > threshold) return `${base}_pullup` as ShotAnim;
  if (speedTowardBasket < -threshold) return `${base}_fade` as ShotAnim;
  return base as ShotAnim;
}

/**
 * The two sides of a steal attempt. Play `defender` on the defender and, when
 * it works, `handler` on the ball handler at the defender's `poke` event.
 * A miss is the plain swipe and the ball handler carries on.
 */
export function stealAnims(success: boolean): { defender: 'steal' | 'steal_success'; handler: 'stripped' | null } {
  return success ? { defender: 'steal_success', handler: 'stripped' } : { defender: 'steal', handler: null };
}
