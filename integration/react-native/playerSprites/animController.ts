/**
 * PlayerAnimator: picks the animation, frame and facing for one player from
 * his velocity, so sprites stay smooth when the sim (especially AI players)
 * changes direction a lot.
 *
 * - Facing only changes through a turn animation, and only after the new
 *   direction has held for `turnDelay`. Jittery velocity never flips the
 *   sprite back and forth.
 * - Starting and stopping play run_start / run_stop.
 * - run, dribble_run and dribble_run_far share one stride clock, so switching
 *   between them never restarts the legs. The stride speeds up and slows down
 *   with the player's actual speed.
 * - Actions (shoot, pass, crossovers, dunks...) play once and then hand back
 *   to movement.
 *
 * Call update(dt, input) once per rendered frame and pass the result to
 * <PlayerSprite anim frame flip />.
 */
import raw from './spriteData.json';
import { facing8, hasFacings, classicFor, stepToward, type Facing8 } from './directions';
import { dribbleAnim, handAfter, type BallHand } from './moves';
import type { AnimName, DribbleStyle, RunStyle, SpriteData } from './types';

const ANIMS = (raw as unknown as SpriteData).anims;

export type Facing = 'right' | 'left';

export type AnimatorInput = {
  /** velocity along the court's x axis (screen right = +), any unit */
  vx: number;
  /** velocity in depth (screen down = +) */
  vy?: number;
  hasBall?: boolean;
  /**
   * Keep facing this way whatever the movement (e.g. a defender facing the
   * ball handler). Moving the other way backpedals instead of turning.
   */
  face?: Facing;
  /** defensive stance: idle -> defense_stance, sideways -> defense_slide, backward -> backpedal */
  defending?: boolean;
  /** tired: idles bent over, hands on knees */
  tired?: boolean;
  /** guarding the ball handler: pressure stance (guard_on_ball) instead of defense_stance */
  onBall?: boolean;
};

export type AnimatorOutput = {
  anim: AnimName;
  frame: number;
  /** pass straight to <PlayerSprite flip> */
  flip: boolean;
  facing: Facing;
  /** which hand is dribbling (changes after crossovers) */
  hand: BallHand;
  /**
   * 8-way facing for <PlayerSprite dir>: where the player is moving, up and
   * down the court included, turning 45 degrees at a time. Side-only
   * animations (shots, dunks, turns...) report E or W.
   */
  dir: Facing8;
};

export type AnimatorOptions = {
  /** speed at which a standing player starts running */
  runOn: number;
  /** speed below which a running player stops (lower than runOn) */
  runOff: number;
  /** |vx| needed before a direction change counts at all */
  turnSpeed: number;
  /** seconds the new direction must hold before the player turns */
  turnDelay: number;
  /** minimum seconds between switching standing <-> running */
  minHold: number;
  /** speed at which the run cycle plays at its normal rate */
  refSpeed: number;
  /** walking -> running above this speed */
  sprintOn: number;
  /** running -> walking below this speed (lower than sprintOn) */
  sprintOff: number;
  /** speed at which the walk cycle plays at its normal rate */
  walkRefSpeed: number;
  /** seconds standing before a waiting pose (hands on hips) */
  idleVariantAfter: number;
  /** this player's run cycle (see runStyleFor); all share one stride clock */
  runStyle: RunStyle;
  /** this player's dribble style (see animStyles.ts) */
  dribbleStyle: DribbleStyle;
  /** seconds per 45-degree step when the facing turns (so it sweeps round instead of snapping) */
  dirStep: number;
  /** speed needed before movement changes the facing at all */
  dirSpeed: number;
};

/** Defaults assume the sim works in feet per second. */
export const DEFAULT_ANIMATOR_OPTIONS: AnimatorOptions = {
  runOn: 2.5,
  runOff: 1.2,
  turnSpeed: 1.5,
  turnDelay: 0.15,
  minHold: 0.2,
  refSpeed: 14,
  sprintOn: 8,
  sprintOff: 6,
  walkRefSpeed: 4,
  idleVariantAfter: 5,
  runStyle: 'run',
  dribbleStyle: 'classic',
  dirStep: 0.05,
  dirSpeed: 1.5,
};

