# Basketball Sprites

Pixel-art court sprites and headshots for the sim league. Both come from the same seeded `FaceSpec`, so a player's headshot and his in-game sprite always match.

![headshot and sprite match](previews/headshot_match.png)

![animations](previews/animations.png)

| | |
|---|---|
| ![jerseys](previews/jerseys.png) | ![bodies](previews/bodies.png) |
| ![looks](previews/looks.png) | ![headshots](previews/headshots.png) |

## What's included

**Court sprites** (side view, facing right)
- **35 bodies:** 7 height classes × 5 weight classes (`h1-slim` … `h7-heavy`).

  | Height class | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
  |---|---|---|---|---|---|---|---|
  | Height | ≤ 6'1" | 6'2"–6'3" | 6'4"–6'5" | 6'6"–6'7" | 6'8"–6'9" | 6'10"–6'11" | 7'0"+ |

  | Weight class | slim | lean | average | solid | heavy |
  |---|---|---|---|---|---|
  | BMI (703 × lbs / in²) | < 22.5 | < 24 | < 25.5 | < 27 | 27+ |

  The head is the same size on every body, so tall players look lanky and heavy players carry a gut. The game still scales each sprite by the player's real height. Cutoffs are in `palettes.json`.
- **30 league team jerseys + a white one** (see Team logos below), 5 skin tones, 20 hair styles (bald, buzz, fade, crew, cornrows, afro, locs, mohawk, high_top, twists, curly, flow, waves, spiky, man_bun, braids, mullet, pompadour, frohawk, side_part), 6 hair colors, 7 facial-hair options (none, stubble, mustache, goatee, beard, chinstrap, long_beard).
- **Faces on court** read at every skin tone: a white of the eye behind the pupil, a dark brow, the ear, a nose that sticks out past the profile, and the lips. Full facial hair has light strands, so a black beard still shows on the deepest skin tone.
- **New hair styles keep existing faces:** the eight newer styles come from one extra roll after the rest of the face, so about 1 in 4 players picks one up and everyone else looks exactly as before.
- **Signature styles** (see [Signature animations](#signature-animations)): 6 runs, 5 dribbles, 5 jump shots, 7 crossover moves, 6 layups and 8 dunks, meant to be picked per player.
- **Movement effects** (see [Movement effects](#movement-effects)): step dust, skid clouds, cut bursts, landing puffs and speed lines fired from the animation, plus optional afterimages, in `moveFx/`.
- **League look:** tank top in team colors tucked into long basketball shorts (straight legs, square hem), white socks, grey shoes. Legs taper from the hip to the knee, with a calf and a slim ankle.
- **Park-mode cosmetics** (see [Park mode](#park-mode-outfits-celebrations-ball-trails)): shirts (tank, tee, long sleeve, compression, and 12 printed tees: Hawaiian, tie-dye, wave, US flag, camo, flames, checkerboard, galaxy, plaid flannel, 70s stripes, polka dots, lightning bolt), a brown wedding-style suit with a white tie (`OUTFIT_PRESETS`), shorts (any color, standard, long or full-length trousers), socks (any color, tall tube socks), shoes (upper and sole colors), 3 headbands, wristbands and a shooting sleeve.
- **Store add-ons:** hats (top hat, ball cap forward and backwards, halo, cat ears, fedora, goat head, fishbowl with a goldfish, spinning propeller hat), parachute pants, cowboy boots.
- **Developer-only:** a color-shifting tee (`developer_tee`).
- **Celebrations:** air guitar, 3 dances and 5 victory poses.
- **Ball trails:** 11 animated effects (fire, laser, bubbles, money, lightning, rainbow, ice, smoke, stars, confetti, afterimage) in `ballTrails/`.
- **136 animations:** 5 defender reactions (`def_bite`, `def_freeze`, `def_stumble`, `def_ankle_break`, `def_get_up`), the 16 dribble-button moves (`move_cross`, `move_hesi_cross`, `move_legs_triple`, `move_behind_back` as `_up`/`_down`; `move_double_cross`, `move_hesi_burst`, `move_stepback`, `move_spin` and their `_far` versions), the signature styles and celebrations above, plus `post_up`, `post_hook`, `post_fadeaway`, `post_fade_one_leg`, `spin_move`, `run_upright`, `run_power`, `run_bounce`, `guard_on_ball`, `celebrate`, `point_up`, `frustrated`, `walk`, `walk_dribble`, `walk_dribble_far`, `backpedal`, `idle_hips`, `idle_knees`, `defense_stance`, `defense_slide`, `defense_hands_up`, `shoot_pullup`, `shoot_fade`, `layup_finger_roll`, `layup_euro`, `dunk_windmill`, `dunk_tomahawk`, `behind_back_up`, `behind_back_down`, `crossover_quick_up/down`, `crossover_wide_up/down`, `crossover_double_up/down`, `crossover_hesi_up/down`, `inside_out`, `inside_out_far`, `between_legs_up`, `between_legs_down`, `hesitation`, `hesitation_far`, `screen_set`, `screen_hold`, `screen_contact`, `steal_success`, `stripped`, `idle`, `run`, `run_start`, `run_stop`, `turn`, `turn_run`, `turn_dribble`, `dribble`, `dribble_run`, `dribble_far`, `dribble_run_far`, `crossover_up`, `crossover_down`, `shoot`, `layup`, `pass`, `steal`, `block`, `rebound`, `dunk_basic`, `dunk_athletic`, `dunk_hang`.
- **No ball, shadow or rim in the art.** Frames list where the ball and hands are.

**Headshots** (front view)
- `faceFromSeed(playerId)` → `FaceSpec`, then `faceSvg(face, id, jersey)` → one self-contained SVG, on the same 200×240 grid and square crop (`viewBox="12 24 176 176"`) as before.
- Drawn as 50×60 pixel art in the same style as the sprites. Every pixel is a crisp square, grouped into one `<path>` per color with `shape-rendering="crispEdges"`, so it stays sharp at any size.
- **Features:** 4 head shapes, 5 eye shapes, 5 noses, 4 mouths, 5 eye colors, brow weight, plus the same skin, hair and facial-hair options as the sprite. Shading follows the original face generator: brow and eye sockets, nose bridge, cheekbones, jawline and neck shadow, with strand highlights in the hair. The jersey uses the team color (navy if none) and can show a number.

## Team logos

![team logos](previews/logos.png)

30 retro pixel-art badges for the league's own teams, in **`integration/react-native/teamLogos/`**:

| File | What it is |
|---|---|
| `png/<ID>.png` | Full round badge, 512×512 |
| `png/<ID>_icon.png` | Icon only, transparent, 384×384 (scoreboards, small UI) |
| `svg/<ID>.svg` | Badge as crisp vector squares |
| `png/<ID>_retro.png`, `_simple.png`, `_current.png` | Alternate logos, 512×512 (see below); `svg/<ID>_<style>.svg` too |
| `teams.json` / `index.ts` | Ids, city, name, jersey and trim colors, plus `TEAM_LOGOS` / `TEAM_ICONS` / `TEAM_LOGO_STYLES` require maps |

```tsx
import { LEAGUE_TEAMS, TEAM_LOGOS } from './teamLogos';
<Image source={TEAM_LOGOS['PHX']} style={{ width: 64, height: 64 }} />
```

**Team colors live in `tools/generate_logos.py`.** Running `python3 tools/generate_logos.py` redraws the logos and also writes the same 30 teams into `playerSprites/palettes.json`, so jerseys always match the logos.

### Alternate logos

![logo styles](previews/logo_styles.png)

Every team also has three more logos built around the same icon, for menus, a team-select screen, or as unlockable cosmetics:

| Style | Look |
|---|---|
| `classic` | The round badge above, with the ribbon banner |
| `retro` | A vintage screen-print roundel around the franchise's **old-era image**: still the team's own mascot, drawn the old way (Chicago's whole cow, Brooklyn's mouse in its hole, Detroit's jalopy, DC's scales of justice, Charlotte's beehive...), printed in three faded inks in the team's colors, the city arched over the top, the name along the bottom, stars at the sides (long cities shorten: Philly, Nola, San Fran, L.A., S.A.) |
| `simple` | A monogram: the team's initial as a chunky block letter with a drop shadow on a plain team-color disc. Reads at tiny sizes (scoreboards, notifications) |
| `current` | A modern shield, two-tone with a diagonal split, holding the full icon flat-shaded, with a bold name bar hung under the point |

```tsx
import { teamLogo, LOGO_STYLES, LOGO_STYLE_LABELS } from './teamLogos';
<Image source={teamLogo('PHX', 'retro')} style={{ width: 64, height: 64 }} />   // 'classic' | 'retro' | 'simple' | 'current'
```

Each style is one function in `tools/generate_logos.py` (`retro_roundel`, `monogram`, `current_shield`). The old-era images are `r_<team>` functions listed in `RETRO_ICONS`; the current shield uses today's icon, and monogram letters live in `BIG`.

Three teams are placeholders because your list didn't cover them: **Cleveland Pierogies, Memphis Ribs and Toronto Sorries**. Orlando is the **Tourists**, because Mickey is still a Disney trademark. To rename or redraw a team, edit its row in `TEAMS` and its `icon_*` function, then rerun.

## Team uniforms (career mode)

![jersey cards](previews/uniforms.png)

Every league team has three uniforms plus three unlockable throwbacks, in **`integration/react-native/teamUniforms/`**:
- **Home:** light, in the team's colors.
- **Away:** the team color.
- **City edition:** themed on the city, with its own name, for example Phoenix "Desert Sunset", Chicago "Windy City", Miami "Vice Nights", Brooklyn "Swiss Cheese", Toronto "Lumberjack".

- **Throwbacks** (`retro70`, `retro80`, `retro90`): see below.

No two city editions are alike, and each team's six uniforms all differ.

**On court** a uniform is a jersey and trim color, shorts color, and one of 16 **uniform patterns** drawn in two accent colors over the jersey and shorts: classic side panels, retro hem stripes, chest band, pinstripes, chevron, contrast yoke, dithered fade, two-tone, spots, city skyline, flames, waves, plaid, lightning bolt, stars and honeycomb. Each pattern is a pair of tint masks per frame, in its own page group per body and facing (`<body>/uniform_<id>@<facing>`), so it only loads when a team wearing it is on court. Patterns are skipped under printed park-mode shirts.

![uniforms on court](previews/uniform_sprites.png)

**In menus** each uniform has a jersey card (`png/<ID>_<kind>.png`, 512 × 320): the front with the wordmark (team name at home, city away, the edition name for city), the team logo and a number, and the back with a big number.

```tsx
import { getUniform, uniformSprite, UNIFORM_CARDS } from './teamUniforms';

const u = getUniform('MIA', 'city')!;              // { name: 'Vice Nights', pattern: 'fade', jersey, trim, accent, accent2, shorts, wordmark }
const { colors, outfit } = uniformSprite(u);
<PlayerSprite look={look} colors={colors} outfit={outfit} anim="run" frame={f} x={x} y={y} scale={s} />
<Image source={UNIFORM_CARDS.MIA.city} style={{ width: 256, height: 160 }} />
```

### Throwback jerseys ('70s, '80s, '90s)

![throwback jersey cards](previews/retro_uniforms.png)

Three era editions per team (90 in all), made from the team's own jersey and trim colors so every team gets them:

| Kind | Name | Look | Patterns | Card lettering |
|---|---|---|---|---|
| `retro70` | '70s Throwback | Faded, warm team colors with cream; the city across the chest | retro hem stripes, chest band, yoke | Double outline |
| `retro80` | '80s Throwback | Clean, high contrast, saturated; white or the team color | pinstripes, two-tone, classic, chevron | Block drop shadow |
| `retro90` | '90s Throwback | Loud: a dark base, the team color bright, and a clashing neon (teal, purple, lime or hot pink) | lightning, flames, fade, chevron, waves, stars | Slanted |

Each team gets an era pattern it doesn't already wear at home, away or in its city edition. They use the existing on-court patterns, so they need no new sprite art.

They're **unlockable cosmetics**: `UNIFORM_UNLOCKS` marks home, away and city as unlocked by default and gives each throwback a label and a suggested way to earn it ('70s: win 10 games with the team, '80s: make the playoffs, '90s: win a title). The game decides what actually unlocks them:

```tsx
import { availableUniforms, getUniform, UNIFORM_UNLOCKS, RETRO_KINDS } from './teamUniforms';

const kinds = availableUniforms(save.unlockedThrowbacks[teamId]);   // ['home', 'away', 'city', 'retro90']
const u = getUniform(teamId, 'retro90')!;                            // name: "'90s Throwback"
```

To hand-design one team's throwback instead, add a row to `RETRO_OVERRIDES` in `tools/generate_uniforms.py` (same tuple as `T`).

To change a uniform, edit its row in `T` in `tools/generate_uniforms.py` and run it; it rewrites the cards, `uniforms.json`, `index.ts` and the previews. New patterns go in `UNIFORM_PATTERNS` in `generate_sprites.py` (a shirt function of height and position round the body, and a shorts function), which needs a sprite rebuild.

## Coach pop-up (menus)

![coach pop-up](previews/coach_popup.png) ![coach talking](previews/coach_talking.gif)

The coach is a front-view pixel portrait in the headshot style: an old-school coach with a ball cap, a team polo, a whistle on a red cord, grey sideburns and a grey mustache. He talks while his line types out (four mouth shapes), closes his mouth on the pauses after punctuation, and blinks when he's quiet. The cap and polo are tint masks, so he wears the team's colors. Everything is in **`integration/react-native/coach/`**.

```tsx
import { CoachPopup, coachMessage } from './coach';

<CoachPopup
  visible={showCoach}
  messages={coachMessage('more_minutes', { name: player.lastName, seed: game.id })}
  capColor={team.jersey}
  shirtColor={team.jersey}
  onClose={() => setShowCoach(false)}
/>
```

- **Box:** a retro dialog box slides up over the menu with the portrait on the left and a name plate. Tap once to finish the line, and again to go to the next message (pass an array) or close.
- **Lines:** `coachMessage(kind, { name, seed })` picks a line for `playing_well`, `more_minutes`, `starting_lineup`, `contract_extension`, `all_star`, `slump`, `bench` or `trade_rumors`. There are a few variants of each, and the same seed always gives the same line. You can also pass any text you like.
- **Font:** `fontFamily` takes your app's pixel font. It defaults to a monospace font.
- **Portrait only:** `<CoachPortrait size frame capColor shirtColor />` draws just the portrait, for anywhere else in the menus.

To change his look, edit `tools/generate_coach.py` and run it. It rewrites the images and `previews/coach*.png` / `.gif`.

## Media members (post-game interviews)

![reporters](previews/media_reporters.png)

15 reporters for the post-game press room, drawn like the coach: front-view headshots with the same five mouth frames (closed, small, open, wide, blink), so `coachFrame()` makes them talk while their question types out. There are TV sideline reporters with station mics, a TV anchor, radio hosts in headsets, a podcaster and a call-in host in headphones, beat writers and columnists, a stats analyst, a blogger, a magazine writer and an international correspondent. They're men and women, young and old, with every skin tone and a spread of hair, beards, glasses and clothes. Colours are baked in.

```tsx
import { ReporterPortrait, pickReporters, coachFrame } from '...';
const panel = pickReporters(gameId, 3);          // the same 3 faces for the same game
<ReporterPortrait id={panel[0].id} size={120} frame={coachFrame(t, talking)} />
<Text>{panel[0].name}, {panel[0].outlet}</Text>
```

`REPORTERS` lists id, name, outlet and role. Regenerate with `python3 tools/generate_media.py` (writes `integration/react-native/media/<id>.png`, `reporters.json`, `images.ts` and `previews/media_reporters.png`, `previews/media_talking.gif`).

## Files

Everything the app needs is in **`integration/react-native/playerSprites/`**, plus **`integration/react-native/ballTrails/`** for the ball effects.

| File | What it is |
|---|---|
| `palettes.json` | **Edit to change colors:** teams, skin tones, hair and eye colors, height/weight cutoffs. No regenerating needed. |
| `features.ts` | The option lists (skin tones, hair styles…) and body keys, shared by headshots and sprites. |
| `faceArt.ts` | `faceFromSeed`, `faceSvg`, `FaceSpec`, `BY_SKIN`. Replaces the app's current `faceArt.ts`. |
| `Headshot.tsx` | `<Headshot playerId size jersey />`, a thin `SvgXml` wrapper. |
| `appearance.ts` | `playerLook(id, heightIn, weightLbs)` / `lookFromFace()` for sprites, `bodyFor()`, teams, `jerseysForGame()`. |
| `PlayerSprite.tsx` | `<PlayerSprite>` plus `frameAt`, `scaleForHeight`, `frameToScreen`. |
| `moves.ts` | `crossoverFor(dy, style)`, `handSwitch()`, `handAfter()`, `insideOutFor()`, `dribbleAnim(hand, moving)`. |
| `animController.ts` | `PlayerAnimator`: picks animation, frame and facing from velocity, with smooth turns and transitions (see below). |
| `animStyles.ts` | Signature run / dribble / shot styles and crossover / layup / dunk bags (`STYLE_OPTIONS`, `defaultAnimStyles`). |
| `outfit.ts` | Park-mode outfits: `outfitTints()`, `COSMETICS` (lists for a locker screen). |
| `frames.ts` | `frameData`, `framesOf`, `headOverlay`, `loadBody`: read the compact frame data. |
| `*.test.ts` | Jest tests (see below). |
| `spriteData.*`, `bodyData.ts`, `bodies/*.json`, `atlas/*.png` | Generated. Don't edit by hand. |
| `ballTrails/` | `<BallTrail>`, `trailFrame`, `TRAILS`; one PNG strip per trail (generated). |
| `moveFx/` | `MoveFxEmitter`, `<MoveFx>`, `GhostTrail`, `<PlayerGhosts>`; one PNG strip per effect (generated). |

## How a face is generated

Same design as the app's current system:

1. The seed is the league player's numeric id. `rng(seed)` is mulberry32.
2. Skin tone is picked first (5 tones, weighted `[1, 1, 1.2, 1.3, 1.2]`).
3. Everything else is picked to suit that tone via the `BY_SKIN` table, which gives each tone its own odds for hair color, eye color, coily hair (0.15 → 0.95), nose and mouth. The deepest tone never gets blue/green eyes or blond/auburn hair.
4. Hair style has separate weights for coily and straight hair. Head shape and eyes are even odds. Facial hair leans toward none. Brow weight is 0.85–1.25.
5. Nothing is stored. The face is recomputed from the id every time.

This is a fresh implementation, so its random draws won't line up with the old `faceArt.ts`. **Existing players will get new faces**, but each one stays stable from then on.

## Smooth movement (no flicker)

When players, especially the AI, change direction a lot, flipping the sprite the instant `vx` changes sign makes them strobe. Restarting animations on every state change makes them pop. `PlayerAnimator` fixes both. Create one per player and call it every rendered frame:

```ts
const animator = new PlayerAnimator(initialFacing);   // once per player

// every frame (dt in seconds, velocity in court ft/s)
const { anim, frame, flip } = animator.update(dt, {
  vx, vy, hasBall,
  face,        // optional: keep facing this way (defender on the ball handler) -> backpedals instead of turning
  defending,   // optional: stance when still, slide when moving sideways, backpedal when giving ground
  tired,       // optional: idles with hands on knees
});
<PlayerSprite look={look} colors={colors} anim={anim} frame={frame} flip={flip} ... />

// one-off moves: they play once, then movement resumes
animator.play('shoot', towardBasket);  // optional facing, applied instantly
animator.play(crossoverFor(dy));       // the dribbling hand updates itself

// setting a screen: frozen in place (no turning, no running) until released
animator.hold('screen_hold', 'screen_set');
animator.play('screen_contact');       // when a defender runs into it
animator.release();                    // roll or pop out: movement resumes
```

- **Turns:** facing changes only after the new direction has held for `turnDelay` (0.15 s), and always through a turn animation:
  - `turn`: standing pivot;
  - `turn_run`: plant, skid and go the other way;
  - `turn_dribble`: turning with the ball, which bounces under him while he turns.

  Each turn passes through two square-on frames that mirror each other, and the flip happens between them (`events.flipAt`), so it doesn't read as a jump.
- **Start and stop:** `run_start` and `run_stop` play between standing and running. Both have hysteresis and a short minimum hold, so a player hovering around the run threshold doesn't flicker between idle and run.
- **Stride:** the classic `run` and `dribble_run` have a flight phase: the body sinks after each landing and is 2 px off the floor on every push-off, the torso tips into each push, and the arms pump harder. The run cycles are 12 frames at 18 fps (in-betweens generated from the key poses). `run`, `dribble_run` and `dribble_run_far` share one stride clock, so picking up or giving up the ball never restarts the legs. The stride speeds up and slows down with actual speed, so feet don't slide.
- **Tuning:** all thresholds are options: `runOn`, `runOff`, `turnSpeed`, `turnDelay`, `minHold`, `refSpeed`. The defaults assume feet per second.

If you drive animations yourself instead, keep the same rules: never flip `facing` directly from the sign of `vx`, and don't reset the frame counter when switching between run and dribble_run.

## Signature animations

Players can have their own run, dribble and jumper, and their own bag of crossovers, layups and dunks. `animStyles.ts` holds the whole catalog with names for a selection screen:

| Kind | Options (`STYLE_OPTIONS`) | Animations |
|---|---|---|
| Run | `run` Classic, `run_upright` Upright, `run_power` Power, `run_bounce` Bouncy, `run_glide` Glide, `run_loose` Loose | the id itself |
| Dribble | `classic`, `low`, `high`, `rhythm`, `protect` | `dribble_<style>`, `dribble_<style>_far`, `dribble_run_<style>`, `dribble_run_<style>_far` (classic = `dribble`, `dribble_run`…) |
| Jump shot | `classic`, `quick`, `high` (high release), `kick` (leg kick), `push` | `shoot_<style>`, `shoot_<style>_pullup`, `shoot_<style>_fade` (classic = `shoot`…) |
| Crossovers | `crossover` Classic, `crossover_quick` Snap, `crossover_wide` Killer, `crossover_double` Double, `crossover_hesi` Hesi cross, `behind_back`, `between_legs` | `<id>_up`, `<id>_down` (see below) |
| Layups | `layup`, `layup_finger_roll`, `layup_euro`, `layup_reverse`, `layup_scoop`, `layup_floater` | the id itself |
| Dunks | `dunk_basic`, `dunk_athletic`, `dunk_hang`, `dunk_windmill`, `dunk_tomahawk`, `dunk_reverse`, `dunk_two_hand`, `dunk_cradle`, `dunk_360_windmill` | the id itself |

```ts
// what the player picked, or body-suited defaults for everyone else (stable per id)
const styles: AnimStyles = saved ?? defaultAnimStyles(player.id, look.body);

const animator = new PlayerAnimator(facing, animatorOptions(styles)); // run + dribble styles automatic
animator.play(jumperFor(styles, speedTowardBasket), basketSide);      // set / pull-up / fade in his shot style
animator.play(pickCrossover(styles, dy));                             // random from his crossover bag, the hand updates itself
animator.play(pickLayup(styles), basketSide);                         // random from his layup bag
animator.play(pickDunk(styles), basketSide);
```

Every style keeps its classic version's frame count and event frames, so sim timing doesn't depend on the style. Examples: every jumper releases on frame 4, every running dribble bounces on frames 3 and 9, and every run is 12 frames on the shared stride clock. Layups and dunks list their own events in the table below. The one exception is `layup_floater`, which releases early, on frame 3. Walking with the ball uses `walk_dribble` for every style. Hand-switch moves (crossovers etc.) are drawn once and hand back to whatever dribble style the player uses.

### Crossover variety

![crossover showcase](previews/crossover_showcase.gif)

Every crossover goes near hand → far hand as `_up` and back as `_down`, like the classic one, so `handAfter()` and the animator's hand tracking work for all of them. They differ in look and timing, so a sim can pick by situation as well as by player:

| Move | Frames / fps | Events | What it looks like |
|---|---|---|---|
| `crossover` | 6 / 14 | `cross: 2`, `catch: 3`, `cutStart: 3` | Push it across in front, plant and cut |
| `crossover_quick` (Snap) | 5 / 18 | `cross: 2`, `catch: 3`, `cutStart: 3` | Tight and low, one short bounce under the body, small push-off. The fastest switch (0.28 s) |
| `crossover_wide` (Killer) | 7 / 14 | `jab: 1`, `cross: 3`, `catch: 4`, `cutStart: 4` | Jab step with the ball held out wide, sweep it low and far across the front, lunge out the other way |
| `crossover_double` (Double) | 11 / 17 | `cross: 2`, `cross2: 5`, `cross3: 7`, `catch: 8`, `cutStart: 8` | Across, back, and across again, square to the defender, then the cut |
| `crossover_hesi` (Hesi cross) | 8 / 14 | `hesi: 2`, `cross: 4`, `catch: 5`, `cutStart: 5` | Rise up tall to sell the stop, then drop and cross |
| `inside_out` / `inside_out_far` | 6 / 14 | `fake: 2`, `burst: 4` | Fake crossover: rolls the ball in toward the middle, dips the shoulders, then wraps it back out and bursts. **Keeps the same hand**; `insideOutFor(hand)` picks |

```ts
crossoverFor(dy);               // classic: 'crossover_up' | 'crossover_down'
crossoverFor(dy, 'wide');       // 'crossover_wide_up' | 'crossover_wide_down'
handSwitch('crossover_double', dy);
pickCrossover(styles, dy);      // one from the player's bag
animator.play(insideOutFor(animator.hand));
```

`defaultAnimStyles()` gives every player the classic crossover plus one or two more: small guards lean toward the snap, killer and double crosses, bigs get one extra move. `STYLE_OPTIONS.crossover` lists all seven hand-switch moves for a selection screen.

## Movement effects

![movement effects](previews/move_fx.png)

![movement showcase](previews/movement_showcase.gif)

`moveFx/` adds life around a moving player. `MoveFxEmitter` watches the animation the player is in and fires effects on the right frames, so they always line up with the art:

| Effect | When it fires |
|---|---|
| `dust_step` | Each push-off of a run or dribble run (frames 4 and 10 of the stride), above `stepDustSpeed` (9 ft/s). Walking is quiet |
| `dust_skid` | Planting: `run_stop`, `turn_run`, `turn_dribble` |
| `cut_burst` | Exploding out of a move: the `cutStart` / `burst` frame of every crossover, behind-the-back, between-the-legs, inside-out and hesitation |
| `land_puff` | The last frame of a jump (shots, layups, dunks, blocks, rebounds) |
| `speed_lines` | Rides behind a sprinter above `speedLinesOn` (17 ft/s), fading out below `speedLinesOff` (14) |
| `cross_swoosh` | **The cross:** colored air lines (magenta, cyan, gold with a white leading edge) whipping around the ball on each `cross` event: three on the double cross, the fake on the inside-out. Placed on the ball when you pass `ball` |
| `dunk_splash` | **A dunk:** a white flash at the rim, then a spiky comic splat in yellow with an orange core, and yellow drops flying out and falling. Fires by itself on the `dunk` frame of every dunk. Pass `rim` (its screen position) to burst right on it; otherwise it goes at the ball or the dunking hand. Draw `<MoveFx>` before the player so the splash sits behind him |
| `dunk_splash_<colour>` | **The same splash in a dunk's own colour** (white, red, blue, green, purple, orange, pink, yellow, cyan). The emitter picks it by itself from `DUNK_COLORS` (`dunkSplashFor(anim)`); anything not listed gets the yellow `dunk_splash`. |
| `impact_star` + `text_steal` | **A steal that worked:** a white-hot poke flash with a gold star burst at the ball, and a "STEAL!" pop-up over his head. Fires by itself on `steal_success`'s `poke` frame (a plain `steal` is a miss, so nothing) |
| `swat_burst` + `text_block` | **A block:** a shockwave ring, heavy rays and debris at the ball, and a "BLOCKED!" pop-up. `block` plays the same whether it connects, so call `fx.success('block', x, y, flip, scale, ballAt)` when the sim says it did |

Dust stays where it was kicked up; speed lines follow the player. Everything is mirrored for a player facing left, except the pop-up text, which always reads left to right. Pass `ball` in the input (its screen position) and the steal flash lands right on it.

```tsx
import { MoveFx, MoveFxEmitter, GhostTrail, PlayerGhosts } from './moveFx';

const fx = new MoveFxEmitter();       // once per player; options: thresholds, enabled per effect, maxEffects
const ghosts = new GhostTrail();      // optional afterimages

// every frame, after animator.update():
const effects = fx.update(dt, { x, y, anim, frame, flip, speed, scale });
const trail = ghosts.update(dt, { x, y, anim, frame, flip, speed });

<MoveFx effects={effects} />                                              {/* under the player */}
<PlayerGhosts trail={ghosts} ghosts={trail} look={look} colors={colors} scale={scale} />
<PlayerSprite look={look} colors={colors} anim={anim} frame={frame} x={x} y={y} scale={scale} flip={flip} />
```

- **Afterimages:** `GhostTrail` keeps up to `count` (3) past poses while the player is above `minSpeed` (16 ft/s), `spacing` (0.05 s) apart, fading from `opacity` (0.35). Each ghost is a full sprite, so save it for the ball handler on a break or a park-mode cosmetic.
- **Cost:** the eleven strips together are about 40 KB on disk; the swish is plain Views, no images and are required lazily. An emitter holds at most `maxEffects` (8) effects per player.
- **Ball swish:** `BallSwish` streaks the ball's path through every dribble move (each crossover, behind the back, between the legs, the inside-out). It's smoothed between sprite frames so it arcs, and it's thick and white-hot at the ball, then thins and fades through a color palette toward the tail. Presets in `SWISH_PALETTES`: `electric` (the default: white, cyan, violet, pink), `fire`, `rainbow`, `ice`, `classic` (plain white); or `teamSwish(jersey, trim)` for the team's colors. Draw `<BallSwishTrail>` after the player and before the ball:

  ```tsx
  const swish = new BallSwish({ palette: SWISH_PALETTES.fire });       // once per ball handler
  const segments = swish.update(dt, { anim, ball: ballScreenPos, scale });
  <PlayerSprite ... />
  <BallSwishTrail segments={segments} />
  <Ball ... />
  ```

  Options: `life` (0.3 s), `width` (5 sprite px at the ball), `opacity`, `smooth`. The palette would also make a nice store cosmetic, like the ball trails.
- **Shot callouts:** `fx.callout('open' | 'contested' | 'smothered', x, y, scale)` pops **WIDE OPEN!** (green), **CONTESTED!** (orange) or **SMOTHERED!** (red) over the shooter, the same bouncy pop-up as STEAL!. Call it at the jumper's `release` with the sim's shot-quality verdict:

  ```ts
  if (frame === anims[shot].events.release) fx.callout(sim.contest > 0.7 ? 'smothered' : sim.contest > 0.3 ? 'contested' : 'open', x, y, scale);
  ```
- **Success effects:** `fx.success('steal' | 'block', x, y, flip, scale, at?)`. `at` is the ball's screen position (it defaults to where the hand would be). Turn either part off with `enabled: { text_block: false }` etc.
- **By hand:** `fx.spawn('dust_skid', x, y, flip, scale)` for anything else (a charge, a dive for a loose ball). `fx.clear()` on a dead ball.
- **Showcase:** `python3 tools/preview_movement.py` redraws `previews/movement_showcase.gif` from the built atlas: a run, a sprint, a dribble drive into a killer crossover, and a plant / turn / stop.
- **Move showcases:** `python3 tools/preview_moves.py` redraws `previews/crossover_showcase.gif` (all eight hand-switch and fake moves against a defender who bites the wrong way) and `previews/drive_showcase.gif` (hesitation, killer cross, a tomahawk over a late help defender, the landing puff).
- **Art:** `tools/generate_move_fx.py` draws them (one `fx_<name>` function per effect) and rewrites `moveFx/` and `previews/move_fx.png` / `previews/move_fx/*.gif`.

## Park mode: outfits, celebrations, ball trails

### Outfits

Pass an `outfit` to `<PlayerSprite>`; anything left out keeps the league look. The shirt's colors are still `colors` (`jersey` / `trim`).

```tsx
const outfit: Outfit = {
  shirt: { sleeves: 'long', sleeveColor: '#26262c' },   // 'none' (tank) | 'short' (tee) | 'long'; other color = compression shirt
  // or a printed tee: shirt: { print: 'hawaiian' }      // see COSMETICS.prints for the list and labels
  shorts: { color: '#2c5fd6', length: 'long' },         // 'standard' | 'long' | 'pants' (trousers)
  socks: { color: '#f2f2f4', tall: true },              // tall = retro tube socks
  shoes: { color: '#26262c', sole: '#f2f2f4' },
  headband: { style: 'tied_headband', color: '#d62b2b' }, // 'headband' | 'wide_headband' | 'tied_headband'
  wristbands: { color: '#f2c230' },
  armSleeve: { color: '#f2f2f4', arm: 'right' },        // stays on that arm when the player turns around
};
<PlayerSprite look={look} colors={{ jersey: '#f2f2f4', trim: '#2c5fd6' }} outfit={outfit} ... />
```

### Store add-ons

```tsx
outfit={{
  hat: { style: 'top_hat', color: '#1c1c22' },              // top_hat | cap_forward | cap_backward | halo | cat_ears
                                                            // | fedora | goat_head | fishbowl | propeller_hat
  shorts: { color: PARACHUTE_COLORS.purple, style: 'parachute' },   // parachute pants: purple, pink, green, red (any tint)
  shoes: { style: 'cowboy_boots', color: '#5c2e14', topColor: '#c48a4a', sole: '#24160c' },  // foot, shaft, heel
}}
```

- **Hats** are head overlays like hair, so they're shared by every body and cost little memory (1–4 MB each when worn). `color` tints the cap, top hat, fedora, cat ears and the goat's fur, and `HAT_COLOR_OPTIONS` has six named colors for each of those for the store. The halo (glowing gold, no outline), fishbowl and propeller hat have their own colors. Every hat is shaded in three tones. The top hat's band is a light line over a dark stripe, so it shows on any hat color. A hat replaces the headband. `previews/hat_colors.png` shows them all.
- **Goat head:** it's drawn the same in every frame (one image, almost no memory), so an arm raised in front of the face passes behind it. The other hats are worked out per frame, so arms in front of the face still show.
- **What hats hide:** hats that sit on the head hide the player's hair, so an afro doesn't poke through a top hat. The goat head also hides facial hair. The halo and cat ears keep the hair. When arms go up behind the head (dunks, blocks), hats stay in front of the arms.
- **Propeller hat:** it spins (4 frames at `PROPELLER_FPS`), driven by PlayerSprite's `time`.
- **Parachute pants** are full-length pants in any color, with a detail layer drawn on top: nylon sheen, diagonal zippers, a knee seam and elastic cuffs.
- **Banana suit** (`OUTFIT_PRESETS` → `banana_suit`): a peeled banana. The shirt is the pale fruit with the ragged top edge of the peel at the waist (`print: 'banana_top'`). The pants are the peel: flaps hang from the waist and curl out past the legs front and back (pale inside edge, brown tips, drawn behind the arms), and strips run down the legs, splitting apart near the top, with ridges, brown speckles and the dark peel end at the ankles where the feet come out (`shorts: { style: 'banana_peel' }`).
- **Hot dog suit** (`OUTFIT_PRESETS` → `hot_dog`): a hot dog costume. The hat is a soft bun hood (`hat: { style: 'hot_dog_top' }`) with a big opening for the face, a pale edge round it and a mustard zigzag over the crown; it hides the hair but keeps facial hair. The shirt and pants are the body: toasted bun halves front and back, cut open on the inside, with the sausage and a mustard squiggle between them from the shoulders to mid-thigh (`shirt: { print: 'hot_dog' }`, `shorts: { style: 'hot_dog' }`). It's drawn over the outlines like the car, with the near arm in front. Below the bun the legs take the pants color (mustard-yellow tights in the preset). `previews/hot_dog_suit.png` shows it.
- **Rocket car** (`rocket_car`, a gift-only preset): wear all four pieces and you're a rocket-powered car standing on its tail. The hat is the nose (bumper on top, headlight, windshield). The shirt and pants are the body: a wide slab with side windows, a decal stripe, the underside skirt and a boost flame out of the tail. The front wheels are on the hands, so they dribble the ball, and the rear wheels are on the feet. The spokes turn as the legs move. It's a generic design, not a copy of any real game's car. Only players you grant it to get it: `presetsFor(isDeveloper, giftedPresetIds)`.
- **Cowboy boots** are their own layer over the legs (`FrameData.boots`, in `<body>/boots@<facing>` page groups that load only when someone wears them). They have a long pointed toe with a shine, a stacked riding heel, and a shaft that flares out to mid-shin with a V-dipped dark collar, pull tabs and a stitched seam. They're tinted in three parts: `color` is the foot, `topColor` the shaft (defaults to `color`), and `sole` the heel and sole. They go over the socks and trouser cuffs; tall socks still show above them.

### Developer tee

`developer_tee` is a plain tee that cycles through the rainbow as you play, every 8 s (`colorShift: { period }`). It's marked `exclusive: 'developer'`:

```tsx
const presets = presetsFor(account.isDeveloper);   // the developer tee only shows up for you
<PlayerSprite ... colors={dev.colors} outfit={dev.outfit} time={gameSeconds} />
```

Keep the "who is a developer" check on your server (by account id) so nobody can unlock it by editing the app. Any shirt can use `colorShift`, so the same effect can be a store item later if you change your mind. Pass `time` (game seconds) to PlayerSprite for animated cosmetics. Without it, they follow the wall clock and only update when the sprite re-renders.

**Complete looks** live in `OUTFIT_PRESETS`. `brown_suit` is a brown suit jacket with a white tie, shirt front and pocket square, matching brown trousers and brown dress shoes:

```tsx
const suit = OUTFIT_PRESETS.find((p) => p.id === 'brown_suit')!;
<PlayerSprite look={look} colors={suit.colors} outfit={suit.outfit} ... />
```

Every color is a tint, so any hex works; `COSMETICS` has option lists and a starter palette for a locker screen. How it works:
- **Shorts, socks, shoes and soles** are tint layers on every frame, like the jersey. The league defaults (`SPRITES.defaultOutfit`) reproduce the old fixed colors.
- **Sleeves, long shorts, tall socks, wristbands and the shooting sleeve** are small masks over skin areas (`FrameData.wear`, in `SPRITES.wearRegions` order), drawn only when worn. So they cost nothing to draw for players who don't wear them.
- **Printed shirts** are one full-color layer per print, drawn in the shirt's own coordinates (up the torso, across the chest). The pattern stays on the shirt through every animation and continues onto the short sleeves. A print always makes the shirt at least a tee. The collar and arm trim still use `colors.trim`. Each print has its own page groups per body and facing (`<body>/print_<id>@<facing>`, ~1.6 MB each), decoded only when someone with that body wears it. Add a print by writing a `print_<name>(u, v)` function in `tools/generate_sprites.py` and listing it in `PRINTS`. `previews/shirt_prints.png` shows them all.
- **Headbands** are head overlays like hair, drawn on top of the hair. They're shared by every body and cost almost no memory.
- `outfitTints(outfit, shirtColor, flip)` resolves an outfit to the layer tints if you need them outside `PlayerSprite`.

### Celebrations

| Animation | Frames | FPS | Loop | Notes |
|---|---|---|---|---|
| `air_guitar` | 8 | 10 | yes | Leaning back, fretting the neck, strumming, a windmill and a head-bang |
| `dance_two_step` | 8 | 8 | yes | Side-to-side two-step, arms swinging |
| `dance_shimmy` | 8 | 10 | yes | Fists at the chest, shoulder shimmy, knee bounce |
| `dance_robot` | 8 | 8 | yes | Stiff, snapping arm positions |
| `victory_flex` | 5 | 8 | no | Biceps flex; `hold: 4` |
| `victory_arms_up` | 5 | 8 | no | Arms up in a V; `hold: 4` |
| `victory_bow` | 5 | 6 | no | Bow to the crowd; `hold: 4` |
| `victory_cool` | 4 | 7 | no | Arms folded, leaning back; `hold: 3` |
| `victory_roar` | 5 | 8 | no | Wide stance, fists down, roar; `hold: 4` |

Victory poses end on their pose: play them with `animator.hold('victory_flex')` (or `hold('dance_robot')` for a dance) and `release()` when the celebration is over. They live in their own `celebrations@E` / `celebrations@S` load units, loaded only when one plays.

### The ball

`<Ball>` draws the basketball in the same pixel art as the players: shaded orange with a highlight, a glint and thin seams, spinning with backspin.

```tsx
import { Ball } from './ballTrails';

<Ball x={ballScreenX} y={ballScreenY} size={ballSpritePx} seconds={secondsSinceRelease} flip={movingLeft} />
<Ball x={ballScreenX} y={floorY} size={ballSpritePx} shadow />    // ground shadow
<Ball x={ballScreenX} y={ballScreenY} size={ballSpritePx} squash /> // the instant a dribble hits the floor
```

- **Size:** the strip is 16 spin frames (one full turn), then a squashed frame and a shadow. Each cell is 11 art px (33 px in the PNG), so `size = 11 × the player's screen px per art px` keeps it in scale with the sprites.
- **Spin:** it's backspin for a ball moving right; pass `flip` when it moves left. `fps` sets the spin speed (default 20, `0` = still).
- **Shared art:** the trails, the app icon and `sprites/ball.png` use the same ball. Previews are `previews/ball.png` and `previews/ball_spin.gif`.

### Ball trails

```tsx
import { BallTrail } from './ballTrails';

// while the ball is in the air, draw this instead of the ball (the ball is part of the image)
<BallTrail trail="fire" x={ballScreenX} y={ballScreenY} vx={ballScreenVx} vy={ballScreenVy}
           size={ballDiameterPx} seconds={secondsInAir} />
```

Each trail is an 8-frame loop with the ball (the same one as `<Ball>`) making one full turn of backspin at the front and the effect streaming out behind. `BallTrail` rotates it to the velocity, around the ball's centre. Trails: `fire`, `laser`, `bubbles`, `money`, `lightning`, `rainbow`, `ice`, `smoke`, `stars`, `confetti`, `afterimage`, plus `none` (just the spinning ball). `TRAILS[id].label` is the display name. Each strip is one small PNG (~0.1 MB decoded), required only when that trail is used. Redraw them with `python3 tools/generate_trails.py`.

## App icon

`integration/react-native/appIcon/` has the app icon, drawn from the same sprite: a player with an afro and a headband throwing down a one-hand dunk, with a sunburst behind the rim. Copy the files into the app's `assets/` and point `app.json` at them:

```json
{
  "expo": {
    "icon": "./assets/icon.png",
    "android": {
      "adaptiveIcon": {
        "foregroundImage": "./assets/adaptive-foreground.png",
        "backgroundImage": "./assets/adaptive-background.png"
      }
    },
    "web": { "favicon": "./assets/favicon.png" },
    "splash": { "image": "./assets/splash-icon.png", "resizeMode": "contain", "backgroundColor": "#18143a" }
  }
}
```

| File | Size | Use |
|---|---|---|
| `icon.png` | 1024 × 1024, opaque | iOS and default icon (the OS rounds the corners) |
| `adaptive-foreground.png` / `adaptive-background.png` | 1024 × 1024 | Android adaptive icon; the player and hoop sit inside the safe zone |
| `splash-icon.png` | 1024 × 1024, transparent | Splash screen |
| `favicon.png` | 48 × 48 | Web |

**Google Play feature graphic:** `appIcon/feature-graphic.png` (1024 × 500 PNG) is the icon's dunker throwing it down over a defender who's a step late, on the same sunburst with a hardwood floor. It has no text; add your app name in the Play listing, or ask to have a pixel-font title drawn in. Redraw it with `python3 tools/generate_feature_graphic.py`.

`previews/app_icon.png` shows it square, rounded, in Android's circle mask, and at home-screen sizes. Colors and the pose are at the top of `tools/generate_app_icon.py`; rerun it to redraw.

## 360-degree players

![facings](previews/360_prototype.gif)

Players turn all the way round. Every frame is drawn by a small 3D renderer (`tools/render3d.py`): the animations' joint angles become a 3D skeleton, set at any facing and ray-cast into pixel art with the same tags, outlines and tint layers as before. Hair, facial hair and hats are hand-built 3D geometry (`tools/hair3d.py`), so each style keeps its look from the front, back and every angle in between.

One complete 3D set covers everything: every animation, every facing and every layer, so the game can draw all of it from 3D and drop the old side-on pack.

- **5 facings, everything:** `E` (side-on), `SE`, `S` (facing the camera), `NE`, `N` (back to the camera). `W`, `SW` and `NW` are mirror images. Every animation has all 5, including shots, layups, dunks, posts, plays, defense, the defender reactions, every dribble-button move, the run, dribble and shot styles, the crossover variants, inbounds and free throws. Celebrations and moods (`celebrate`, `frustrated` and the celebrations group) have `E` and `S` only.
- **Names:** the classic names, with `@<facing>`: `shoot@SE`, `dunk_windmill@N`. `E` is `<anim>@E`, the same frames as the plain name `<anim>`, which also stays. fps, loop, frameCount and the named events match the classic pack one-to-one (`tools/data/classic_anims.tsv`), and they're the same at every facing. Hands, ball and `ballDepth` come from the 3D pose at each facing.
- **Load units:** each animation's `group` is `<family>@<facing>`, a small set of pages per body (`shots@SE`, `dunks_2@N`, `walk_run@E`), so the game decodes only the families and facings on screen. `family`, `facing` and `classicGroup` are in each anim's metadata (`classicGroup` is the classic pack's group for the same animation, e.g. `walk` → `core`). Families: `idle`, `walk_run`, `turns`, `dribble`, `dribble_run`, `walk_dribble`, `defense`, `shots`, `plays` (block, rebound, steal), `pass`, `screens`, `layups`, `layups_2`, `dunks`, `dunks_2`, `post`, `post_moves`, `moves`, `moves_double` / `_hesi` / `_inout` / `_quick` / `_wide` / `_steal`, one per dribble-button move (`move_spin`...), `defense_reactions`, `extras`, `celebrations`, the run, dribble and shot styles, `inbounds`, `free_throws`, `flash_shots`, `flash_layups`, `flash_passes` and `oops`. The outfit layers are grouped per facing: `<body>/print_<id>@<facing>`, `legprint_...`, `uniform_...`, `court_<design>@<facing>` and `boots@<facing>`, and the heads `hair/<style>@<facing>` (likewise `facial/` and `headwear/`).
- **Every layer at every facing:** skin, jersey, trim, detail, shorts, sock, shoe, sole, the wear masks, printed tees, leg prints, boots, every uniform pattern, the move effects, every hair, facial-hair and headwear style. Also the game's three store layers: `shirtHem` (the waist cloth under the jersey, tinted with the shirt colour), `shortsPrints` and `shoePrints` (the court collections in `courtCollections` order: sunset, glacier, after_hours).
- **Frame record:** the game's field order: skin, jersey, trim, detail, head, nearHand, farHand, ball, ballDepth, lift, shorts, sock, shoe, sole, wear, prints, shirtHem, shortsPrints, shoePrints, legPrints, boots, uniforms, fx. Wear has the game's 10 slots; the last two (`bootShaft`, `bootTop`, the old cowboy-boot regions) are always empty.
- **Hair shading matches the side view:** the 3D hair is re-balanced per style and body in the render step, so its detail layer shades and highlights like the side view's (no grey sheen on dark hair) and covers the scalp as much. See `tools/measure_hair_shading.py` (the before / after table for every style), `tools/calibrate_hair_shading.py` and `previews/hair_shading_check.png`.
- **Coverage:** `python3 tools/coverage_3d.py` lists every anim × facing × body, every head style × facing and every layer per facing, and anything missing.

```tsx
const out = animator.update(dt, { vx, vy, hasBall });   // vy: screen down = +
<PlayerSprite look={look} colors={colors} anim={out.anim} frame={out.frame} dir={out.dir} flip={out.flip} ... />
```

- **`out.dir`:** the facing from the full movement, up and down the court included. It turns 45 degrees every `dirStep` (0.05 s), so a player sweeps round through the angles instead of snapping, and it only changes above `dirSpeed`. Left / right reversals still play the turn animations.
- **`<PlayerSprite dir>`** picks the stored frames and the mirroring (`spriteAnim()`); leave `dir` out and everything works side-on as before.
- **Ball depth** still means toward / away from the camera, at every facing.
- **Dribble-button moves at an angle:** every `move_*` turns with the player. The take-off trail (after-images, speed lines, dust) streams away from the way he's going on screen: sideways from the side, slanted at an angle, up the screen when he drives at the camera. The spin's `turn` key rotates the body inside the animation (degrees added to the facing), so it spins properly at every facing.
- **Costumes in 3D:** the banana peel's flaps hang round the waist at every facing, the rocket car is a 3D body standing on its tail with wheels at the hands and feet and a boost flame, and the hot dog's bun wraps the legs. The goat head, rocket car and hot dog tops are the same overlay from every side.

## Directions: up/down, near/far

The camera sits on the near sideline, so moving **up the screen** means moving away from the camera and **down** means toward it. For a player facing right, his **left** side is up (the far side) and his **right** side is down (the camera side).

The sprites name things by screen side, not by left or right hand:

| Term | Meaning |
|---|---|
| **near hand** | The camera-side hand, drawn in front of the body. It's the player's right hand when facing right and his left hand when flipped to face left. |
| **far hand** | The other hand, drawn behind the body. |
| `crossover_up` | Ball goes near hand → far hand, and the player cuts **up** the screen. Facing right, that's a cross to his left. |
| `crossover_down` | Ball goes far hand → near hand, and the player cuts **down** the screen. |

These meanings hold whether or not the sprite is flipped, because flipping only mirrors left and right. You only need to track which hand has the ball (`'near'` or `'far'`):

```ts
// ball handler changes direction on screen (dy < 0 = up, away from the camera)
const anim = crossoverFor(dy);          // 'crossover_up' | 'crossover_down'
// start moving on events.cutStart; when it finishes:
hand = handAfter(anim);                 // 'far' after crossing up, 'near' after crossing down
const next = dribbleAnim(hand, moving); // dribble / dribble_run / dribble_far / dribble_run_far
```

Every frame has a `ballDepth` value from +1 (near side, toward the camera) through 0 (centred in front) to -1 (far side). Draw the ball **behind** the player when it's below 0, and nudge it down the screen by about `ballDepth × 4` art pixels so it sits on the right side of the body. The previews do exactly this.

## Dribble-button moves

![dribble moves](previews/dribble_moves.png)

![colored combos](previews/dribble_combos.png)

Over-the-top dribble moves for a dribble button, made to read at a glance on a phone. The ball whips side to side in wide, low arcs and leaves a **slash** behind it: yellow for the basic moves, and blue, red, purple or green for the combos (`DRIBBLE_MOVE_COLORS`). On the take-off frames the player leaves fading **after-images**, **speed lines** stream behind him, and **dust** kicks up off his push foot.

| Move | Animation (near hand / far hand) | What happens | Ends in |
|---|---|---|---|
| `cross` | `move_cross_up` / `move_cross_down` | yanks the ball back, whips it way out front, rips it across into the other hand, explodes forward | the other hand |
| `double_cross` | `move_double_cross` / `_far` | across and straight back, then explodes forward | same hand |
| `hesi` | `move_hesi_burst` / `_far` | stands up like a pull-up, freezes, drops the shoulder and explodes forward | same hand |
| `stepback` | `move_stepback` / `_far` | hard jab forward, then a big hop backward to make space (the trail streams out in front) | same hand |
| `hesi_cross` (**blue**) | `move_hesi_cross_up` / `_down` | hesitation, then the big crossover and the drive | the other hand |
| `legs_triple` (**red**) | `move_legs_triple_up` / `_down` | through the legs three times, each bounce popping with a red flash, then takes off | the other hand |
| `behind_back` (**purple**) | `move_behind_back_up` / `_down` | swings it way back behind him and dribbles away (the slash runs behind his body) | the other hand |
| `spin` (**green**) | `move_spin` / `_far` | a full 360, turned in 3D: plants, turns to the camera, shows his back on the way round inside green swirl rings and bursts out the way he was going, at any facing (no sprite flip needed) | same hand |

```ts
const anim = dribbleMoveAnim('cross', hand);   // which version to play for the ball hand
// on events.burstStart, give the player a burst of speed along burstDirection(anim) (1 forward, -1 back)
hand = handAfter(anim) ?? hand;                // then go back to dribbleAnim(hand, moving)
```

The effects are part of each frame (`FrameData.fx`: one piece behind the player, one over him), so `<PlayerSprite>` draws them with no extra code. They can reach up to 40 art px past the frame edge, so don't clip the sprite's container. The moves are in their own `dribble_moves` page group, so they cost nothing until one plays.

These work alongside `moveFx/` (the runtime effects). `MoveFx` adds its `cut_burst` puff on `cutStart`, which sits under the take-off trail. Its ball swish and `cross_swoosh` only follow the regular crossovers, so nothing gets drawn twice. Use the `move_*` moves for the dribble button, and the regular crossovers and their swish for everyday dribbling.

### Defender reactions

![defender reactions](previews/defense_reactions.png)

The defender gets beaten just as loudly, with yellow effects throughout: motion lines off his lunge, shock lines and a "!" over his head, sweat drops, wobble arcs around his legs, and on an ankle-breaker a floor impact (burst rays and dust) with dizzy stars circling his head.

| Animation | What happens | Events | Ends |
|---|---|---|---|
| `def_bite` | lunges at the ball, overreaches, spins off balance, scrambles back | `lunge: 1`, `beaten: 2`, `recovered: 6` | in his stance |
| `def_freeze` | jumps to contest a shot that never comes, lands flat-footed, dives back | `jump: 1`, `beaten: 3`, `recovered: 5` | in his stance |
| `def_stumble` | crossed up: his feet tangle and he windmills his arms to stay up | `lunge: 1`, `beaten: 2`, `recovered: 6` | in his stance |
| `def_ankle_break` | crossed so badly he falls: legs go out, lands on his seat, sits there dazed | `lunge: 1`, `beaten: 2`, `floor: 4`, `dazed: 6` | sitting on the floor |
| `def_get_up` | rolls onto a knee and pushes back up into his stance | `recovered: 4` | in his stance |

```ts
// when the move's cross (or the hesi's hesitate) event fires, react by how badly the sim says he got beat
defender.play(defenderReaction('cross', 'broken'));   // 'slight' | 'beaten' | 'broken'
// after def_ankle_break, hold the last frame as long as you like, then:
defender.play('def_get_up');
```

The effects are baked into the frames like the dribble moves', in `defense_reactions@<facing>` load units (the reactions turn with the defender now).

## Using it

```tsx
import { Headshot, PlayerSprite, PlayerAnimator, playerLook, runStyleFor, teamById,
         jerseysForGame, scaleForHeight, frameAt } from './playerSprites';

// roster screens
<Headshot playerId={player.id} size={64} jersey={{ jersey: team.jersey, trim: team.trim, number: player.number }} />

// game setup: look is cheap to recompute, or cache it per player
const look = playerLook(player.id, player.heightInches, player.weightLbs);
const animator = new PlayerAnimator(facing, { runStyle: runStyleFor(player.id, look.body) });
const jerseys = jerseysForGame(teamById(homeId), teamById(awayId));

// every frame
<PlayerSprite
  look={look}
  colors={isHome ? jerseys.home : jerseys.away}
  anim="dunk_athletic"
  frame={frameAt('dunk_athletic', secondsInState)}
  x={feetScreenX} y={feetScreenY}                     // bottom-centre anchor
  scale={scaleForHeight(look.body, onScreenHeightPx)}
  flip={facingLeft}
/>
```

- **The mismatch is fixed.** The sprite look now comes from `faceFromSeed(player.id)`, the same numeric seed as the headshot. The old `generateLook()` (hash of the id string) is gone.
- **Jumps:** shoot, layup, block, rebound and the dunks have a small hop drawn in. Pass `bakedLift={false}` if the sim raises players with `z`.
- **Post moves:** `animator.postUp(basketSide)` turns the player's back to the basket and loops `post_up` (backing down: low dribble, arm bar, bump steps). From there `play()` one of:
  - `post_hook`: steps back toward the basket and hooks it over his shoulder. Stays facing away.
  - `post_fadeaway`: the turnaround fader. Pivots to face the basket at `flipAt`, then rises leaning back.
  - `spin_move`: spins toward the basket at `flipAt` and comes out on a dribble (ends on the `dribble_run` pose).
  - `post_fade_one_leg`: the one-legged fade, off the far foot with the near knee up. It doesn't turn, so play it facing the basket: `play('post_fade_one_leg', basketSide)`.

  Any of these ends the post-up. `release()` ends it without a move. The shots drift up to 5 art pixels (toward the basket for the hook and spin, away for the fades), so move the player there in the sim as they play.
- **Steals:** `stealAnims(success)` gives both sides. On a miss the defender plays `steal` and the ball handler carries on. On a steal the defender plays `steal_success`, the ball handler plays `stripped` from the defender's `poke` event, and the ball is loose from `loose` to `catch` (draw it from the frames' ball point or let the sim own it). The lunge drifts up to 4 art pixels forward and comes back by the last frame; afterwards the defender is dribbling with the near hand, and `MoveFxEmitter` kicks up a burst as he pushes off.

  ```ts
  const { defender, handler } = stealAnims(sim.stealWorked);
  defenderAnimator.play(defender, towardBall);
  if (handler) handlerAnimator.play(handler);   // at defender's events.poke
  ```
- **Flashy post moves:** five more post moves with the dribble-button moves' effects, each in its own color (`FLASHY_POST_MOVES` has labels for a move list). `play()` any of them from a post-up like the others:

  | Move | Color | What happens | Events |
  |---|---|---|---|
  | `post_shimmy_fade` | purple | Shoulder shimmy, shimmy, a 3D pivot to the rim, then a fadeaway with the trail streaming out in front | `fake: 1`, `flipAt: 5`, `rise: 7`, `release: 9` |
  | `post_jump_hook` | blue | Big step across, knee drive, the ball sweeping overhead in a blue slash, flicked over the shoulder | `takeoff: 3`, `release: 5` |
  | `post_standing_dunk` | red | Drop step, pivot to the rim, two-foot crouch, explode into a two-hand power dunk and hang | `flipAt: 3`, `takeoff: 5`, `dunk: 7`, `hangStart/End: 8` |
  | `post_reverse_layup` | green | Up-and-under: pump fake, duck under, step through and flip a reverse layup back over the head | `fake: 1`, `takeoff: 4`, `release: 6` |
  | `post_spin_reverse_dunk` | yellow | A full 360 baseline spin in 3D with the swirl, then up with his back to the rim for a reverse dunk | `spin: 2`, `takeoff: 6`, `dunk: 8`, `hangStart/End: 9` |

  The turnarounds pivot in 3D (`turn`) and flip the sprite at `flipAt`, so there's no pop. The dunks fire the dunk splash on their `dunk` frame, and every jump lands with a dust puff (`MoveFxEmitter` does both on its own). They're drawn at all 5 facings, in their own load unit (`post_moves@<facing>`), loaded only when one plays.
- **Inbounds:** for passing it in after the ball goes out of bounds. The passer stands at the line and loops `inbound_hold` (ball overhead, scanning, a quick fake and a pump), plays `inbound_slap` to start the set play if you want one, then one of `INBOUND_PASSES`. Launch the ball on `release`. They all have the 3D facings, so from the baseline the passer can face up the court (`N`/`NE`) and from the sideline face across it.

  | Animation | Frames | FPS | Loop | Events |
  |---|---|---|---|---|
  | `inbound_hold` | 8 | 6 | yes | `fake: 2`. Ball over the head with both hands |
  | `inbound_slap` | 6 | 12 | no | `slap: 2`. Slaps the ball to start the play |
  | `inbound_pass_chest` / `inbound_pass_bounce` | 6 | 14 | no | `step: 1`, `release: 2` |
  | `inbound_pass_overhead` | 7 | 13 | no | `step: 2`, `release: 3`. Two-hand over the top |
  | `inbound_lob` | 7 | 12 | no | `dip: 1`, `release: 2`. Soft, high lob |
- **Free throws:** the shooter loops `ft_set` at the line, does a ritual (`ft_dribble`: three bounces, `ft_toss`: spins it up to himself), then shoots `ft_shot` (or `ft_underhand` for a granny shot). `FREE_THROW_ROUTINE` is the usual order. Launch on `release`; hold the follow-through by looping `holdStart`–`holdEnd` until the ball reaches the rim. Players on the lane loop `ft_lane_wait` and play `ft_lane_crash` on the shooter's `release`. Like everything else they're drawn at all 5 facings, so a camera that looks at the line from an angle works too.

  | Animation | Frames | FPS | Loop | Events |
  |---|---|---|---|---|
  | `ft_set` | 6 | 5 | yes | Feet set, ball at the waist, a breath |
  | `ft_dribble` | 12 | 11.43 | yes | `bounce: 2`, `bounce2: 6`, `bounce3: 10` |
  | `ft_toss` | 6 | 10 | no | `toss: 1`, `catch: 3` |
  | `ft_shot` | 10 | 12 | no | `gather: 0`, `rise: 2`, `release: 4`, `holdStart: 5`, `holdEnd: 7` |
  | `ft_underhand` | 8 | 12 | no | `gather: 1`, `release: 4`, `holdStart: 5`, `holdEnd: 6` |
  | `ft_lane_wait` / `ft_lane_crash` | 4 / 5 | 5 / 12 | yes / no | Crouched on the block; `go: 1` |

  Both sets are in their own load units (`inbounds@<facing>`, `free_throws@<facing>`), loaded only when a dead ball needs them.
- **Flashy shots, layups and passes:** sixteen more moves with the dribble-button effects (a colored ball slash, after-images, speed lines and dust). They also get a starburst where the ball leaves his hand on `release`, each in its own color. `FLASHY_SHOTS`, `FLASHY_LAYUPS` and `FANCY_PASSES` have the labels and colors for a move list. Call `fx.made(rimX, rimY, scale)` when the sim scores one to splash the rim like a dunk; jumps land with a dust puff on their own.

  | Move | Color | What happens | Events |
  |---|---|---|---|
  | `shot_mid_fade` | purple | Hard jab, gather, a big fade back with the trail streaming out in front | `jab: 1`, `gather: 2`, `rise: 4`, `release: 6` |
  | `shot_kick_fade` | pink | Fade off both feet, the near leg kicking out at the defender | `gather: 1`, `rise: 3`, `release: 5` |
  | `shot_turnaround_fade` | cyan | Back to the basket, a 3D turnaround through the front with the swirl, then the fade | `gather: 1`, `rise: 4`, `release: 6` |
  | `shot_stepback_three` | yellow | Jab, a big hop back behind the line, a deep jumper | `jab: 1`, `burst: 2`, `gather: 4`, `rise: 6`, `release: 8` |
  | `shot_sidestep_three` | orange | Jab, a hop sideways toward the camera (3D), then the jumper | `jab: 1`, `burst: 2`, `gather: 4`, `rise: 6`, `release: 8` |
  | `layup_euro_flash` | green | One long step toward the camera, back across the other way, up | `step: 1`, `step2: 2`, `takeoff: 3`, `release: 5` |
  | `layup_spin` | purple | Plants, a full 360 in 3D with the swirl, up for the layup | `spin: 1`, `takeoff: 5`, `release: 7` |
  | `layup_double_clutch` | blue | Up with it high, pulls it down in the air, switches to the far hand | `takeoff: 2`, `clutch: 4`, `release: 6` |
  | `layup_reverse_flash` | red | Under the rim and flipped back over the head off the glass; ends facing the other way | `takeoff: 2`, `flipAt: 5`, `release: 5` |
  | `layup_teardrop` | cyan | Early take-off and a soft, sky-high floater | `takeoff: 2`, `release: 4` |
  | `pass_behind_back` | purple | Wraps it round his back and whips it out the far side | `release: 3` |
  | `pass_no_look` | blue | Stares and turns one way, slings it behind him the other way | `look: 1`, `release: 3` |
  | `pass_alley_oop` | yellow | Two-hand dip and a high, floating lob | `dip: 1`, `release: 3` |
  | `pass_whip` | red | Winds it back by the hip and fires a one-hand bullet | `release: 3` |
  | `pass_oop_flip` | orange | One-hand flip lob on the move, scooped up off the hip | `release: 3` |
  | `pass_oop_glass` | cyan | A hard two-hand throw over the top, off the backboard | `step: 2`, `release: 3` |

  The passes have the 3D facings, so play them at any angle. For the no-look, face him with `noLookFacing(passDir)` (the opposite way) and send the ball toward `passDir`. The shots, layups and alley-oops have all 5 facings too, so a player can shoot or finish at an angle. They drift: the fades go 5-7 art px back, the step-back about 5 and the layups up to 5 forward, so move the player there in the sim as they play. They're in their own load units (`flash_shots`, `flash_layups`, `flash_passes`, `oops`, each `@<facing>`), loaded only when one plays.

- **Alley-oops:** a lob (`ALLEY_OOP_PASSES`: `pass_alley_oop`, `pass_oop_flip`, `pass_oop_glass`) and a finish caught in the air (`ALLEY_OOP_DUNKS`). The finisher runs in without the ball, explodes up at `takeoff` with the trail behind him, catches it at `catch` with a flash on the ball, and throws it down at `dunk`, where the dunk splash fires by itself. Start the finish `catchDelay(anim)` seconds before the lob arrives, so the catch lands on the ball.

  | Finish | Color | What happens | Events |
  |---|---|---|---|
  | `oop_dunk_one_hand` | yellow | One hand way above the rim, cocked back and flushed | `takeoff: 2`, `catch: 3`, `dunk: 5`, `hangStart/End: 6` |
  | `oop_dunk_two_hand` | red | Two hands on the catch, back behind the head, hammered down | `takeoff: 2`, `catch: 3`, `dunk: 5`, `hangStart/End: 6` |
  | `oop_dunk_windmill` | purple | Catches it high, a full windmill, slam | `takeoff: 2`, `catch: 3`, `dunk: 7` |
  | `oop_dunk_360` | green | Catches it, spins a full 360 in the air in 3D with the swirl, throws it down | `takeoff: 2`, `catch: 3`, `spin: 4`, `dunk: 7`, `hangStart/End: 8` |

- **Dunks in 3D:** each dunk has its own shape in the air, so they read apart at every facing (frame counts and events unchanged), and its own colour: the slash along the ball, after-images and speed lines off the floor and a starburst on the slam are in the frames, and `MoveFxEmitter` splashes the rim in the same colour on the `dunk` frame:

  | Dunk | Colour | What it does |
  |---|---|---|
  | `dunk_basic` | white | Off one foot, knee driven up, a quarter turn to the camera as he flushes it one-handed |
  | `dunk_two_hand` | red | Deep two-foot load, straight up with the knees tucked and elbows wide, hammered down |
  | `dunk_athletic` | blue | Superman: flies in from further out laid out flat, heels up, the ball stretched out in front (drifts about 9 art px forward) |
  | `dunk_hang` | green | Powers it down, then hangs on the rim and swings round to face the crowd |
  | `dunk_windmill` | purple | Opens up to the camera, legs split, the ball swung down past the knees, round the back and over the top |
  | `dunk_tomahawk` | orange | Rises arched like a bow with the knees folded behind, the ball cocked way back, then lunges into the chop |
  | `dunk_reverse` | pink | Baseline reverse: turns to run along the baseline (facing the bottom of the screen), carries past the rim and throws it down backward over his head. Move him along the baseline, past the rim, as it plays |
  | `dunk_cradle` | yellow | Knees up and a twist as the ball is rocked down by the knees, swung back up and slammed |
  | `dunk_360_windmill` | cyan | New: a full 360 in the air (3D, the swirl) while the arm windmills, slammed facing the rim |
- **Guarding:** pass `onBall: true` in the animator input for the defender on the ball handler. When he is defending and not moving he plays `guard_on_ball` (a low, active stance with hand jabs) instead of `defense_stance`.
- **Faces changed:** new hair and beard options were added to the seeded face generator, so an existing player id may now get a different headshot (and matching sprite) than before this update.
- **Dunks and the rim:** position the jump so `nearHand`/`farHand` at the `dunk` frame land on the rim. For `dunk_hang`, loop frames `hangStart`–`hangEnd` while he hangs, then play the rest.

| Animation | Frames | FPS | Loop | Events |
|---|---|---|---|---|
| `idle` | 4 | 6 | yes | |
| `run` | 12 | 18 | yes | |
| `post_up` | 8 | 9 | yes | Back to the basket; `bounce: 2`, `bounce2: 6` |
| `post_hook` | 8 | 12 | no | `gather: 0`, `takeoff: 2`, `release: 4` |
| `post_fadeaway` | 11 | 12 | no | `flipAt: 3`, `rise: 5`, `release: 7` |
| `post_fade_one_leg` | 9 | 12 | no | `gather: 0`, `rise: 2`, `release: 4` |
| `spin_move` | 8 | 14 | no | `flipAt: 4`, `bounce: 5` |
| `run_upright` / `run_power` / `run_bounce` / `run_glide` / `run_loose` | 12 | 17 / 19 / 18 / 17 / 17 | yes | Run-style variants; the animator uses `runStyle` in place of `run` |
| `dribble_<style>` / `_far` | 6 | 24 low, 13.33 high, 17.14 others | yes | `bounce: 3` |
| `dribble_run_<style>` / `_far` | 12 | 17.14 | yes | `bounce: 3`, `bounce2: 9` |
| `shoot_<style>` / `_pullup` / `_fade` | 8 | 15 quick, 12 others | no | `gather: 0`, `rise: 2`, `release: 4` |
| `layup_reverse` / `layup_scoop` | 8 | 12 | no | `gather: 0`, `takeoff: 2`, `release: 4` |
| `layup_floater` | 8 | 12 | no | `gather: 0`, `takeoff: 2`, `release: 3` |
| `dunk_reverse` / `dunk_two_hand` / `dunk_cradle` | 8 | 11 / 12 / 11 | no | `takeoff: 2`; `dunk: 5` / `4` / `6` |
| `dunk_360_windmill` | 10 | 13 | no | `takeoff: 2`, `spin: 3`, `dunk: 8`. A full spin in the air while windmilling, with the orange swirl and slash |
| `guard_on_ball` | 6 | 10 | yes | Defending the ball handler (`onBall: true`) |
| `celebrate` / `point_up` / `frustrated` | 8 / 6 / 6 | 12 / 8 / 6 | no | Reactions; `point_up` has `hold: 3` |
| `run_start` / `run_stop` | 3 / 5 | 14 | no | Standing ↔ running |
| `turn` / `turn_run` / `turn_dribble` | 6 | 16 | no | `flipAt: 3`: draw frames from 3 on facing the new way |
| `dribble` | 6 | 17.14 | yes | `bounce: 3` (0.35 s per bounce) |
| `dribble_run` | 12 | 17.14 | yes | `bounce: 3`, `bounce2: 9` |
| `dribble_far` / `dribble_run_far` | 6 / 12 | same | yes | Same as above, with the far hand |
| `crossover_up` / `crossover_down` | 6 | 14 | no | `cross: 2` (bounce in front), `catch: 3`, `cutStart: 3` |
| `shoot` | 8 | 12 | no | `gather: 0`, `rise: 2`, `release: 4` |
| `layup` | 8 | 12 | no | `gather: 0`, `takeoff: 2`, `release: 4`. Near hand |
| `pass` | 6 | 14 | no | `release: 3` |
| `steal` | 6 | 14 | no | `activeStart: 2`, `activeEnd: 4`. The swipe on its own (a miss) |
| `steal_success` | 11 | 14 | no | `poke: 3`, `loose: 4`, `catch: 6`, `secure: 8`, `burst: 9`. Swipe, poke it loose, dive and scoop, chin it, push out on the dribble (near hand) |
| `stripped` | 7 | 12 | no | `lose: 1`. The ball handler's side: ball knocked away, reaches after it, arms out |
| `block` | 6 | 10 | no | `takeoff: 1`, `activeStart: 2`, `activeEnd: 4` |
| `rebound` | 6 | 10 | no | `takeoff: 1`, `catch: 3` |
| `screen_set` | 4 | 12 | no | `set: 3`: jog in, plant a wide base, arms folded across the chest |
| `screen_hold` | 4 | 5 | yes | Braced screen stance (small breath) |
| `screen_contact` | 4 | 14 | no | `contact: 1`: absorbs the defender, back to the stance |
| `walk` | 12 | 12 | yes | Picked automatically below `sprintOn` speed; shares the stride clock with `run` |
| `walk_dribble` / `walk_dribble_far` | 12 | 11.43 | yes | Bringing it up the court; `bounce: 2, 6, 10` |
| `backpedal` | 8 | 10 | yes | Moving backward while facing forward |
| `idle_hips` / `idle_knees` | 4 | 4 | yes | Waiting (after `idleVariantAfter`) / tired (`tired: true`) |
| `defense_stance` / `defense_slide` | 4 / 8 | 6 / 12 | yes | Low hand at the ball, high hand up; slide = shuffle steps |
| `defense_hands_up` | 4 | 6 | yes | Contest, e.g. `animator.hold('defense_hands_up')` |
| `shoot_pullup` / `shoot_fade` | 8 | 12 | no | Moving shots: toward the basket / fading away. `shotFor(speedTowardBasket)` picks. `release: 4` |
| `layup_finger_roll` / `layup_euro` | 8 | 12 | no | `release: 4` / `release: 5` (euro swings the ball across the body) |
| `dunk_windmill` / `dunk_tomahawk` | 8 / 7 | 12 / 11 | no | `dunk: 6` / `dunk: 5` |
| `behind_back_up/down`, `between_legs_up/down` | 6 | 14 | no | Hand switches like the crossovers; `handSwitch(move, dy)` picks |
| `crossover_<quick/wide/double/hesi>_up/down`, `inside_out` / `_far` | 5–11 | 14–18 | no | Crossover variants; see [Crossover variety](#crossover-variety) |
| `hesitation` / `hesitation_far` | 6 | 12 | no | Rise to sell the stop, then `burst: 3`; same hand |
| `dunk_basic` | 8 | 12 | no | `gather: 0`, `takeoff: 2`, `dunk: 4`. One hand, like the layup |
| `dunk_athletic` | 8 | 11 | no | `gather: 0`, `takeoff: 2`, `dunk: 5`. Heels kicked up, both hands |
| `dunk_hang` | 8 | 10 | no | `gather: 0`, `takeoff: 2`, `dunk: 4`, `hangStart: 5`, `hangEnd: 6` |

## Memory

Each player is drawn from tinted layers: skin, any worn wear masks, jersey, trim, shorts, socks, shoes, soles, a crisp detail layer, then facial hair, hair and headband. That's 9 small `View`+`Image` pairs per player in the league look, and up to 20 with a full park outfit.

- **Masks** (the tinted parts) are stored at 2× and **detail** at 3×. A mask's soft edge always sits under the crisp outline, so it isn't visible.
- **Pages are split by body *and* animation group**, and hair / facial hair by style. React Native only decodes an image once something from it is drawn, so memory follows what's on court:

  | Page group (per body, mid-size body) | MB | Loaded when |
  |---|---|---|
  | `core`: idle, walk, run, dribbles, turns, defense, guarding | ~8.1 | always |
  | `run_upright` / `run_power` / `run_bounce` / `run_glide` / `run_loose` | ~0.8 each | a player with that run style runs |
  | `dribble_<style>` | ~2.7 each | a player with that dribble style has the ball |
  | `shot_<style>` | ~1.2 each | a player with that shot style shoots |
  | `layups` / `dunks` (all styles) | ~1.7 / ~3.3 | any layup / dunk plays |
  | `moves`: crossovers (all variants), inside-out, behind back, between legs, hesitation, screens, pass, steal | ~4.3 | one of them plays |
  | `finish`: classic jumpers, block, rebound | ~3.1 | one of them plays |
  | `extras`: celebrate, point_up, frustrated | ~0.6 | one of them plays |
  | `post`: post_up, hook, fadeaways, spin | ~3.4 | one of them plays |
  | `celebrations`: dances, victory poses | ~2.1 | one of them plays |
  | `hair/<style>`, `facial/<type>`, `headwear/<style>` (shared by all bodies) | 0.1–15 each | a player with that style is on court (locs ≈ 15, long beard ≈ 8, afro ≈ 8, most < 3.5, headbands < 0.3) |

  A typical game with ~7 distinct bodies starts around 65 MB and grows toward ~130 MB as moves and finishes get used. The outfit layers added about 10% to each group.
- **Knob:** `SCALE` in the generator is 3. `SCALE = 4` gives sharper outlines, for about 70% more body memory.
- **Data size:** the frame data is split. `spriteData.json` (~1.2 MB) holds what every body shares, and `bodies/<body>.json` (~0.65 MB each) holds one body's frames. Body files are required lazily, so only bodies actually drawn are parsed. Frames are stored as compact arrays and each hair / beard placement is stored once. Read them through `frameData(body, anim, i)` / `framesOf(body, anim)` and `headOverlay(frame, style)` from `frames.ts`. These return pieces ready to draw (`[page, sx, sy, w, h, dx, dy]`). The atlas PNGs are ~34 MB on disk (the shirt prints are about half of that), 1,929 pages.
- **Build:** the generator uses every CPU core. All 35 bodies take about 15 minutes on 4 cores. Pieces stay compressed and atlas pages are drawn and saved one at a time, so the build fits in about 8 GB of RAM.

## Tests

```bash
npx jest playerSprites ballTrails moveFx
```

The tests cover:
- the same seed gives the same face and SVG;
- 50 seeds give more than 45 distinct faces;
- the deepest skin tone never gets blue/green eyes or blond/auburn hair;
- the SVG is self-contained, with scoped `f<id>` ids and no `undefined`/`NaN`;
- every option of every feature draws;
- the sprite look matches the headshot;
- body classes are picked correctly;
- the sprite data covers every body × animation × hair × facial hair;
- every crossover variant, behind-the-back and between-the-legs moves the ball across the body, the double cross goes across three times, the inside-out fakes it and keeps the hand, and the direction helpers pick the right animation;
- movement effects: step dust only at a run, speed lines fade in and out with speed, skids on stops, bursts out of crossovers, mirrored dust for a player facing left, the per-player cap, and fading afterimages;
- `PlayerAnimator`: walk ↔ run keeps the stride, backpedal and defensive slides, idle variety, hand switches after every hand-switch move; jittery velocity never flips the sprite, real direction changes turn at `flipAt`, start/stop transitions play, the stride survives run ↔ dribble_run, and the run never skips a frame at 60 fps;
- jersey clashes switch the away team to white;
- every team has six distinct uniforms, the throwbacks are named by era, use their era's patterns and start locked, and every team has all four logo styles;
- signature styles resolve to real animations with the classic version's timing;
- outfits cover the right skin areas, a shooting sleeve stays on its arm through a flip, and every frame has the outfit layers and headbands;
- there are 3 dances and 5 victory poses, each ending on its hold frame;
- ball trails have labels, loop at their fps, and keep the ball centre at the front of the strip.

## Regenerating the sprite art

```bash
pip install pillow
python3 tools/generate_sprites.py      # ~30 min on 4 cores (every frame from the 3D renderer)
python3 tools/generate_trails.py       # the ball and its trails, a few seconds
python3 tools/generate_move_fx.py      # movement effects (dust, skids, speed lines), a second
python3 tools/generate_app_icon.py     # app icon, a second
python3 tools/generate_feature_graphic.py  # Play feature graphic, a second
python3 tools/generate_uniforms.py     # team uniforms: jersey cards and uniforms.json (after the sprites)
python3 tools/generate_coach.py        # the coach portrait for the menu pop-up
```

The first rewrites the atlas, `spriteData.*`, `bodyData.ts`, `bodies/`, and the sprite previews in `previews/` (including `outfits.png` and `headbands.png`). The second rewrites `ballTrails/` and `previews/trails.png` / `previews/trails/*.gif`.
- **Poses:** joint-angle tables such as `dunk_hang_frames()`, where 0° points down, 90° forward and 180° up.
- **Bodies:** `BASE_BODY` × `HEIGHT_CLASSES` / `WEIGHT_CLASSES`.
- **Side-view hair and facial hair:** pixel templates in `HAIR_STYLES` / `FACIAL_HAIR`; headbands in `HEADWEAR`.
- **Outfit areas:** skin tags carry wear regions (`skin0@sa.sb`, see `WEAR_REGIONS`) set in `draw_arm` / `draw_leg`.
- **Trails:** one `fx_<name>` function per effect in `tools/generate_trails.py`, drawn with a small particle helper that loops seamlessly.
- **Headshot art:** lives in `faceArt.ts`. There's nothing to regenerate there.
