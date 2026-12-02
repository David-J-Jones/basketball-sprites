import {
  bodyFor,
  runStyleFor,
  jerseysForGame,
  lookFromFace,
  playerLook,
  teamById,
  TEAMS,
  WHITE_JERSEY,
} from './appearance';
import { faceFromSeed } from './faceArt';
import {
  CROSSOVER_STYLES, crossoverFor, dribbleAnim, HAND_SWITCH_MOVES, handAfter, handSwitch, hesitationFor, insideOutFor, shotFor, stealAnims,
} from './moves';
import { BODY_KEYS, FACIAL_HAIR, HAIR_COLORS, HAIR_STYLES, SKIN_TONES } from './features';
import { BODY_LOADERS } from './bodyData';
import { ALLEY_OOP_DUNKS, ALLEY_OOP_PASSES, catchDelay, FANCY_PASSES, FLASHY_LAYUPS, FLASHY_SHOTS } from './animController';
import { framesOf, headOverlay, loadBody, unloadBody, SPRITE_DATA as SPRITES } from './frames';
import type { AnimName } from './types';

describe('sprite look', () => {
  it('matches the headshot face for the same player id', () => {
    for (let id = 1; id <= 300; id++) {
      const face = faceFromSeed(id);
      const look = playerLook(id, 78, 215);
      expect(look.skinTone).toBe(SKIN_TONES[face.skin]);
      expect(look.hairColor).toBe(HAIR_COLORS[face.hairColor]);
      expect(look.hairStyle ?? 'bald').toBe(HAIR_STYLES[face.hair]);
      expect(look.facialHair ?? 'none').toBe(FACIAL_HAIR[face.facialHair]);
      expect(look).toEqual(lookFromFace(face, 78, 215));
    }
  });

  it('picks 7 height classes and 5 weight classes', () => {
    expect(bodyFor(72, 185)).toBe('h1-average');
    expect(bodyFor(74, 150)).toBe('h2-slim');
    expect(bodyFor(76, 205)).toBe('h3-average');
    expect(bodyFor(78, 205)).toBe('h4-lean');
    expect(bodyFor(79, 260)).toBe('h4-heavy');
    expect(bodyFor(80, 245)).toBe('h5-solid');
    expect(bodyFor(82, 240)).toBe('h6-average');
    expect(bodyFor(86, 300)).toBe('h7-heavy');
  });

  it('gives each player a stable run style that suits his body', () => {
    expect(runStyleFor(42, 'h4-average')).toBe(runStyleFor(42, 'h4-average'));
    const count = (body: Parameters<typeof runStyleFor>[1], style: string) =>
      Array.from({ length: 400 }, (_, i) => runStyleFor(i + 1, body)).filter((s) => s === style).length;
    expect(count('h7-heavy', 'run_power')).toBeGreaterThan(count('h1-slim', 'run_power'));
    expect(count('h1-slim', 'run_bounce')).toBeGreaterThan(count('h7-heavy', 'run_bounce'));
  });
});

