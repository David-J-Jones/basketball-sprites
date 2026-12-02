import { framesOf, headOverlay, SPRITE_DATA as SPRITES } from './frames';
import { COSMETICS, OUTFIT_PRESETS, developerNeonColor, outfitTints, presetsFor, shiftingColor } from './outfit';
import type { AnimName, Outfit } from './types';

const region = (name: string) => SPRITES.wearRegions.indexOf(name as never);

describe('outfits', () => {
  it('defaults to the league look', () => {
    const t = outfitTints(undefined, '#123456');
    expect(t).toMatchObject(SPRITES.defaultOutfit);
    expect(t.wear.every((w) => w === null)).toBe(true);
    expect(t.headwear).toBeNull();
  });

  it('covers the right skin areas for sleeves, long shorts and tall socks', () => {
    const o: Outfit = {
      shirt: { sleeves: 'long', sleeveColor: '#000000' },
      shorts: { color: '#ff0000', length: 'long' },
      socks: { color: '#00ff00', tall: true },
      wristbands: { color: '#ffffff' },
    };
    const t = outfitTints(o, '#123456');
    expect(t.wear[region('sleeveShort')]).toBe('#000000');
    expect(t.wear[region('sleeveLong')]).toBe('#000000');
    expect(t.wear[region('shortsLong')]).toBe('#ff0000');
    expect(t.wear[region('sockTall')]).toBe('#00ff00');
    expect(t.wear[region('wristband')]).toBe('#ffffff');
    expect(outfitTints({ shirt: { sleeves: 'short' } }, '#123456').wear[region('sleeveShort')]).toBe('#123456');
    expect(outfitTints({ shirt: { sleeves: 'short' } }, '#123456').wear[region('sleeveLong')]).toBeNull();
  });

  it('keeps a shooting sleeve on the same arm when the player turns around', () => {
    const o: Outfit = { armSleeve: { color: '#111111', arm: 'right' } };
    expect(outfitTints(o, '#fff', false).wear[region('armSleeveNear')]).toBe('#111111');
    expect(outfitTints(o, '#fff', true).wear[region('armSleeveFar')]).toBe('#111111');
    expect(outfitTints(o, '#fff', true).wear[region('armSleeveNear')]).toBeNull();
  });

  it('has wear masks and headbands in the sprite data', () => {
    for (const anim of ['idle', 'run', 'shoot', 'dance_robot'] as AnimName[]) {
      for (const f of framesOf('h4-average', anim)) {
        expect(f.wear).not.toBeNull();
        expect(f.wear![region('sleeveShort')]).not.toBeNull();
        expect(f.wear![region('shortsLong')]).not.toBeNull();
        for (const hb of COSMETICS.headbands) expect(headOverlay(f, hb.value)[0]).not.toBeNull();
      }
    }
  });

  it('has 3 dances and 5 victory poses, each victory pose ending on its hold frame', () => {
    const names = Object.keys(SPRITES.anims);
    expect(names.filter((n) => n.startsWith('dance_') && !n.includes('@'))).toHaveLength(3);
    expect(names).toContain('air_guitar');
    const victory = names.filter((n) => n.startsWith('victory_') && !n.includes('@')) as AnimName[];
    expect(victory).toHaveLength(5);
    for (const v of victory) {
      const a = SPRITES.anims[v];
      expect(a.loop).toBe(false);
      expect(a.events.hold).toBe(a.frameCount - 1);
      expect(a.group).toBe('celebrations@E');
    }
  });
});

describe('shirt prints', () => {
  it('has at least 10 prints, each with a piece on every frame of a few animations', () => {
    expect(SPRITES.prints.length).toBeGreaterThanOrEqual(10);
    expect(SPRITES.prints.map((p) => p.id)).toEqual(
      expect.arrayContaining(['hawaiian', 'tie_dye', 'wave', 'us_flag']),
    );
    for (const anim of ['idle', 'run', 'shoot', 'dunk_athletic'] as AnimName[]) {
      for (const f of framesOf('h4-average', anim)) {
        expect(f.prints).toHaveLength(SPRITES.prints.length);
        for (const p of f.prints!) {
          expect(p).not.toBeNull();
          expect(SPRITES.pageGroups[p![0]].startsWith('h4-average/print_')).toBe(true);
        }
      }
    }
  });

  it('turns a printed shirt into a tee and picks the right print piece', () => {
    const t = outfitTints({ shirt: { print: 'us_flag' } }, '#ffffff');
    expect(t.print).toBe(SPRITES.prints.findIndex((p) => p.id === 'us_flag'));
    expect(t.wear[region('sleeveShort')]).toBe('#ffffff');
    expect(t.wear[region('sleeveLong')]).toBeNull();
    const long = outfitTints({ shirt: { print: 'plaid', sleeves: 'long', sleeveColor: '#111111' } }, '#ffffff');
    expect(long.wear[region('sleeveLong')]).toBe('#111111');
    expect(outfitTints({}, '#ffffff').print).toBeNull();
    expect(COSMETICS.prints).toHaveLength(SPRITES.prints.length);
  });
});

