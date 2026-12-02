import React, { memo } from 'react';
import { Image, View } from 'react-native';

import type { CoachFrame } from '../coach/lines';
import { REPORTER_IMAGES } from './images';
import { REPORTER_FRAMES } from './reporters';

export type ReporterPortraitProps = {
  /** which reporter (REPORTERS[i].id) */
  id: string;
  /** on-screen size in px (the art is square, 64 art px) */
  size: number;
  /** mouth frame; drive it with coachFrame() while the question types out */
  frame?: CoachFrame;
};

/** A reporter's portrait, in the coach's headshot style. */
export const ReporterPortrait = memo(function ReporterPortrait({ id, size, frame = 'closed' }: ReporterPortraitProps) {
  const i = Math.max(0, REPORTER_FRAMES.indexOf(frame));
  const source = REPORTER_IMAGES[id]?.();
  if (!source) return null;
  return (
    <View style={{ width: size, height: size, overflow: 'hidden' }} pointerEvents="none">
      <Image
        source={source}
        fadeDuration={0}
        style={{ position: 'absolute', left: -i * size, top: 0, width: size * REPORTER_FRAMES.length, height: size }}
      />
    </View>
  );
});