describe('sprite data', () => {
  const anims = Object.keys(SPRITES.anims) as AnimName[];
  // the full set is large: every body is checked for frame counts, and the
  // per-frame checks run on the smallest, middle and largest builds (the
  // coverage script, tools/coverage_3d.py, checks every body in full).
  // <anim>@E is the same frames as <anim>, so it's checked through it.
  const drawn = anims.filter((a) => !a.endsWith('@E'));
  const SAMPLE = ['h1-slim', 'h4-average', 'h7-heavy'] as const;

  it('has every body, animation, hair style and facial hair', () => {
    expect(Object.keys(BODY_LOADERS).sort()).toEqual([...BODY_KEYS].sort());
    expect(SPRITES.headwear.slice(0, 3)).toEqual(['headband', 'wide_headband', 'tied_headband']);
    expect(SPRITES.headwear).toEqual(expect.arrayContaining(['top_hat', 'goat_head', 'fishbowl', 'propeller_hat_3']));
    expect(SPRITES.hairStyles).toEqual(HAIR_STYLES.filter((h) => h !== 'bald'));
    expect(SPRITES.facialHair).toEqual(FACIAL_HAIR.filter((h) => h !== 'none'));
    expect(anims).toEqual(expect.arrayContaining(['dunk_basic', 'run_power', 'guard_on_ball', 'celebrate']));
    const styles = SPRITES.hairStyles.length + SPRITES.facialHair.length + SPRITES.headwear.length;
    const badCounts: string[] = [];
    for (const body of BODY_KEYS) {
      const raw = loadBody(body).frames;
      for (const anim of anims) {
        if (raw[anim]?.length !== SPRITES.anims[anim].frameCount) badCounts.push(`${body} ${anim}`);
      }
      unloadBody(body);
    }
    expect(badCounts).toEqual([]);
    const bad: string[] = [];
    for (const body of SAMPLE) {
      for (const anim of drawn) {
        const frames = framesOf(body, anim);
        for (const f of frames) {
          if (!f.skin || !f.detail || (f.wear && f.wear.length !== SPRITES.wearRegions.length)
              || SPRITES.overlays[f.head[0]].length !== styles) bad.push(`${body} ${anim}`);
        }
        // shorts can be fully hidden on a frame (a deep crouch facing the
        // camera, the torso and ball over the hips), never for a whole anim
        if (!frames.some((f) => f.shorts)) bad.push(`${body} ${anim} (no shorts)`);
      }
      unloadBody(body);
    }
    expect(bad).toEqual([]);
  });

  it('draws hair on every frame for full styles', () => {
    const bad: string[] = [];
    for (const anim of drawn) {
      for (const f of framesOf('h4-average', anim)) {
        if (!headOverlay(f, 'afro')[0] || !headOverlay(f, 'crew')[1] || !headOverlay(f, 'headband')[0]) bad.push(anim);
      }
    }
    expect(bad).toEqual([]);
  });

  it('only references pieces and pages that exist', () => {
    const n = SPRITES.pieces.length;
    for (const [page] of SPRITES.pieces) expect(page).toBeLessThan(SPRITES.pages.length);
    for (const pair of SPRITES.overlayPairs) for (const r of pair) if (r) expect(r[0]).toBeLessThan(n);
    for (const set of SPRITES.overlays) for (const i of set) expect(i).toBeLessThan(SPRITES.overlayPairs.length);
    const bad: string[] = [];
    for (const body of SAMPLE) {
      for (const anim of drawn) {
        for (const f of framesOf(body, anim)) {
          for (const r of [f.skin, f.jersey, f.trim, f.detail, f.shorts, f.sock, f.shoe, f.sole, f.shirtHem,
            ...(f.wear ?? []), ...(f.prints ?? []), ...(f.shortsPrints ?? []), ...(f.shoePrints ?? []),
            ...(f.legPrints ?? []), ...(f.uniforms ?? [])]) {
            if (!r) continue;
            const [page, , , w, h] = r;
            if (!(page < SPRITES.pages.length) || !SPRITES.pageGroups[page].startsWith(body + '/') || !(w * h > 0)) {
              bad.push(`${body} ${anim}`);
            }
          }
        }
      }
      unloadBody(body);
    }
    expect(bad).toEqual([]);
  });

  it('keeps each animation group on its own pages', () => {
    const groups = new Set(SPRITES.pageGroups);
    // a load unit is one family of animations at one facing
    expect(groups.has('h4-average/walk_run@E')).toBe(true);
    expect(groups.has('h4-average/run_power@S')).toBe(true);
    expect(groups.has('h4-average/print_camo@NE')).toBe(true);
    expect(groups.has('h4-average/uniform_classic@N')).toBe(true);
    expect(groups.has('hair/afro@SE')).toBe(true);
    expect(SPRITES.anims.dunk_windmill.group).toBe('dunks_2@E');
    expect(SPRITES.anims['dunk_windmill@N' as AnimName].group).toBe('dunks_2@N');
    expect(SPRITES.anims.shoot_kick_fade.group).toBe('shot_kick@E');
    expect(SPRITES.anims.walk.group).toBe('walk_run@E');
    expect(SPRITES.anims.shoot.group).toBe('shots@E');
    expect(SPRITES.anims.pass.group).toBe('pass@E');
    // and the classic pack's group for the same animation
    expect(SPRITES.anims.walk.classicGroup).toBe('core');
    expect(SPRITES.anims.dunk_windmill.classicGroup).toBe('dunks');
    expect(SPRITES.anims.shoot.classicGroup).toBe('finish');
    expect(SPRITES.anims.steal.classicGroup).toBe('moves');
    expect(SPRITES.anims.stripped.classicGroup).toBe('moves_steal');
  });

  it('crossovers move the ball across the body', () => {
    for (const body of BODY_KEYS) {
      const up = framesOf(body, 'crossover_up').map((f) => f.ballDepth ?? 0);
      const down = framesOf(body, 'crossover_down').map((f) => f.ballDepth ?? 0);
      expect(up[0]).toBe(1);
      expect(up[up.length - 1]).toBe(-1);
      expect(down[0]).toBe(-1);
      expect(down[down.length - 1]).toBe(1);
      for (const move of HAND_SWITCH_MOVES) {
        const u = framesOf(body, handSwitch(move, -1)).map((f) => f.ballDepth ?? 0);
        const d = framesOf(body, handSwitch(move, 1)).map((f) => f.ballDepth ?? 0);
        expect([u[0], u[u.length - 1], d[0], d[d.length - 1]]).toEqual([1, -1, -1, 1]);
      }
      // the double crossover really goes across three times
      const dbl = framesOf(body, 'crossover_double_up').map((f) => Math.sign(f.ballDepth ?? 0)).filter((x) => x !== 0);
      expect(dbl.filter((x, i) => i > 0 && x !== dbl[i - 1]).length).toBe(3);
      // the inside-out fakes it toward the middle and keeps the ball in the same hand
      const io = framesOf(body, 'inside_out').map((f) => f.ballDepth ?? 0);
      expect(Math.min(...io)).toBeLessThan(0.5);
      expect(io[io.length - 1]).toBe(1);
      expect(framesOf(body, 'inside_out_far').map((f) => f.ballDepth ?? 0).pop()).toBe(-1);
      expect(framesOf(body, 'dribble_far').every((f) => (f.ballDepth ?? 0) < 0)).toBe(true);
      expect(framesOf(body, 'dribble_run_far').every((f) => (f.ballDepth ?? 0) < 0)).toBe(true);
    }
  });

  it('wins the ball on a successful steal, and the ball handler loses it', () => {
    const ev = SPRITES.anims.steal_success.events;
    expect(ev.poke).toBeLessThan(ev.loose);
    expect(ev.loose).toBeLessThan(ev.catch);
    expect(ev.catch).toBeLessThan(ev.secure);
    expect(ev.secure).toBeLessThan(ev.burst);
    for (const body of BODY_KEYS) {
      const won = framesOf(body, 'steal_success');
      expect(won[0].ball).toBeNull();                         // he doesn't have it to start
      expect(won[ev.poke].ball).not.toBeNull();
      expect(won[won.length - 1].ballDepth).toBe(1);         // and leaves dribbling with the near hand
      const lost = framesOf(body, 'stripped');
      expect(lost[0].ball).not.toBeNull();
      expect(lost.slice(SPRITES.anims.stripped.events.lose + 1).every((f) => f.ball === null)).toBe(true);
    }
  });

  it('has five flashy post moves, each with its moments and its own effects', () => {
    const ev = (n: string) => SPRITES.anims[n as AnimName].events;
    expect(ev('post_shimmy_fade').flipAt).toBeLessThan(ev('post_shimmy_fade').release);
    expect(ev('post_jump_hook').takeoff).toBeLessThan(ev('post_jump_hook').release);
    expect(ev('post_standing_dunk').takeoff).toBeLessThan(ev('post_standing_dunk').dunk);
    expect(ev('post_reverse_layup').fake).toBeLessThan(ev('post_reverse_layup').release);
    expect(ev('post_spin_reverse_dunk').spin).toBeLessThan(ev('post_spin_reverse_dunk').dunk);
    for (const n of ['post_shimmy_fade', 'post_jump_hook', 'post_standing_dunk', 'post_reverse_layup',
      'post_spin_reverse_dunk']) {
      expect(SPRITES.anims[n as AnimName].group).toBe('post_moves@E');    // their own load unit
      const frames = framesOf('h4-average', n as AnimName);
      expect(frames.some((f) => f.fx && (f.fx[0] || f.fx[1]))).toBe(true);     // the slash / trails are drawn
    }
  });

  it('has flashy shots, layups and passes with effects and a release flash', () => {
    const all = [...FLASHY_SHOTS, ...FLASHY_LAYUPS, ...FANCY_PASSES];
    expect(all.length).toBe(16);
    for (const { id } of all) {
      const a = SPRITES.anims[id];
      expect(a.events.release).toBeGreaterThan(0);
      expect(a.group).toMatch(/^(flash_shots|flash_layups|flash_passes)@E$/);
      const frames = framesOf('h4-average', id);
      expect(frames[a.events.release].ball).not.toBeNull();                 // the flash is on the ball
      const fx = frames[a.events.release].fx;
      expect(fx && fx[1]).toBeTruthy();                                       // the starburst, in front
      expect(frames.some((f) => f.fx && (f.fx[0] || f.fx[1]))).toBe(true);
      expect(frames[frames.length - 1].ball).toBeNull();                    // it's gone
    }
    for (const p of FANCY_PASSES) expect(SPRITES.anims[`${p.id}@N` as AnimName]).toBeDefined();   // passes at any angle
    expect(SPRITES.anims['shot_mid_fade@S' as AnimName]).toBeDefined();                          // every facing now
    expect(SPRITES.anims.layup_reverse_flash.events.flipAt).toBe(5);
  });

  it('has alley-oop lobs and finishes caught in the air', () => {
    for (const p of ALLEY_OOP_PASSES) expect(SPRITES.anims[p].events.release).toBeGreaterThan(0);
    for (const { id } of ALLEY_OOP_DUNKS) {
      const ev = SPRITES.anims[id].events;
      expect(ev.takeoff).toBeLessThan(ev.catch!);
      expect(ev.catch).toBeLessThan(ev.dunk!);
      const frames = framesOf('h4-average', id);
      expect(frames.slice(0, ev.catch).every((f) => f.ball === null)).toBe(true);   // no ball till the lob gets there
      expect(frames[ev.catch!].ball).not.toBeNull();
      expect(frames[ev.catch!].fx?.[1]).toBeTruthy();                                // the catch flash
      expect(catchDelay(id)).toBeCloseTo(ev.catch! / SPRITES.anims[id].fps);
      expect(SPRITES.anims[id].group).toBe('oops@E');
    }
  });

  it('has inbound passes and a free-throw routine with their moments', () => {
    const anim = (n: string) => SPRITES.anims[n as AnimName];
    expect(anim('inbound_hold').loop).toBe(true);
    expect(anim('inbound_slap').events.slap).toBeDefined();
    for (const n of ['inbound_pass_chest', 'inbound_pass_bounce', 'inbound_pass_overhead', 'inbound_lob']) {
      expect(anim(n).events.release).toBeGreaterThan(0);
      expect(anim(n).group).toBe('inbounds@E');
      expect(anim(n + '@N')).toBeDefined();                 // faces into the court from the baseline
      const frames = framesOf('h4-average', n as AnimName);
      expect(frames[0].ball).not.toBeNull();
      expect(frames[frames.length - 1].ball).toBeNull();   // the ball has been passed
    }
    expect(anim('ft_set').loop).toBe(true);
    expect(anim('ft_dribble').events.bounce).toBeLessThan(anim('ft_dribble').events.bounce3);
    expect(anim('ft_toss').events.toss).toBeLessThan(anim('ft_toss').events.catch);
    for (const n of ['ft_shot', 'ft_underhand']) {
      expect(anim(n).events.release).toBeLessThan(anim(n).events.holdStart);
      expect(anim(n).group).toBe('free_throws@E');
    }
    expect(anim('ft_lane_crash').events.go).toBeDefined();
  });

  it('marks the dunk moments', () => {
    expect(SPRITES.anims.dunk_basic.events.dunk).toBeDefined();
    expect(SPRITES.anims.dunk_athletic.events.dunk).toBeDefined();
    expect(SPRITES.anims.dunk_hang.events.hangStart).toBeLessThan(SPRITES.anims.dunk_hang.events.hangEnd);
  });
});

