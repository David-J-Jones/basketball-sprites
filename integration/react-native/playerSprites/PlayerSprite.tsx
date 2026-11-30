import React, { memo } from 'react';
import { Image, View } from 'react-native';

import { hairColor, skinColor } from './appearance';
import type { BodyKey } from './features';
import { frameData, headOverlay } from './frames';
import { developerNeonColor, outfitTints } from './outfit';
import { PAGES, SPRITES } from './spriteData';
import { spriteAnim, type Facing8 } from './directions';
import type { AnimName, JerseyColors, Outfit, PlacedPiece, PlayerLook } from './types';

export type PlayerSpriteProps = {
  look: PlayerLook;
  colors: JerseyColors;
  anim: AnimName;
  frame: number;
  /** screen position of the player's feet (the sprite's bottom-centre anchor) */
  x: number;
  y: number;
  /** screen px per frame px; use scaleForHeight() */
  scale: number;
  /** true when the player faces left */
  flip?: boolean;
  /**
   * 8-way facing (PlayerAnimator's `dir`). Movement and dribbling are drawn
   * from every side; other animations face left or right. When given, it
   * decides the frames and the mirroring (`flip` then only breaks the tie for
   * side-only animations seen straight from the front or back).
   */
  dir?: Facing8;
  /**
   * Jump frames (shoot, layup, block, rebound, dunks) have a small hop drawn
   * in. If the sim already raises the player off the floor (z), set this to
   * false so the hop isn't added twice.
   */
  bakedLift?: boolean;
  /** park-mode cosmetics; leave out for the league look */
  outfit?: Outfit;
  /**
   * Seconds of game time, for animated cosmetics (a color-shifting shirt,
   * the propeller hat). Defaults to the wall clock.
   */
  time?: number;
  /** Same as `time` (seconds on a continuous game clock); kept for the neon tee. */
  effectTime?: number;
};

type PieceProps = { piece: PlacedPiece | null; scale: number; tint?: string; offsetX?: number; offsetY?: number; opacity?: number };

/** One cropped piece of an atlas page, optionally tinted a flat color. */
const Piece = ({ piece, scale, tint, offsetX = 0, offsetY = 0, opacity = 1 }: PieceProps) => {
  if (!piece) return null;
  const [page, sx, sy, w, h, dx, dy] = piece;
  const [pageW, pageH] = SPRITES.pages[page];
  // mask pages are stored at lower resolution; k converts page px to frame px
  const s = SPRITES.pageScale[page] * scale;
  return (
    <View
      style={{
        position: 'absolute',
        left: dx * scale + offsetX,
        top: dy * scale + offsetY,
        width: w * s,
        height: h * s,
        overflow: 'hidden',
      }}
    >
      <Image
        source={PAGES[page]}
        fadeDuration={0}
        style={{
          position: 'absolute',
          left: -sx * s,
          top: -sy * s,
          width: pageW * s,
          height: pageH * s,
          tintColor: tint,
          opacity,
        }}
      />
    </View>
  );
};

/** Tight pixel-art glow: eight translucent copies around the shirt mask. */
const GlowPiece = ({ piece, scale, tint }: PieceProps) => {
  if (!piece) return null;
  const d = Math.max(1, SPRITES.scale * scale * 0.45);
  return <>{[
    [-d, 0], [d, 0], [0, -d], [0, d],
    [-d, -d], [d, -d], [-d, d], [d, d],
  ].map(([offsetX, offsetY], i) => (
    <Piece key={i} piece={piece} scale={scale} tint={tint} offsetX={offsetX} offsetY={offsetY} opacity={0.24} />
  ))}</>;
};

