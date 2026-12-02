import type { BodyKey, HairColorId, SkinToneId } from './features';

export type { BodyKey } from './features';

export type AnimName =
  | 'idle' | 'idle_hips' | 'idle_knees'
  | 'walk' | 'walk_dribble' | 'walk_dribble_far' | 'backpedal'
  | 'run' | 'run_upright' | 'run_power' | 'run_bounce' | 'run_start' | 'run_stop'
  | 'turn' | 'turn_run' | 'turn_dribble'
  | 'dribble' | 'dribble_run' | 'dribble_far' | 'dribble_run_far'
  | 'crossover_up' | 'crossover_down' | 'behind_back_up' | 'behind_back_down'
  | 'between_legs_up' | 'between_legs_down' | 'hesitation' | 'hesitation_far'
  | `crossover_${StyledCrossover}_up` | `crossover_${StyledCrossover}_down`
  | 'inside_out' | 'inside_out_far'
  | 'move_cross_up' | 'move_cross_down' | 'move_double_cross' | 'move_double_cross_far'
  | 'move_hesi_burst' | 'move_hesi_burst_far' | 'move_stepback' | 'move_stepback_far'
  | 'move_hesi_cross_up' | 'move_hesi_cross_down' | 'move_legs_triple_up' | 'move_legs_triple_down'
  | 'move_behind_back_up' | 'move_behind_back_down' | 'move_spin' | 'move_spin_far'
  | 'def_bite' | 'def_freeze' | 'def_stumble' | 'def_ankle_break' | 'def_get_up'
  | 'shoot' | 'shoot_pullup' | 'shoot_fade'
  | 'layup' | 'layup_finger_roll' | 'layup_euro'
  | 'dunk_basic' | 'dunk_athletic' | 'dunk_hang' | 'dunk_windmill' | 'dunk_tomahawk'
  | 'pass' | 'steal' | 'steal_success' | 'stripped' | 'block' | 'rebound'
  | 'screen_set' | 'screen_hold' | 'screen_contact'
  | 'defense_stance' | 'defense_slide' | 'defense_hands_up' | 'guard_on_ball'
  | 'celebrate' | 'point_up' | 'frustrated'
  | 'post_up' | 'post_hook' | 'post_fadeaway' | 'post_fade_one_leg' | 'spin_move'
  | 'post_shimmy_fade' | 'post_jump_hook' | 'post_standing_dunk' | 'post_reverse_layup' | 'post_spin_reverse_dunk'
  | 'inbound_hold' | 'inbound_slap' | 'inbound_pass_chest' | 'inbound_pass_bounce' | 'inbound_pass_overhead' | 'inbound_lob'
  | 'shot_mid_fade' | 'shot_kick_fade' | 'shot_turnaround_fade' | 'shot_stepback_three' | 'shot_sidestep_three'
  | 'layup_euro_flash' | 'layup_spin' | 'layup_double_clutch' | 'layup_reverse_flash' | 'layup_teardrop'
  | 'pass_behind_back' | 'pass_no_look' | 'pass_alley_oop' | 'pass_whip' | 'pass_oop_flip' | 'pass_oop_glass'
  | 'oop_dunk_one_hand' | 'oop_dunk_two_hand' | 'oop_dunk_windmill' | 'oop_dunk_360'
  | 'ft_set' | 'ft_dribble' | 'ft_toss' | 'ft_shot' | 'ft_underhand' | 'ft_lane_wait' | 'ft_lane_crash'
  | 'run_glide' | 'run_loose'
  | `dribble_${StyledDribble}` | `dribble_${StyledDribble}_far`
  | `dribble_run_${StyledDribble}` | `dribble_run_${StyledDribble}_far`
  | `shoot_${StyledShot}` | `shoot_${StyledShot}_pullup` | `shoot_${StyledShot}_fade`
  | 'layup_reverse' | 'layup_scoop' | 'layup_floater'
  | 'dunk_reverse' | 'dunk_two_hand' | 'dunk_cradle' | 'dunk_360_windmill'
  | 'dance_two_step' | 'dance_shimmy' | 'dance_robot' | 'air_guitar'
  | 'victory_flex' | 'victory_arms_up' | 'victory_bow' | 'victory_cool' | 'victory_roar';

/** The six run cycles; they all share one stride clock (see runStyleFor). */
export type RunStyle = 'run' | 'run_upright' | 'run_power' | 'run_bounce' | 'run_glide' | 'run_loose';

/** Dribble styles. 'classic' is dribble / dribble_run; the rest are dribble_<style>, dribble_run_<style>. */
export type DribbleStyle = 'classic' | 'low' | 'high' | 'rhythm' | 'protect';
type StyledDribble = Exclude<DribbleStyle, 'classic'>;

