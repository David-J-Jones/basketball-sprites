import { framesOf, SPRITE_DATA as SPRITES } from './frames';
import { DRIBBLE_BUTTON_MOVES, burstDirection, dribbleMoveAnim, handAfter } from './moves';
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
        if (m !== 'cross') expect(handAfter(a)).toBe(hand);
      }
    }
  });

  it('takes off forward, except the step-back', () => {
    expect(burstDirection('move_cross_up')).toBe(1);
    expect(burstDirection('move_hesi_burst_far')).toBe(1);
    expect(burstDirection('move_stepback')).toBe(-1);
    expect(burstDirection('crossover_up')).toBe(0);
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