type OneShot = {
  anim: AnimName;
  t: number;
  /** facing before and after (differs for turns) */
  from: Facing;
  to: Facing;
};

const LOCOMOTION = new Set<string>([
  'idle', 'run', 'guard_on_ball', 'walk', 'walk_dribble', 'walk_dribble_far', 'backpedal', 'defense_stance',
  'defense_slide',
]);
const isLocomotion = (a: AnimName) => LOCOMOTION.has(a) || /^(run_(upright|power|bounce|glide|loose)|dribble(_run)?(_(low|high|rhythm|protect))?(_far)?)$/.test(a);

/** Moves out of a post-up; playing one ends the post_up hold. */
export const POST_MOVES: AnimName[] = ['post_hook', 'post_fadeaway', 'post_fade_one_leg', 'spin_move',
  'post_shimmy_fade', 'post_jump_hook', 'post_standing_dunk', 'post_reverse_layup', 'post_spin_reverse_dunk'];

/**
 * The flashy post moves (colored slash, after-images, swirl, dunk splash),
 * with names for a move list or a post-move button.
 */
export const FLASHY_POST_MOVES: { id: AnimName; label: string; color: string }[] = [
  { id: 'post_shimmy_fade', label: 'Shimmy fade', color: 'purple' },
  { id: 'post_jump_hook', label: 'Jump hook', color: 'blue' },
  { id: 'post_standing_dunk', label: 'Standing dunk', color: 'red' },
  { id: 'post_reverse_layup', label: 'Up-and-under reverse', color: 'green' },
  { id: 'post_spin_reverse_dunk', label: 'Spin reverse dunk', color: 'yellow' },
];

/** A flashy move with a name and its effect color, for a move list or a button. */
export type FlashyMove = { id: AnimName; label: string; color: string };

/**
 * Flashy jumpers: colored slash, after-images and a starburst on `release`.
 * The fades drift back 5-7 art px and the step-back about 5 (move him there
 * in the sim); the side-step hops toward the camera, so move him down the
 * screen. `shot_turnaround_fade` starts with his back to the basket.
 */
export const FLASHY_SHOTS: FlashyMove[] = [
  { id: 'shot_mid_fade', label: 'Mid-range fadeaway', color: 'purple' },
  { id: 'shot_kick_fade', label: 'Leg-kick fade', color: 'pink' },
  { id: 'shot_turnaround_fade', label: 'Turnaround fade', color: 'cyan' },
  { id: 'shot_stepback_three', label: 'Step-back three', color: 'yellow' },
  { id: 'shot_sidestep_three', label: 'Side-step three', color: 'orange' },
];

/**
 * The flashy layup package. Launch on `release`. `layup_reverse_flash` ends
 * facing the other way: the animator flips him at its `flipAt`.
 */
export const FLASHY_LAYUPS: FlashyMove[] = [
  { id: 'layup_euro_flash', label: 'Euro step', color: 'green' },
  { id: 'layup_spin', label: 'Spin layup', color: 'purple' },
  { id: 'layup_double_clutch', label: 'Double clutch', color: 'blue' },
  { id: 'layup_reverse_flash', label: 'Reverse layup', color: 'red' },
  { id: 'layup_teardrop', label: 'Teardrop floater', color: 'cyan' },
];

/**
 * Fancy passes, with the 3D facings so they work at any angle. Launch the
 * ball on `release`. `pass_no_look` throws it the opposite way to his
 * facing (`noLookFacing(passDir)` in directions.ts): he looks one way and slings it behind him.
 */
export const FANCY_PASSES: FlashyMove[] = [
  { id: 'pass_behind_back', label: 'Behind the back', color: 'purple' },
  { id: 'pass_no_look', label: 'No-look', color: 'blue' },
  { id: 'pass_alley_oop', label: 'Alley-oop lob', color: 'yellow' },
  { id: 'pass_whip', label: 'One-hand whip', color: 'red' },
  { id: 'pass_oop_flip', label: 'One-hand oop flip', color: 'orange' },
  { id: 'pass_oop_glass', label: 'Oop off the glass', color: 'cyan' },
];

/** The lob passes that set up an alley-oop. */
export const ALLEY_OOP_PASSES: AnimName[] = ['pass_alley_oop', 'pass_oop_flip', 'pass_oop_glass'];