/**
 * Crossover styles. 'classic' is crossover_up / crossover_down; the rest are
 * crossover_<style>_up / _down. All of them switch hands the same way.
 */
export type CrossoverStyle = 'classic' | 'quick' | 'wide' | 'double' | 'hesi';
type StyledCrossover = Exclude<CrossoverStyle, 'classic'>;

/** Jump-shot styles. 'classic' is shoot / shoot_pullup / shoot_fade; the rest are shoot_<style>[_pullup|_fade]. */
export type ShotStyle = 'classic' | 'quick' | 'high' | 'kick' | 'push';
type StyledShot = Exclude<ShotStyle, 'classic'>;

export type ShotAnim = 'shoot' | 'shoot_pullup' | 'shoot_fade'
  | `shoot_${StyledShot}` | `shoot_${StyledShot}_pullup` | `shoot_${StyledShot}_fade`;
export type LayupAnim = 'layup' | 'layup_finger_roll' | 'layup_euro' | 'layup_reverse' | 'layup_scoop' | 'layup_floater';
export type DunkAnim = 'dunk_basic' | 'dunk_athletic' | 'dunk_hang' | 'dunk_windmill' | 'dunk_tomahawk'
  | 'dunk_reverse' | 'dunk_two_hand' | 'dunk_cradle' | 'dunk_360_windmill';

/** Hair styles drawn on the sprite (bald = no hair overlay). */
export type SpriteHairStyle =
  | 'buzz' | 'fade' | 'crew' | 'cornrows' | 'afro' | 'locs' | 'mohawk' | 'high_top' | 'twists' | 'curly' | 'flow'
  | 'waves' | 'spiky' | 'man_bun' | 'braids' | 'mullet' | 'pompadour' | 'frohawk' | 'side_part';
/** Facial hair drawn on the sprite (none = no overlay). */
export type SpriteFacialHair = 'stubble' | 'mustache' | 'goatee' | 'beard' | 'chinstrap' | 'long_beard';

/** [pieceIndex, x, y]: which atlas piece, and where its top-left sits in the frame. */
export type PieceRef = [piece: number, dx: number, dy: number];

/** [page, sx, sy, w, h]: where a piece lives on its atlas page (page pixels). */
export type PieceRect = [page: number, sx: number, sy: number, w: number, h: number];

/** A piece ready to draw: its atlas rect plus where its top-left sits in the frame. */
export type PlacedPiece = [page: number, sx: number, sy: number, w: number, h: number, dx: number, dy: number];

/** Full-color shirt prints for park-mode tees (see Outfit.shirt.print). */
export type ShirtPrint =
  | 'hawaiian' | 'tie_dye' | 'wave' | 'us_flag' | 'camo' | 'flames' | 'checker' | 'galaxy' | 'plaid'
  | 'retro_stripes' | 'polka_dots' | 'lightning' | 'suit_brown' | 'banana_top' | 'rocket_car_body' | 'hot_dog';

/** Headbands, drawn over the hair (see Outfit). */
export type HeadwearStyle = 'headband' | 'wide_headband' | 'tied_headband';

/** Hats (park-mode store items). Most hide the hair; the goat head hides the face too. */
export type HatStyle =
  | 'top_hat' | 'cap_forward' | 'cap_backward' | 'halo' | 'cat_ears' | 'fedora' | 'goat_head' | 'fishbowl'
  | 'propeller_hat' | 'rocket_car_top' | 'hot_dog_top';

/** Head overlays as stored in the sprite data (the propeller hat has 4 spin frames). */
export type SpriteHeadwear =
  | HeadwearStyle | Exclude<HatStyle, 'propeller_hat'>
  | 'propeller_hat_0' | 'propeller_hat_1' | 'propeller_hat_2' | 'propeller_hat_3';

/** Pants details drawn over the pants color. */
export type PantsStyle = 'parachute' | 'banana_peel' | 'rocket_car' | 'hot_dog';

/** Skin areas an outfit can cover, in the order of FrameData.wear. */
export type WearRegion =
  | 'sleeveShort' | 'sleeveLong' | 'armSleeveNear' | 'armSleeveFar' | 'wristband' | 'shortsLong' | 'sockTall'
  | 'pantsLong' | 'bootShaft' | 'bootTop';