describe('brown suit', () => {
  it('is a full suit: jacket print with long sleeves, trousers to the shoe, matching socks', () => {
    const suit = OUTFIT_PRESETS.find((p) => p.id === 'brown_suit')!;
    const t = outfitTints(suit.outfit, suit.colors.jersey);
    expect(t.print).toBe(SPRITES.prints.findIndex((p) => p.id === 'suit_brown'));
    expect(t.wear[region('sleeveShort')]).toBe('#7a4a26');
    expect(t.wear[region('sleeveLong')]).toBe('#7a4a26');
    expect(t.wear[region('shortsLong')]).toBe('#6e4222');
    expect(t.wear[region('pantsLong')]).toBe('#6e4222');
    expect(t.sock).toBe('#6e4222');
    expect(t.wear[region('sockTall')]).toBeNull();
  });

  it('has trouser masks on every frame', () => {
    for (const f of framesOf('h4-average', 'walk')) expect(f.wear![region('pantsLong')]).not.toBeNull();
  });
});

describe('developer tee', () => {
  it('shifts color over time and loops', () => {
    const dev = OUTFIT_PRESETS.find((p) => p.id === 'developer_tee')!;
    const a = outfitTints(dev.outfit, dev.colors.jersey, false, 0).shirt;
    const b = outfitTints(dev.outfit, dev.colors.jersey, false, 2).shirt;
    const c = outfitTints(dev.outfit, dev.colors.jersey, false, 8).shirt;
    expect(a).toMatch(/^#[0-9a-f]{6}$/);
    expect(b).not.toBe(a);
    expect(c).toBe(a);
    expect(outfitTints(dev.outfit, '#fff', false, 2).wear[region('sleeveShort')]).toBe(b);
    expect(shiftingColor(0)).toBe(shiftingColor(8));
  });

  it('is exclusive to developers', () => {
    expect(presetsFor(false).some((p) => p.id === 'developer_tee')).toBe(false);
    expect(presetsFor(true).some((p) => p.id === 'developer_tee')).toBe(true);
    expect(presetsFor(false).some((p) => p.id === 'brown_suit')).toBe(true);
  });
});

describe('hats, parachute pants, cowboy boots, air guitar', () => {
  it('draws every hat on every frame, and hats hide the hair', () => {
    for (const hat of COSMETICS.hats) {
      const t = outfitTints({ hat: { style: hat.value } }, '#fff');
      for (const f of framesOf('h4-average', 'idle')) expect(headOverlay(f, t.headwear!.style)[0] ?? headOverlay(f, t.headwear!.style)[1]).not.toBeNull();
      const keepsHair = hat.value === 'halo' || hat.value === 'cat_ears';
      expect(t.hideHair).toBe(!keepsHair);
      expect(t.hideFacial).toBe(hat.value === 'goat_head');
    }
  });

  it('spins the propeller', () => {
    const styles = new Set([0, 0.08, 0.16, 0.24, 0.32].map((s) => outfitTints({ hat: { style: 'propeller_hat' } }, '#fff', false, s).headwear!.style));
    expect(styles.size).toBe(4);
  });

  it('makes parachute pants full length with their detail layer', () => {
    const t = outfitTints({ shorts: { color: '#8a3cf0', style: 'parachute' } }, '#fff');
    expect(t.legPrint).toBe(0);
    expect(t.wear[region('pantsLong')]).toBe('#8a3cf0');
    for (const f of framesOf('h4-average', 'run')) expect(f.legPrints?.[0]).toBeTruthy();
  });

  it('draws cowboy boots as their own two-tone layer', () => {
    expect(outfitTints({}, '#fff').boots).toBeNull();
    const t = outfitTints({ shoes: { style: 'cowboy_boots', color: '#5c2e14', topColor: '#c48a4a' } }, '#fff');
    expect(t.boots![0]).toBe('#5c2e14');
    expect(t.boots![1]).toBe('#c48a4a');
    expect(t.boots![2]).toMatch(/^#[0-9a-f]{6}$/i);
    const one = outfitTints({ shoes: { style: 'cowboy_boots', color: '#222222' } }, '#fff');
    expect(one.boots![1]).toBe('#222222');                     // shaft defaults to the boot color
    for (const f of framesOf('h4-average', 'walk')) {
      expect(f.boots).not.toBeNull();
      for (const p of f.boots!) expect(p).not.toBeNull();
      expect(SPRITES.pageGroups[f.boots![0]![0]]).toBe('h4-average/boots@E');
    }
  });

  it('has an air guitar celebration', () => {
    const a = SPRITES.anims.air_guitar;
    expect(a.loop).toBe(true);
    expect(a.group).toBe('celebrations@E');
  });
});

describe('hot dog suit', () => {
  it('is a bun hood, a sausage shirt and bun pants drawn over the outlines', () => {
    const h = OUTFIT_PRESETS.find((p) => p.id === 'hot_dog')!;
    const t = outfitTints(h.outfit, h.colors.jersey);
    expect(t.print).toBe(SPRITES.prints.findIndex((p) => p.id === 'hot_dog'));
    expect(t.legPrint).toBe(SPRITES.legPrints.findIndex((p) => p.id === 'hot_dog'));
    expect(t.legPrintOver).toBe(true);
    expect(t.headwear?.style).toBe('hot_dog_top');
    expect(t.hideHair).toBe(true);
    expect(t.hideFacial).toBe(false);
    expect(presetsFor(false).some((p) => p.id === 'hot_dog')).toBe(true);
    for (const f of framesOf('h4-average', 'dribble')) {
      expect(f.legPrints?.[t.legPrint!]).toBeTruthy();
      expect(headOverlay(f, 'hot_dog_top')[1]).not.toBeNull();
    }
  });
});

describe('banana suit', () => {
  it('is a banana top with full-length peel pants', () => {
    const b = OUTFIT_PRESETS.find((p) => p.id === 'banana_suit')!;
    const t = outfitTints(b.outfit, b.colors.jersey);
    expect(t.print).toBe(SPRITES.prints.findIndex((p) => p.id === 'banana_top'));
    expect(t.legPrint).toBe(SPRITES.legPrints.findIndex((p) => p.id === 'banana_peel'));
    expect(t.wear[region('pantsLong')]).toBe('#ffe44a');
    for (const f of framesOf('h4-average', 'run')) {
      expect(f.legPrints?.[t.legPrint!]).toBeTruthy();
      expect(f.prints?.[t.print!]).toBeTruthy();
    }
  });
});

describe('rocket car', () => {
  it('is a gift-only full outfit', () => {
    expect(presetsFor(false).some((p) => p.id === 'rocket_car')).toBe(false);
    expect(presetsFor(true).some((p) => p.id === 'rocket_car')).toBe(false);
    expect(presetsFor(false, ['rocket_car']).some((p) => p.id === 'rocket_car')).toBe(true);
  });

  it('puts the car on every frame: nose hat, body print, wheels and boost layer', () => {
    const car = OUTFIT_PRESETS.find((p) => p.id === 'rocket_car')!;
    const t = outfitTints(car.outfit, car.colors.jersey);
    expect(t.hideHair && t.hideFacial).toBe(true);
    expect(t.legPrintOver).toBe(true);
    expect(outfitTints({ shorts: { style: 'banana_peel' } }, '#fff').legPrintOver).toBe(false);
    for (const f of framesOf('h4-average', 'dribble')) {
      expect(headOverlay(f, 'rocket_car_top')[1]).not.toBeNull();
      expect(f.legPrints?.[t.legPrint!]).toBeTruthy();
      expect(f.prints?.[t.print!]).toBeTruthy();
    }
  });
});

describe('developer neon tee', () => {
  it('is developer-only, short sleeved, and cycles through the hue wheel', () => {
    const dev = OUTFIT_PRESETS.find((p) => p.id === 'developer_neon_tee')!;
    expect(dev.developerOnly).toBe(true);
    expect(dev.outfit.shirt).toMatchObject({ sleeves: 'short', effect: 'developer_neon' });
    expect(developerNeonColor(0)).toBe('#ff0000');
    expect(developerNeonColor(2)).toBe('#80ff00');
    expect(developerNeonColor(4)).toBe('#00ffff');
    expect(developerNeonColor(6)).toBe('#8000ff');
    expect(developerNeonColor(8)).toBe('#ff0000');
    const tint = outfitTints(dev.outfit, developerNeonColor(4));
    expect(tint.wear[region('sleeveShort')]).toBe('#00ffff');
    expect(tint.wear[region('sleeveLong')]).toBeNull();
    expect(presetsFor(false).some((p) => p.id === 'developer_neon_tee')).toBe(false);
    expect(presetsFor(true).some((p) => p.id === 'developer_neon_tee')).toBe(true);
  });
});
