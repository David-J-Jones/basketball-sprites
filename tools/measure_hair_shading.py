#!/usr/bin/env python3
"""Hair / facial-hair shading: how much the untinted detail layer darkens
and lightens each style, side-on (classic 2D renderer) vs 360 (3D renderer).

The game tints the hair mask with the player's hair colour, then draws the
detail layer on top untinted, so a light detail pixel lightens the hair
whatever its colour (a grey sheen on black hair). Per style:

  dark  = sum(alpha * (1 - luminance)) over the detail layer / mask area
  light = sum(alpha * luminance)       over the detail layer / mask area

alpha in 0..1, luminance = Rec. 709 of the detail colour in 0..1, mask area
= sum of mask alpha over the shipped (MASK_RES) mask texels / MASK_RES^2,
i.e. in frame pixels. Layers are built exactly the way the export builds
them (overlay_layers / to_mask_res) and summed over a set of poses (POSES):
side-on with the classic renderer, and with the 3D renderer at E, SE, S,
NE and N.

Also cover = mean mask alpha (1 = opaque; lower = the scalp shows through,
which also makes dark hair look lighter).

Targets (per style): 360 light at or below classic light (about zero for
buzz); 360 dark within +-10% of classic dark; 360 cover no more than 0.03
under classic cover.

Run:  python3 tools/measure_hair_shading.py            # 360 as rendered now
      python3 tools/measure_hair_shading.py --raw      # without the calibration (render3d.HAIR_CAL)
      python3 tools/measure_hair_shading.py --body h7-heavy --csv out.csv
Exits 1 if any style is outside the target.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_sprites as G  # noqa: E402
import render3d as R3  # noqa: E402

R3.G = G
POSES = [("idle", 0), ("idle", 2), ("run", 0), ("run", 3), ("run", 6), ("dribble", 0), ("dribble_run", 3),
         ("walk", 4), ("shoot", 0), ("shoot", 2), ("shoot", 4), ("defense_stance", 0), ("defense_slide", 2),
         ("layup", 3), ("crossover_up", 2)]
FACINGS = ("E", "SE", "S", "NE", "N")
DARK_TOL = 0.10
BUZZ_LIGHT_MAX = 0.005


def styles():
    return [("hair", s) for s in G.HAIR_STYLES] + [("facial", f) for f in G.FACIAL_HAIR]


def lum(c):
    return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255.0


def layer_stats(mask, detail):
    """(dark, light, area, texels) sums for one overlay pair as the export ships it."""
    area = sum(c[3] for c in mask.values()) / 255.0 / (G.MASK_RES * G.MASK_RES)
    dark = sum(c[3] / 255.0 * (1 - lum(c)) for c in detail.values())
    light = sum(c[3] / 255.0 * lum(c) for c in detail.values())
    return dark, light, area, len(mask) / (G.MASK_RES * G.MASK_RES)


def ratios(acc):
    """dark, light (per mask area) and cover (mean mask alpha: 1 = opaque, lower = scalp shows through)."""
    a = max(acc[2], 1e-9)
    return acc[0] / a, acc[1] / a, acc[2] / max(acc[3], 1e-9)


class Sampler:
    """Caches the plain frames, so a style can be re-measured quickly."""

    def __init__(self, body=None):
        G.use_body(body or G.MID_BODY)
        fns = {n: fn for n, fn, *_ in G.ANIMS}
        self.poses = [fns[a]()[i] for a, i in POSES]
        self.flat = [G.render(p) for p in self.poses]
        self.frames = [(R3.render_compat(p, G.DIR_YAW[f])) for p in self.poses for f in FACINGS]
        self._classic = {}

    def classic(self, slot, s):
        if (slot, s) not in self._classic:
            acc = [0.0] * 4
            for pose, (bald, _) in zip(self.poses, self.flat):
                styled, _ = G.render(pose, style=s) if slot == "hair" else G.render(pose, facial=s)
                m, d = G.overlay_layers(bald, styled, slot, "classic/" + s)
                acc = [a + v for a, v in zip(acc, layer_stats(m, d))]
            self._classic[(slot, s)] = ratios(acc)
        return self._classic[(slot, s)]

    def r360(self, slot, s):
        acc = [0.0] * 4
        for bald, info in self.frames:
            styled = info["restyle"](s, None) if slot == "hair" else info["restyle"](None, s)
            m, d = G.overlay_layers(bald, styled, slot, "360/" + s)
            acc = [a + v for a, v in zip(acc, layer_stats(m, d))]
        return ratios(acc)


def light_target(s, classic_light):
    return BUZZ_LIGHT_MAX if s == "buzz" else classic_light


COVER_TOL = 0.03


def verdict(s, cd, cl, td, tl, cc=None, tc=None):
    bad = []
    if cc is not None and tc < cc - COVER_TOL:
        bad.append("see-through %.2f < %.2f" % (tc, cc))
    if tl > light_target(s, cl) + 0.0005:
        bad.append("light")
    if (cd > 0 and abs(td - cd) / cd > DARK_TOL + 1e-9) or (cd == 0 and td > 0.005):
        bad.append("dark %+.0f%%" % (100 * (td - cd) / cd) if cd > 0 else "dark")
    return "ok" if not bad else "FIX " + ", ".join(bad)


def table(sampler):
    rows = []
    for slot, s in styles():
        cd, cl, cc = sampler.classic(slot, s)
        td, tl, tc = sampler.r360(slot, s)
        rows.append((slot, s, cd, cl, td, tl, cc, tc))
    return rows


def summary(args):
    """Every body: the styles outside the target, then the worst deviation."""
    n_bad, worst_dark, worst_light = 0, (0.0, ""), (0.0, "")
    for body in G.BODIES:
        for slot, s, cd, cl, td, tl, cc, tc in table(Sampler(body)):
            v = verdict(s, cd, cl, td, tl, cc, tc)
            if v != "ok":
                n_bad += 1
                print("%-11s %-7s %-11s classic %.3f/%.3f  360 %.3f/%.3f   %s" % (body, slot, s, cd, cl, td, tl, v))
            if cd > 0 and abs(td - cd) / cd > worst_dark[0]:
                worst_dark = (abs(td - cd) / cd, "%s %s" % (body, s))
            if tl - cl > worst_light[0] or not worst_light[1]:
                worst_light = (tl - cl, "%s %s" % (body, s))
    print("%d bodies x %d styles: %d outside the target" % (len(G.BODIES), len(styles()), n_bad))
    print("largest dark deviation %.1f%% (%s); largest light excess over classic %+.4f (%s)"
          % (100 * worst_dark[0], worst_dark[1], worst_light[0], worst_light[1]))
    return 1 if n_bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--body", default=G.MID_BODY, help="a body, or 'all' for a summary over all 35")
    ap.add_argument("--raw", action="store_true", help="measure 360 without the shading calibration")
    ap.add_argument("--csv")
    args = ap.parse_args()
    if args.raw:
        R3.HAIR_CAL = None
    if args.body == "all":
        return summary(args)
    rows = table(Sampler(args.body))
    print("body %s, %d poses x 360 facings %s, %s" % (args.body, len(POSES), "/".join(FACINGS),
                                                   "raw 3D (no calibration)" if args.raw else "as rendered"))
    print("%-7s %-11s %13s %14s %9s %10s %14s %10s   %s" % ("slot", "style", "classic dark", "classic light",
                                                           "360 dark", "360 light", "classic cover", "360 cover",
                                                           "check"))
    n_bad = 0
    for slot, s, cd, cl, td, tl, cc, tc in rows:
        v = verdict(s, cd, cl, td, tl, cc, tc)
        n_bad += v != "ok"
        print("%-7s %-11s %13.3f %14.3f %9.3f %10.3f %14.2f %10.2f   %s" % (slot, s, cd, cl, td, tl, cc, tc, v))
    print("%d of %d styles outside the target" % (n_bad, len(rows)))
    if args.csv:
        with open(args.csv, "w") as fh:
            fh.write("slot,style,classic_dark,classic_light,dark_360,light_360,classic_cover,cover_360\n")
            for r in rows:
                fh.write("%s,%s,%.4f,%.4f,%.4f,%.4f,%.3f,%.3f\n" % r)
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main())