export type FrameData = {
  skin: PlacedPiece | null;
  jersey: PlacedPiece | null;
  trim: PlacedPiece | null;
  detail: PlacedPiece | null;
  shorts: PlacedPiece | null;
  sock: PlacedPiece | null;
  shoe: PlacedPiece | null;
  sole: PlacedPiece | null;
  /** one mask per WearRegion (drawn over the skin only when the outfit covers it), or null */
  wear: (PlacedPiece | null)[] | null;
  /** one full-color piece per shirt print (SpriteData.prints order): torso and short sleeves */
  prints: (PlacedPiece | null)[] | null;
  /**
   * the waist cloth just under the jersey (a mask, tinted with the shirt
   * colour), so a tee reads as untucked over the shorts' waistband
   */
  shirtHem: PlacedPiece | null;
  /** one full-color piece per court collection (SpriteData.courtCollections order), over the shorts */
  shortsPrints: (PlacedPiece | null)[] | null;
  /** one full-color piece per court collection, over the sneakers */
  shoePrints: (PlacedPiece | null)[] | null;
  /** one full-color detail piece per pants style (SpriteData.legPrints order), drawn over the pants */
  legPrints: (PlacedPiece | null)[] | null;
  /** cowboy boots: [foot mask, shaft mask, heel/sole mask, detail], drawn over the legs */
  boots: [PlacedPiece | null, PlacedPiece | null, PlacedPiece | null, PlacedPiece | null] | null;
  /** two masks per uniform pattern (SpriteData.uniformPatterns order): accent, then accent2 */
  uniforms: (PlacedPiece | null)[] | null;
  /**
   * Dribble-button move effects: [behind the player (after-images, speed
   * lines, dust), over the player (the yellow ball slash)]. They can reach
   * past the frame edges, so don't clip the sprite.
   */
  fx: [PlacedPiece | null, PlacedPiece | null] | null;
  /** [overlay set, headX, headY]: hair / facial hair are placed at the head (see headOverlay) */
  head: [overlaySet: number, hx: number, hy: number];
  nearHand: [number, number];
  farHand: [number, number];
  /** where a held/dribbled ball should be drawn (ball centre), or null */
  ball: [number, number] | null;
  /**
   * Which side of the body the ball is on: +1 = near side (toward the
   * camera, lower on screen), 0 = centred in front, -1 = far side (away from
   * the camera, higher on screen). Draw the ball behind the player when < 0.
   */
  ballDepth: number | null;
  /** how far the feet are raised off the floor in this frame (baked jump) */
  lift: number;
};

/** How a frame is stored in spriteData.json; expand with frameData(). */
export type CompactFrame = [
  skin: PieceRef | null, jersey: PieceRef | null, trim: PieceRef | null, detail: PieceRef | null,
  head: [number, number, number], nearHand: [number, number], farHand: [number, number],
  ball: [number, number] | null, ballDepth: number | null, lift: number,
  shorts: PieceRef | null, sock: PieceRef | null, shoe: PieceRef | null, sole: PieceRef | null,
  wear: (PieceRef | null)[] | null, prints: (PieceRef | null)[] | null,
  shirtHem: PieceRef | null, shortsPrints: (PieceRef | null)[] | null, shoePrints: (PieceRef | null)[] | null,
  legPrints: (PieceRef | null)[] | null,
  boots: [PieceRef | null, PieceRef | null, PieceRef | null, PieceRef | null] | null,
  uniforms: (PieceRef | null)[] | null,
  fx: [PieceRef | null, PieceRef | null] | null,
];

/** One body's own pieces and frames (bodies/<body>.json, loaded on first use). */
export type BodyData = {
  pieces: PieceRect[];
  frames: Record<AnimName, CompactFrame[]>;
};

export type AnimInfo = {
  fps: number;
  loop: boolean;
  frameCount: number;
  /** load unit: "<family>@<facing>", e.g. "shots@SE" (a small set of pages per body) */
  group: string;
  /** the animation family ("shots", "core" families are idle, walk_run, dribble...) */
  family?: string;
  /** N, NE, E, SE or S (W, SW, NW are mirrors) */
  facing?: string;
  /** the classic side-on pack's group for the same animation (null for 360-only ones) */
  classicGroup?: string | null;
  /** named frame indices, e.g. { release: 4 } */
  events: Record<string, number>;
};

