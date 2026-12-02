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
    expect(hasFacings('shoot')).toBe(true);                                 // everything is 3D now
    expect(spriteAnim('run', 'SW')).toEqual({ anim: 'run@SE', flip: true });
    expect(spriteAnim('run', 'N')).toEqual({ anim: 'run@N', flip: false });
    expect(spriteAnim('run', 'W')).toEqual({ anim: 'run', flip: true });
  });

  it('draws every animation, signature variants included, at its own facings', () => {
    expect(classicFor('run_power')).toBe('run');                           // the old fallback, still there
    expect(spriteAnim('run_glide', 'NE')).toEqual({ anim: 'run_glide@NE', flip: false });
    expect(spriteAnim('run_glide', 'E').anim).toBe('run_glide');
    expect(spriteAnim('shoot', 'SW')).toEqual({ anim: 'shoot@SE', flip: true });
    expect(spriteAnim('dunk_windmill', 'N')).toEqual({ anim: 'dunk_windmill@N', flip: false });
    expect(spriteAnim('move_spin', 'S')).toEqual({ anim: 'move_spin@S', flip: false });
    expect(spriteAnim('def_bite', 'NE')).toEqual({ anim: 'def_bite@NE', flip: false });
    // celebrations: E and S only (S toward the camera, side-on away from it)
    expect(spriteAnim('victory_flex', 'SE')).toEqual({ anim: 'victory_flex@S', flip: false });
    expect(spriteAnim('victory_flex', 'N', true)).toEqual({ anim: 'victory_flex', flip: true });
    expect(SPRITES.anims['victory_flex@N' as AnimName]).toBeUndefined();
  });

  it('also names the side-on facing <anim>@E, the same frames as the plain name', () => {
    for (const a of ['shoot', 'idle', 'dunk_windmill', 'celebrate', 'move_spin']) {
      expect(SPRITES.anims[`${a}@E` as AnimName].frameCount).toBe(SPRITES.anims[a as AnimName].frameCount);
      expect(framesOf('h4-average', `${a}@E` as AnimName)).toEqual(framesOf('h4-average', a as AnimName));
    }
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

  it('drives at an angle with the ball, and shoots at that angle', () => {
    const a = new PlayerAnimator('right');
    expect(drive(a, 1, 10, -10, true)).toMatchObject({ dir: 'NE', anim: 'dribble_run' });
    a.play('shoot');
    const o = a.update(DT, { vx: 0 });
    expect(o.dir).toBe('NE');                                              // shots are drawn at every facing now
    expect(spriteAnim(o.anim, o.dir, o.flip).anim).toBe('shoot@NE');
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
