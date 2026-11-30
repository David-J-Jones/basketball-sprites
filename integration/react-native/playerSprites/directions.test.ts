import { PlayerAnimator } from './animController';
import { BODY_KEYS } from './features';
import { framesOf, SPRITE_DATA as SPRITES } from './frames';
import { classicFor, FACINGS, facing8, hasFacings, spriteAnim, stepToward } from './directions';
import type { AnimName } from './types';

const DT = 1 / 60;

describe('8-way facings', () => {
  it('reads the facing from the screen velocity (down the screen faces the camera)', () => {
    expect(facing8(10, 0)).toBe('E');
    expect(facing8(-10, 0)).toBe('W');
    expect(facing8(0, 10)).toBe('S');
    expect(facing8(0, -10)).toBe('N');
    expect(facing8(7, 7)).toBe('SE');
    expect(facing8(-7, -7)).toBe('NW');
  });

  it('turns 45 degrees at a time, the short way round', () => {
    expect(stepToward('E', 'S')).toBe('SE');
    expect(stepToward('E', 'N')).toBe('NE');
    expect(stepToward('NE', 'NW')).toBe('N');
    expect(stepToward('S', 'S')).toBe('S');
  });

  it('stores movement and dribbling from 5 sides and mirrors the other 3', () => {
    for (const a of ['run', 'idle', 'dribble_run', 'dribble_run_far', 'walk', 'defense_slide', 'crossover_up']) {
      expect(hasFacings(a)).toBe(true);
      for (const d of ['SE', 'S', 'NE', 'N']) {
        expect(SPRITES.anims[`${a}@${d}` as AnimName].frameCount).toBe(SPRITES.anims[a as AnimName].frameCount);
      }
    }
    expect(hasFacings('shoot')).toBe(false);
    expect(spriteAnim('run', 'SW')).toEqual({ anim: 'run@SE', flip: true });
    expect(spriteAnim('run', 'N')).toEqual({ anim: 'run@N', flip: false });
    expect(spriteAnim('run', 'W')).toEqual({ anim: 'run', flip: true });
  });

  it('gives signature variants their classic version at an angle, and keeps the rest side-on', () => {
    expect(classicFor('run_power')).toBe('run');
    expect(classicFor('dribble_run_low_far')).toBe('dribble_run_far');
    expect(classicFor('crossover_wide_up')).toBe('crossover_up');
    expect(spriteAnim('run_glide', 'NE')).toEqual({ anim: 'run@NE', flip: false });
    expect(spriteAnim('run_glide', 'E').anim).toBe('run_glide');           // its own style from the side
    expect(spriteAnim('shoot', 'SW')).toEqual({ anim: 'shoot', flip: true });
    expect(spriteAnim('shoot', 'S', true)).toEqual({ anim: 'shoot', flip: true });
  });

  it('has every facing for every body', () => {
    for (const body of BODY_KEYS) {
      for (const d of ['SE', 'S', 'NE', 'N']) expect(framesOf(body, `run@${d}` as AnimName).length).toBe(12);
    }
  });
});

describe('PlayerAnimator facings', () => {
  function drive(a: PlayerAnimator, seconds: number, vx: number, vy: number, hasBall = false) {
    let o = a.update(DT, { vx, vy, hasBall });
    for (let t = DT; t < seconds; t += DT) o = a.update(DT, { vx, vy, hasBall });
    return o;
  }

  it('faces the camera running down the court and shows the back running up it', () => {
    const a = new PlayerAnimator('right');
    expect(drive(a, 1, 0, 14).dir).toBe('S');
    expect(drive(a, 1, 0, -14).dir).toBe('N');
  });

  it('sweeps round through the angles instead of snapping', () => {
    const a = new PlayerAnimator('right');
    drive(a, 0.5, 14, 0);
    const seen = new Set<string>();
    let o = a.update(DT, { vx: 0, vy: 14 });
    for (let t = 0; t < 0.5; t += DT) {
      o = a.update(DT, { vx: 0, vy: 14 });
      seen.add(o.dir);
    }
    expect(seen.has('SE')).toBe(true);
    expect(o.dir).toBe('S');
  });

  it('drives at an angle with the ball, and stays side-on for shots', () => {
    const a = new PlayerAnimator('right');
    expect(drive(a, 1, 10, -10, true)).toMatchObject({ dir: 'NE', anim: 'dribble_run' });
    a.play('shoot');
    expect(a.update(DT, { vx: 0 }).dir).toBe('E');
  });

  it('keeps every facing it reports drawable', () => {
    const a = new PlayerAnimator('left');
    for (const [vx, vy] of [[10, 0], [0, 10], [-10, 0], [0, -10], [-7, 7], [7, -7]]) {
      const o = drive(a, 0.6, vx, vy, true);
      const s = spriteAnim(o.anim, o.dir, o.flip);
      expect(SPRITES.anims[s.anim]).toBeDefined();
      expect(FACINGS).toContain(o.dir);
    }
  });
});