describe('jerseys', () => {
  it('has the 30 league teams plus white', () => {
    expect(TEAMS).toHaveLength(30);
    expect(new Set(TEAMS.map((t) => t.id)).size).toBe(30);
    expect(WHITE_JERSEY.jersey).toBeDefined();
  });

  it('puts the away team in white on a color clash', () => {
    // LA Cars and Toronto Sorries are both red
    const { away } = jerseysForGame(teamById('LAC'), teamById('TOR'));
    expect(away.jersey).toBe(WHITE_JERSEY.jersey);
    const other = jerseysForGame(teamById('CHA'), teamById('NO'));
    expect(other.away.jersey).toBe(teamById('NO').jersey);
  });
});

describe('direction helpers', () => {
  it('crosses up the screen to the far hand and down to the near hand', () => {
    expect(crossoverFor(-1)).toBe('crossover_up');
    expect(crossoverFor(2)).toBe('crossover_down');
    expect(handAfter('crossover_up')).toBe('far');
    expect(handAfter('crossover_down')).toBe('near');
  });

  it('picks crossover variants by style, all of them switching hands', () => {
    expect(crossoverFor(-1, 'wide')).toBe('crossover_wide_up');
    expect(crossoverFor(1, 'double')).toBe('crossover_double_down');
    expect(crossoverFor(1, 'classic')).toBe('crossover_down');
    for (const move of Object.values(CROSSOVER_STYLES)) {
      expect(handAfter(handSwitch(move, -1))).toBe('far');
      expect(handAfter(handSwitch(move, 1))).toBe('near');
    }
    expect(handAfter('inside_out')).toBeNull();
    expect(insideOutFor('far')).toBe('inside_out_far');
    expect(hesitationFor('near')).toBe('hesitation');
    expect(stealAnims(true)).toEqual({ defender: 'steal_success', handler: 'stripped' });
    expect(stealAnims(false)).toEqual({ defender: 'steal', handler: null });
    expect(handAfter('steal_success')).toBe('near');
  });

  it('picks the dribble for the ball hand', () => {
    expect(dribbleAnim('near', false)).toBe('dribble');
    expect(dribbleAnim('near', true)).toBe('dribble_run');
    expect(dribbleAnim('far', false)).toBe('dribble_far');
    expect(dribbleAnim('far', true)).toBe('dribble_run_far');
  });
});

describe('move helpers', () => {
  it('names hand-switch moves by screen direction', () => {
    expect(handSwitch('behind_back', -1)).toBe('behind_back_up');
    expect(handSwitch('between_legs', 1)).toBe('between_legs_down');
    expect(handAfter('behind_back_down')).toBe('near');
    expect(handAfter('between_legs_up')).toBe('far');
    expect(handAfter('shoot')).toBeNull();
  });

  it('picks hesitation, walking dribbles and moving shots', () => {
    expect(hesitationFor('far')).toBe('hesitation_far');
    expect(dribbleAnim('far', true, true)).toBe('walk_dribble_far');
    expect(shotFor(8)).toBe('shoot_pullup');
    expect(shotFor(-8)).toBe('shoot_fade');
    expect(shotFor(1)).toBe('shoot');
  });

  it('has every animation the helpers can return', () => {
    for (const name of ['walk_dribble', 'walk_dribble_far', 'hesitation_far', 'shoot_pullup', 'shoot_fade',
      'behind_back_up', 'behind_back_down', 'between_legs_up', 'between_legs_down']) {
      expect(SPRITES.anims[name as AnimName]).toBeDefined();
    }
  });
});