/** Positions and sizes are in frame pixels unless noted. */
export type SpriteData = {
  /** frame pixels per art pixel */
  scale: number;
  frameWidth: number;
  frameHeight: number;
  anchorX: number;
  anchorY: number;
  /** page sizes, in page pixels */
  pages: [w: number, h: number][];
  /** which body each page belongs to ('heads' = hair/facial hair, shared) */
  pageGroups: string[];
  /** frame pixels per page pixel (1 for detail pages, >1 for tint-mask pages) */
  pageScale: number[];
  /** shared pieces (hair, facial hair, headwear); body pieces are in BodyData */
  pieces: PieceRect[];
  /** hair styles, then facial-hair types, then headwear: the column order of each overlay set */
  hairStyles: SpriteHairStyle[];
  facialHair: SpriteFacialHair[];
  headwear: SpriteHeadwear[];
  /** what each piece of headwear hides ('hair', 'facial') */
  headwearHides: Partial<Record<SpriteHeadwear, ('hair' | 'facial')[]>>;
  legPrints: { id: PantsStyle; label: string }[];
  /** pants styles drawn over the outline layer (they bring their own edges) */
  legPrintsOver?: PantsStyle[];
  /** uniform patterns, in FrameData.uniforms order (two masks each: accent, accent2) */
  uniformPatterns: { id: UniformPattern; label: string }[];
  wearRegions: WearRegion[];
  /** court-collection designs, the order of each frame's shortsPrints / shoePrints */
  courtCollections: string[];
  prints: { id: ShirtPrint; label: string }[];
  /** league colors for shorts, socks, shoes and soles */
  defaultOutfit: { shorts: string; sock: string; shoe: string; sole: string };
  /** unique [mask, detail] overlay pieces, positioned relative to the head */
  overlayPairs: [PieceRef | null, PieceRef | null][];
  /** overlay sets: one overlayPairs index per style (-1 = nothing drawn) */
  overlays: number[][];
  frameFields: string[];
  /** idle height, sole to top of the head, per body */
  standingHeight: Record<BodyKey, number>;
  anims: Record<AnimName, AnimInfo>;
};

/** What a player looks like on court. Derive it with lookFromFace() / playerLook(). */
export type PlayerLook = {
  body: BodyKey;
  skinTone: SkinToneId;
  hairStyle: SpriteHairStyle | null;   // null = bald
  hairColor: HairColorId;
  facialHair: SpriteFacialHair | null; // null = clean-shaven
};

/** Team uniform patterns: two accent layers over the jersey and shorts (see teamUniforms). */
export type UniformPattern =
  | 'classic' | 'retro' | 'chest_band' | 'pinstripes' | 'chevron' | 'yoke' | 'fade' | 'two_tone' | 'spots'
  | 'skyline' | 'flames' | 'waves' | 'plaid' | 'lightning' | 'stars' | 'honeycomb';

export type JerseyColors = {
  jersey: string;
  trim: string;
  /** a team uniform pattern, drawn in accent / accent2 (ignored under a printed shirt) */
  pattern?: UniformPattern;
  accent?: string;
  accent2?: string;
};

/**
 * Park-mode cosmetics. Everything is optional; left out, a player wears the
 * league look (tank top, black shorts, white socks, grey shoes). The shirt's
 * colors are the `colors` (jersey / trim) passed to PlayerSprite.
 */
export type Outfit = {
  shirt?: {
    /** 'none' = tank top */
    sleeves?: 'none' | 'short' | 'long';
    /** defaults to the shirt color; a different color reads as a compression shirt under the top */
    sleeveColor?: string;
    /**
     * A printed tee (Hawaiian, tie-dye, US flag...). The print covers the
     * torso and short sleeves in its own colors; the collar and arm trim
     * still use `colors.trim`. Printed shirts always have at least short sleeves.
     */
    print?: ShirtPrint;
    /**
     * The shirt slowly cycles through the rainbow while you play (the
     * developer tee). period = seconds per full cycle (default 8). Pass
     * PlayerSprite's `time` so every frame gets the current color.
     */
    colorShift?: { period?: number; saturation?: number; lightness?: number };
    /** Developer-only animated shirt treatment; color is resolved at render time. */
    effect?: 'developer_neon';
  };
  /** 'pants' = full-length trousers (socks take the same color so the leg reads as one piece) */
  shorts?: { color?: string; length?: 'standard' | 'long' | 'pants'; style?: PantsStyle };
  socks?: { color?: string; tall?: boolean };
  /**
   * 'cowboy_boots': pointed-toe boots with a stacked heel and a stitched shaft
   * to mid-shin. color = the foot, topColor = the shaft (defaults to color),
   * sole = the heel and sole.
   */
  shoes?: { color?: string; sole?: string; style?: 'sneakers' | 'cowboy_boots'; topColor?: string };
  /** a hat; drawn instead of the headband. color tints caps, top hats, fedoras and cat ears */
  hat?: { style: HatStyle; color?: string } | null;
  headband?: { style: HeadwearStyle; color: string } | null;
  wristbands?: { color: string } | null;
  /** shooting sleeve on one arm (stays on that arm whichever way the player faces) */
  armSleeve?: { color: string; arm: 'right' | 'left' } | null;
};