export const PlayerSprite = memo(function PlayerSprite({
  look,
  colors,
  anim: animIn,
  frame,
  x,
  y,
  scale,
  flip: flipIn = false,
  dir,
  bakedLift = true,
  outfit,
  time,
  effectTime,
}: PlayerSpriteProps) {
  // a facing picks the stored frames (and the mirroring) for that direction
  const { anim, flip } = dir ? spriteAnim(animIn, dir, flipIn) : { anim: animIn, flip: flipIn };
  const f = frameData(look.body, anim, frame);
  const t = time ?? effectTime ?? Date.now() / 1000;
  // the neon developer tee: full-spectrum hue cycle with a pixel glow around the shirt
  const neon = outfit?.shirt?.effect === 'developer_neon';
  const wear = outfitTints(outfit, neon ? developerNeonColor(t) : colors.jersey, flip, t);
  const sleeveShort = SPRITES.wearRegions.indexOf('sleeveShort');
  const sleeveLong = SPRITES.wearRegions.indexOf('sleeveLong');
  const facial = look.facialHair && !wear.hideFacial ? headOverlay(f, look.facialHair) : null;
  const hair = look.hairStyle && !wear.hideHair ? headOverlay(f, look.hairStyle) : null;
  const hairTint = hairColor(look);
  const band = wear.headwear ? headOverlay(f, wear.headwear.style) : null;
  const drop = bakedLift ? 0 : f.lift * scale;
  // team uniform pattern (not under a printed park-mode shirt)
  const uni = colors.pattern && wear.print === null && !neon
    ? SPRITES.uniformPatterns.findIndex((p) => p.id === colors.pattern)
    : -1;
  return (
    <View
      pointerEvents="none"
      style={{
        position: 'absolute',
        left: x - SPRITES.anchorX * scale,
        top: y - SPRITES.anchorY * scale + drop,
        width: SPRITES.frameWidth * scale,
        height: SPRITES.frameHeight * scale,
        transform: flip ? [{ scaleX: -1 }] : undefined,
      }}
    >
      {f.fx?.[0] && <Piece piece={f.fx[0]} scale={scale} />}
      {neon && <GlowPiece piece={f.jersey} scale={scale} tint={wear.shirt} />}
      {neon && f.wear && <GlowPiece piece={f.wear[sleeveShort]} scale={scale} tint={wear.shirt} />}
      {neon && f.wear && <GlowPiece piece={f.wear[sleeveLong]} scale={scale} tint={wear.shirt} />}
      <Piece piece={f.skin} scale={scale} tint={skinColor(look)} />
      {f.wear?.map((piece, i) =>
        wear.wear[i] ? <Piece key={i} piece={piece} scale={scale} tint={wear.wear[i]!} /> : null,
      )}
      <Piece piece={f.jersey} scale={scale} tint={wear.shirt} />
      <Piece piece={f.trim} scale={scale} tint={neon ? wear.shirt : colors.trim} />
      {wear.print !== null && <Piece piece={f.prints?.[wear.print] ?? null} scale={scale} />}
      <Piece piece={f.shorts} scale={scale} tint={wear.shorts} />
      <Piece piece={f.sock} scale={scale} tint={wear.sock} />
      <Piece piece={f.shoe} scale={scale} tint={wear.shoe} />
      <Piece piece={f.sole} scale={scale} tint={wear.sole} />
      {uni >= 0 && f.uniforms && (
        <>
          <Piece piece={f.uniforms[2 * uni]} scale={scale} tint={colors.accent ?? colors.trim} />
          <Piece piece={f.uniforms[2 * uni + 1]} scale={scale} tint={colors.accent2 ?? colors.trim} />
        </>
      )}
      {wear.legPrint !== null && !wear.legPrintOver && <Piece piece={f.legPrints?.[wear.legPrint] ?? null} scale={scale} />}
      <Piece piece={f.detail} scale={scale} />
      {wear.legPrint !== null && wear.legPrintOver && <Piece piece={f.legPrints?.[wear.legPrint] ?? null} scale={scale} />}
      {wear.boots && f.boots && (
        <>
          <Piece piece={f.boots[0]} scale={scale} tint={wear.boots[0]} />
          <Piece piece={f.boots[1]} scale={scale} tint={wear.boots[1]} />
          <Piece piece={f.boots[2]} scale={scale} tint={wear.boots[2]} />
          <Piece piece={f.boots[3]} scale={scale} />
        </>
      )}
      {facial && <Piece piece={facial[0]} scale={scale} tint={hairTint} />}
      {facial && <Piece piece={facial[1]} scale={scale} />}
      {hair && <Piece piece={hair[0]} scale={scale} tint={hairTint} />}
      {hair && <Piece piece={hair[1]} scale={scale} />}
      {band && <Piece piece={band[0]} scale={scale} tint={wear.headwear!.color} />}
      {band && <Piece piece={band[1]} scale={scale} />}
      {f.fx?.[1] && <Piece piece={f.fx[1]} scale={scale} />}
    </View>
  );
});

/** Frame index for an animation that has been playing for `seconds`. */
export function frameAt(anim: AnimName, seconds: number): number {
  const a = SPRITES.anims[anim];
  const i = Math.floor(Math.max(0, seconds) * a.fps);
  return a.loop ? i % a.frameCount : Math.min(i, a.frameCount - 1);
}

/** Length of one play-through of an animation, in seconds. */
export function animDuration(anim: AnimName): number {
  const a = SPRITES.anims[anim];
  return a.frameCount / a.fps;
}

/** Scale so the standing player is `screenHeightPx` tall (sole to top of head). */
export function scaleForHeight(body: BodyKey, screenHeightPx: number): number {
  return screenHeightPx / SPRITES.standingHeight[body];
}

/**
 * Convert a frame-local point (nearHand, farHand, ball from the frame data)
 * to a screen position, using the same x/y/scale/flip as the PlayerSprite.
 */
export function frameToScreen(
  point: [number, number],
  x: number,
  y: number,
  scale: number,
  flip = false,
): { x: number; y: number } {
  const dx = (point[0] - SPRITES.anchorX) * scale;
  return { x: x + (flip ? -dx : dx), y: y + (point[1] - SPRITES.anchorY) * scale };
}
