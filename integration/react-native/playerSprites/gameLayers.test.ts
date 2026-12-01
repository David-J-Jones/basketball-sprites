import { framesOf, SPRITE_DATA as SPRITES } from './frames';
import type { AnimName } from './types';

// The game (2k-league) reads these by name and position: the classic pack's
// 22 frame fields plus fx, its 10 wear slots, and the court collections.
const GAME_FIELDS = ['skin', 'jersey', 'trim', 'detail', 'head', 'nearHand', 'farHand', 'ball', 'ballDepth', 'lift',
  'shorts', 'sock', 'shoe', 'sole', 'wear', 'prints', 'shirtHem', 'shortsPrints', 'shoePrints', 'legPrints', 'boots',
  'uniforms', 'fx'];

describe('the layers the game reads', () => {
  it("writes frames in the game's field order", () => {
    expect(SPRITES.frameFields).toEqual(GAME_FIELDS);
  });

  it('keeps 10 wear slots, the two legacy boot regions empty', () => {
    expect(SPRITES.wearRegions).toEqual(['sleeveShort', 'sleeveLong', 'armSleeveNear', 'armSleeveFar', 'wristband',
      'shortsLong', 'sockTall', 'pantsLong', 'bootShaft', 'bootTop']);
    for (const f of framesOf('h4-average', 'run@SE' as AnimName)) {
      expect(f.wear).toHaveLength(10);
      expect(f.wear![8]).toBeNull();
      expect(f.wear![9]).toBeNull();
    }
  });

  it('has the shirt hem and the court designs at every facing', () => {
    expect(SPRITES.courtCollections).toEqual(['sunset', 'glacier', 'after_hours']);
    for (const d of ['', '@SE', '@S', '@NE', '@N']) {
      const frames = framesOf('h2-average', `idle${d}` as AnimName);
      for (const f of frames) {
        expect(f.shirtHem).not.toBeNull();
        expect(f.shortsPrints).toHaveLength(3);
        expect(f.shoePrints).toHaveLength(3);
        expect(f.shortsPrints!.every(Boolean)).toBe(true);
        expect(f.shoePrints!.every(Boolean)).toBe(true);
      }
    }
  });

  it('has printed tees and leg prints at every facing', () => {
    for (const d of ['@SE', '@S', '@NE', '@N']) {
      const f = framesOf('h4-average', `shoot${d}` as AnimName)[0];
      expect(f.prints?.filter(Boolean).length).toBe(SPRITES.prints.length);
      expect(f.legPrints?.filter(Boolean).length).toBe(SPRITES.legPrints.length);
    }
  });

  it('keeps the classic events at every facing', () => {
    for (const a of ['shoot', 'dunk_hang', 'pass', 'dribble_run', 'crossover_double_up', 'steal_success']) {
      for (const d of ['@E', '@SE', '@S', '@NE', '@N']) {
        expect(SPRITES.anims[`${a}${d}` as AnimName].events).toEqual(SPRITES.anims[a as AnimName].events);
      }
    }
  });
});
