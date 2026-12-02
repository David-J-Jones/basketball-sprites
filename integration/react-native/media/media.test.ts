import fs from 'fs';
import path from 'path';

import { pickReporters, REPORTERS, REPORTER_FRAMES, reporterById } from './reporters';

describe('media members', () => {
  it('has 15 different reporters, each with a name, outlet, role and a frame strip', () => {
    expect(REPORTERS).toHaveLength(15);
    expect(new Set(REPORTERS.map((r) => r.id)).size).toBe(15);
    expect(new Set(REPORTERS.map((r) => r.outlet)).size).toBe(15);
    for (const r of REPORTERS) {
      expect(r.name && r.outlet && r.role).toBeTruthy();
      const png = fs.readFileSync(path.join(__dirname, `${r.id}.png`));
      expect(png.readUInt32BE(16)).toBe(256 * REPORTER_FRAMES.length);   // width: the 5 frames side by side
      expect(png.readUInt32BE(20)).toBe(256);
    }
    expect(REPORTER_FRAMES).toEqual(['closed', 'small', 'open', 'wide', 'blink']);
  });

  it('picks a stable, different panel for each game', () => {
    const a = pickReporters(1, 3);
    expect(a).toHaveLength(3);
    expect(new Set(a.map((r) => r.id)).size).toBe(3);
    expect(pickReporters(1, 3)).toEqual(a);
    const panels = new Set(Array.from({ length: 20 }, (_, s) => pickReporters(s, 3).map((r) => r.id).join()));
    expect(panels.size).toBeGreaterThan(10);
    expect(reporterById('walt_pruitt')?.outlet).toBe('The Daily Ledger');
  });
});