/**
 * Alley-oop finishes. The finisher runs in without the ball, takes off at
 * `takeoff`, catches it at `catch` (a flash on the ball) and throws it down
 * at `dunk` (the dunk splash fires by itself). Start the finish so `catch`
 * lands when the lob arrives: `catchDelay(anim)` seconds after play().
 */
export const ALLEY_OOP_DUNKS: FlashyMove[] = [
  { id: 'oop_dunk_one_hand', label: 'One-hand oop', color: 'yellow' },
  { id: 'oop_dunk_two_hand', label: 'Two-hand oop', color: 'red' },
  { id: 'oop_dunk_windmill', label: 'Windmill oop', color: 'purple' },
  { id: 'oop_dunk_360', label: '360 oop', color: 'green' },
];

/** Seconds from the start of an animation to its `catch` frame (0 if it has none). */
export function catchDelay(anim: AnimName): number {
  const a = ANIMS[anim];
  return a && a.events.catch !== undefined ? a.events.catch / a.fps : 0;
}

/**
 * Inbounding after the ball goes out of bounds. Loop `inbound_hold` (ball
 * overhead, scanning, a fake) until a receiver is open, optionally play
 * `inbound_slap` to start the play, then one of the passes. Launch the ball
 * on the pass's `release` event. These have the 3D facings, so the passer
 * can face into the court from the baseline (N/NE) or the sideline.
 */
export const INBOUND_PASSES: { id: AnimName; label: string }[] = [
  { id: 'inbound_pass_chest', label: 'Chest pass' },
  { id: 'inbound_pass_bounce', label: 'Bounce pass' },
  { id: 'inbound_pass_overhead', label: 'Overhead pass' },
  { id: 'inbound_lob', label: 'Lob' },
];

/**
 * A free-throw routine for the shooter: `ft_set` (loop) at the line, then
 * `ft_dribble` and/or `ft_toss` as a pre-shot ritual, then `ft_shot` (or
 * `ft_underhand` for a granny shot). Launch on `release`; the follow-through
 * holds between `holdStart` and `holdEnd`. Players lined up on the lane loop
 * `ft_lane_wait` and play `ft_lane_crash` when the ball is released.
 */
export const FREE_THROW_ROUTINE: AnimName[] = ['ft_set', 'ft_dribble', 'ft_toss', 'ft_shot'];

export function opposite(face: Facing): Facing {
  return face === 'right' ? 'left' : 'right';
}

export class PlayerAnimator {
  facing: Facing;
  hand: BallHand = 'near';
  private opts: AnimatorOptions;
  private moving = false;
  private running = false;   // running pace (vs walking) while moving
  private loopT = 0;         // clock for backpedal / slides
  private sinceSwitch = 1e9;
  private pendingTurn = 0;
  private stride = 0;   // shared run-cycle clock, in frames
  private idleT = 0;    // shared clock for idle / dribble-in-place
  private shot: OneShot | null = null;
  private dir8: Facing8;
  private dirT = 0;
  private dirTarget: Facing8;
  private holding: AnimName | null = null;

  constructor(facing: Facing = 'right', opts: Partial<AnimatorOptions> = {}) {
    this.facing = facing;
    this.opts = { ...DEFAULT_ANIMATOR_OPTIONS, ...opts };
    this.dir8 = this.dirTarget = facing === 'left' ? 'W' : 'E';
  }

  /** Is a one-shot (action, turn, start/stop) playing? */
  get busy(): boolean {
    return this.shot !== null;
  }

  /**
   * Play an animation once (shoot, pass, steal, crossover_up, dunk_hang...).
   * `face` turns the player instantly first, e.g. toward the basket.
   * Animations with a flipAt event (post_fadeaway, spin_move) turn him
   * around partway through. Movement resumes when it finishes; a post move
   * also ends a post-up.
   */
  play(anim: AnimName, face?: Facing): void {
    if (face) this.facing = face;
    this.pendingTurn = 0;
    if (POST_MOVES.includes(anim)) this.holding = null;
    const turns = ANIMS[anim].events.flipAt !== undefined;
    this.shot = { anim, t: 0, from: this.facing, to: turns ? opposite(this.facing) : this.facing };
  }

