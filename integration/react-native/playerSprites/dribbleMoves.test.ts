import { framesOf, SPRITE_DATA as SPRITES } from './frames';
import {
  DRIBBLE_BUTTON_MOVES, DRIBBLE_MOVE_COLORS, burstDirection, defenderReaction, dribbleMoveAnim, handAfter,
} from './moves';
import type { AnimName } from './types';

describe('dribble-button moves', () => {
  it('picks a move for either hand and ends in the right hand', () => {
    expect(dribbleMoveAnim('cross', 'near')).toBe('move_cross_up');
    expect(dribbleMoveAnim('cross', 'far')).toBe('move_cross_down');
    expect(handAfter('move_cross_up')).toBe('far');
    expect(handAfter('move_cross_down')).toBe('near');
    for (const m of DRIBBLE_BUTTON_MOVES) {
      for (const hand of ['near', 'far'] as const) {
        const a = dribbleMoveAnim(m, hand);
        expect(SPRITES.anims[a]).toBeTruthy();
        const switches = ['cross', 'hesi_cross', 'legs_triple', 'behind_back'].includes(m);
        expect(handAfter(a)).toBe(switches ? (hand === 'near' ? 'far' : 'near') : hand);
      }
    }
  });

  it('lights the colored combos in their own colors', () => {
    expect(DRIBBLE_MOVE_COLORS.hesi_cross).toBe('blue');
    expect(DRIBBLE_MOVE_COLORS.legs_triple).toBe('red');
    expect(DRIBBLE_MOVE_COLORS.behind_back).toBe('purple');
    expect(DRIBBLE_MOVE_COLORS.spin).toBe('green');
    const legs = SPRITES.anims.move_legs_triple_up.events;
    expect([legs.cross, legs.cross2, legs.cross3].every((f) => f !== undefined)).toBe(true);   // three times through
    expect(SPRITES.anims.move_spin.events.spin).toBeDefined();
    expect(SPRITES.anims.move_spin.events.flipAt).toBeUndefined();          // a full 360: no flip for the game to do
  });

  it('takes off forward, except the step-back', () => {
    expect(burstDirection('move_cross_up')).toBe(1);
    expect(burstDirection('move_hesi_burst_far')).toBe(1);
    expect(burstDirection('move_stepback')).toBe(-1);
    expect(burstDirection('crossover_up')).toBe(0);
  });

  it('gives the defender a reaction for every move and how badly he got beat', () => {
    for (const m of DRIBBLE_BUTTON_MOVES) {
      for (const lvl of ['slight', 'beaten', 'broken'] as const) {
        expect(SPRITES.anims[defenderReaction(m, lvl)]).toBeTruthy();
      }
    }
    expect(defenderReaction('cross', 'broken')).toBe('def_ankle_break');
    expect(defenderReaction('hesi', 'slight')).toBe('def_freeze');
    expect(SPRITES.anims.def_get_up).toBeTruthy();
  });

  it('dramatizes the reactions: shock, wobble, a floor impact and dizzy stars', () => {
    const fall = framesOf('h4-average', 'def_ankle_break');
    const ev = SPRITES.anims.def_ankle_break.events;
    expect(fall[ev.beaten!].fx?.[1]).toBeTruthy();                 // the shock "!" over his head
    expect(fall[ev.floor!].fx?.[0]).toBeTruthy();                  // impact star and dust behind him
    expect(fall[ev.dazed!].fx).toBeTruthy();                       // stars going round his head
    expect(fall[fall.length - 1].lift).toBeLessThanOrEqual(2 * SPRITES.scale);   // sitting on the floor, not floating
    for (const a of ['def_bite', 'def_freeze', 'def_stumble'] as const) {
      const fr = framesOf('h4-average', a);
      expect(fr.some((f) => f.fx?.[0] || f.fx?.[1])).toBe(true);
      expect(fr[fr.length - 1].fx).toBeNull();                     // back in his stance, effects done
    }
  });

  it('draws a ball slash on the whips and a take-off trail from burstStart', () => {
    for (const m of DRIBBLE_BUTTON_MOVES) {
      const a = dribbleMoveAnim(m, 'near') as AnimName;
      const frames = framesOf('h4-average', a);
      const burst = SPRITES.anims[a].events.burstStart;
      expect(burst).toBeDefined();
      expect(frames[burst!].fx?.[0]).toBeTruthy();                  // after-images and speed lines
      if (m !== 'hesi' && m !== 'stepback') expect(frames.some((f) => f.fx?.[1])).toBe(true);   // ball slash
      expect(frames[0].fx?.[0] ?? null).toBeNull();                 // nothing before the move starts
    }
  });
});