  /**
   * Back down in the post: faces away from `basket` and loops post_up until
   * release() or a post move (post_hook, post_fadeaway, post_fade_one_leg,
   * spin_move), which play() starts from here.
   */
  postUp(basket: Facing): void {
    this.setFacing(opposite(basket));
    this.hold('post_up');
  }

  /**
   * Hold a looping pose in place of movement until release(), e.g. setting
   * a screen: hold('screen_hold', 'screen_set'). The optional intro plays
   * first. Facing and movement are frozen while holding; play() still works
   * (e.g. 'screen_contact' when a defender runs into the screen).
   */
  hold(anim: AnimName, intro?: AnimName): void {
    this.holding = anim;
    this.moving = false;
    this.pendingTurn = 0;
    this.idleT = 0;
    if (intro) this.play(intro);
  }

  /** Stop holding; movement picks up again on the next update. */
  release(): void {
    this.holding = null;
    this.sinceSwitch = 1e9;
  }

  get isHolding(): boolean {
    return this.holding !== null;
  }

  /** Snap facing without a turn animation (e.g. at an inbound or reset). */
  setFacing(face: Facing): void {
    this.facing = face;
    this.pendingTurn = 0;
  }

  update(dt: number, input: AnimatorInput): AnimatorOutput {
    this.steer(dt, input);
    return this.decide(dt, input);
  }

  /** Track the 8-way facing: toward the movement, one 45-degree step at a time. */
  private steer(dt: number, input: AnimatorInput): void {
    const vy = input.vy ?? 0;
    if (Math.hypot(input.vx, vy) >= this.opts.dirSpeed && !input.face) {
      this.dirTarget = facing8(input.vx, vy);
    } else if (input.face) {
      this.dirTarget = input.face === 'left' ? 'W' : 'E';
    }
    this.dirT += dt;
    while (this.dirT >= this.opts.dirStep && this.dir8 !== this.dirTarget) {
      this.dirT -= this.opts.dirStep;
      this.dir8 = stepToward(this.dir8, this.dirTarget);
    }
    if (this.dir8 === this.dirTarget) this.dirT = 0;
  }

  private decide(dt: number, input: AnimatorInput): AnimatorOutput {
    const o = this.opts;
    const hasBall = !!input.hasBall;
    const speed = Math.hypot(input.vx, input.vy ?? 0);
    this.sinceSwitch += dt;
    this.idleT += dt;

    // ---- one-shot playing: advance it, and hand back when it ends
    // start/stop can be cut short if the player changes his mind
    if (this.shot?.anim === 'run_stop' && speed > o.runOn) {
      this.shot = null;
      this.moving = true;
      this.sinceSwitch = 0;
      this.stride = 0;
    } else if (this.shot?.anim === 'run_start' && speed < o.runOff) {
      this.shot = null;
      this.moving = false;
      this.sinceSwitch = 0;
    }
    if (this.shot) {
      const s = this.shot;
      const info = ANIMS[s.anim];
      s.t += dt;
      const frame = Math.floor(s.t * info.fps);
      if (frame < info.frameCount) {
        const flipAt = info.events.flipAt;
        const face = flipAt !== undefined && frame >= flipAt ? s.to : s.from;
        return this.out(s.anim, frame, face);
      }
      this.finish(s);
    }

    // ---- holding a pose (screens): ignore movement and turning
    if (this.holding) {
      const info = ANIMS[this.holding];
      const i = Math.floor(this.idleT * info.fps);
      return this.out(this.holding, info.loop ? i % info.frameCount : Math.min(i, info.frameCount - 1), this.facing);
    }

    // ---- start / stop moving (with hysteresis and a minimum hold)
    const plain = !hasBall && !input.defending;
    if (!this.moving && speed > o.runOn && this.sinceSwitch >= o.minHold) {
      this.moving = true;
      this.running = speed > o.sprintOn;
      this.sinceSwitch = 0;
      this.stride = 0;
      this.loopT = 0;
      if (plain && this.running) {
        this.shot = { anim: 'run_start', t: 0, from: this.facing, to: this.facing };
        return this.update(0, input);
      }
    } else if (this.moving && speed < o.runOff && this.sinceSwitch >= o.minHold) {
      this.moving = false;
      this.sinceSwitch = 0;
      this.idleT = 0;
      if (plain && this.running) {
        this.shot = { anim: 'run_stop', t: 0, from: this.facing, to: this.facing };
        return this.update(0, input);
      }
    }
    // walk <-> run: both cycles are 12 frames on one stride clock, so no pop
    if (this.moving && !this.running && speed > o.sprintOn) this.running = true;
    if (this.moving && this.running && speed < o.sprintOff) this.running = false;

    // ---- facing: only turn once the new direction has held for a moment
    const want: Facing | null =
      input.face ?? (input.vx > o.turnSpeed ? 'right' : input.vx < -o.turnSpeed ? 'left' : null);
    if (want && want !== this.facing) {
      this.pendingTurn += dt;
      if (this.pendingTurn >= o.turnDelay) {
        this.pendingTurn = 0;
        const anim: AnimName = hasBall ? 'turn_dribble' : this.moving ? 'turn_run' : 'turn';
        this.shot = { anim, t: 0, from: this.facing, to: want };
        return this.update(0, input);
      }
    } else {
      this.pendingTurn = 0;
    }

    // ---- locomotion
    if (this.moving) {
      const vy = input.vy ?? 0;
      const along = this.facing === 'right' ? input.vx : -input.vx;   // + = toward where he faces
      const sideways = Math.abs(vy) > Math.abs(input.vx) * 1.2;
      const backward = along < -o.turnSpeed && (input.face !== undefined || input.defending);
      let loop: AnimName | null = null;
      if (input.defending && sideways) loop = 'defense_slide';
      else if (backward) loop = 'backpedal';
      if (loop) {
        this.loopT += dt;
        const info = ANIMS[loop];
        return this.out(loop, Math.floor(this.loopT * info.fps) % info.frameCount, this.facing);
      }
      const ref = this.running ? o.refSpeed : o.walkRefSpeed;
      const base = this.running ? ANIMS.run.fps : ANIMS.walk.fps;
      this.stride = (this.stride + dt * base * Math.min(1.5, Math.max(0.7, speed / ref))) % ANIMS.run.frameCount;
      const anim: AnimName = !hasBall ? (this.running ? o.runStyle : 'walk')
        : dribbleAnim(this.hand, true, !this.running, o.dribbleStyle);
      return this.out(anim, Math.floor(this.stride) % ANIMS[anim].frameCount, this.facing);
    }
    let anim: AnimName;
    if (hasBall) anim = dribbleAnim(this.hand, false, false, o.dribbleStyle);
    else if (input.defending) anim = input.onBall ? 'guard_on_ball' : 'defense_stance';
    else if (input.tired) anim = 'idle_knees';
    else anim = this.idleT > o.idleVariantAfter ? 'idle_hips' : 'idle';
    const info = ANIMS[anim];
    return this.out(anim, Math.floor(this.idleT * info.fps) % info.frameCount, this.facing);
  }

  private finish(s: OneShot): void {
    this.shot = null;
    this.facing = s.to;
    this.hand = handAfter(s.anim) ?? this.hand;
    // run_start ends just before run frame 0; turn_run ends on it
    if (s.anim === 'run_start') this.stride = 0;
    if (s.anim === 'turn_run') this.stride = 1;
    if (!isLocomotion(s.anim)) this.idleT = 0;
  }

  private out(anim: AnimName, frame: number, face: Facing): AnimatorOutput {
    const turning = hasFacings(anim) || !!(classicFor(anim) && hasFacings(classicFor(anim)!));
    // keep the 8-way facing on the same side as the left/right facing (turns flip it)
    const sideDir: Facing8 = face === 'left' ? 'W' : 'E';
    const leansLeft = this.dir8 === 'W' || this.dir8 === 'SW' || this.dir8 === 'NW';
    const leansRight = this.dir8 === 'E' || this.dir8 === 'SE' || this.dir8 === 'NE';
    if ((face === 'left' && leansRight) || (face === 'right' && leansLeft)) this.dir8 = this.dirTarget = sideDir;
    return { anim, frame, flip: face === 'left', facing: face, hand: this.hand, dir: turning ? this.dir8 : sideDir };
  }
}
