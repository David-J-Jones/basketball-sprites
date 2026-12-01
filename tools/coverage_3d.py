#!/usr/bin/env python3
"""Coverage of the 3D (360) sprite set, for the game to check before it
deletes the old side-on pack. Reads the export as the game's importer does
(integration/react-native/playerSprites: spriteData.json, bodies/*.json,
frame fields by name) and reports:

  1. animations: every required anim x facing x body that exists, and any
     missing; fps / loop / frameCount / events checked against the classic
     pack (tools/data/classic_anims.tsv), frameCount equal on every body;
  2. heads: every hair, facial-hair and headwear style x facing, the frames
     that have art for it;
  3. layers: every wear region, printed tee, leg print, uniform pattern,
     boot layer, shirt hem, shorts and shoe design, per facing;
  4. a MISSING list (empty when the set is complete).

Facings: N, NE, E, SE, S (W, SW, NW are mirrors); E is "<anim>@E" (also
the plain name). Celebrations and moods need E and S only.

Run:  python3 tools/coverage_3d.py             # summary + MISSING
      python3 tools/coverage_3d.py --full out.txt   # also every anim x facing x body line
Exits 1 if anything required is missing.
"""
import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PS = os.path.join(ROOT, "integration", "react-native", "playerSprites")
FACINGS = ("N", "NE", "E", "SE", "S")
MOODS = {"celebrate", "frustrated", "air_guitar", "dance_robot", "dance_shimmy", "dance_two_step", "victory_arms_up",
         "victory_bow", "victory_cool", "victory_flex", "victory_roar"}
EXTRA_REQUIRED = ["post_jump_hook", "post_reverse_layup", "post_shimmy_fade", "post_spin_reverse_dunk",
                  "post_standing_dunk", "def_bite", "def_freeze", "def_stumble", "def_ankle_break", "def_get_up"]
BODIES = ["h%d-%s" % (h, w) for h in range(1, 8) for w in ("slim", "lean", "average", "solid", "heavy")]
LEGACY_WEAR = {"bootShaft", "bootTop"}           # nothing sets these any more: always empty
BACK_FACINGS = ("N", "NE")                       # facial hair can be hidden by the head here


def classic_table():
    out = {}
    for ln in open(os.path.join(ROOT, "tools", "data", "classic_anims.tsv")):
        if ln.startswith("#") or not ln.strip():
            continue
        n, g, fps, loop, fc, ev = [x.strip() for x in ln.split("|")]
        out[n] = dict(group=g, fps=float(fps), loop=loop == "True", frameCount=int(fc), events=json.loads(ev))
    return out


def facings_for(anim):
    return ("E", "S") if anim in MOODS else FACINGS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", help="write every anim x facing x body line to this file")
    ap.add_argument("--dir", default=PS, help="the playerSprites export to check (default: this repo's)")
    args = ap.parse_args()
    ps = args.dir
    meta = json.load(open(os.path.join(ps, "spriteData.json")))
    anims = meta["anims"]
    fields = meta["frameFields"]
    ids = lambda lst: [x["id"] if isinstance(x, dict) else x for x in lst]   # noqa: E731
    for k in ("prints", "legPrints", "uniformPatterns"):
        meta[k] = ids(meta[k])
    F = {n: i for i, n in enumerate(fields)}
    classic = classic_table()
    required = list(classic) + EXTRA_REQUIRED + sorted(a for a in anims if a.startswith("move_") and "@" not in a)
    extra = sorted(a for a in anims if "@" not in a and a not in required)
    missing, problems, full = [], [], []

    # ---- 1. animations
    for a, c in classic.items():
        m = anims.get(a)
        if not m:
            continue
        for k in ("fps", "loop", "frameCount", "events"):
            v = m[k] if k != "fps" else float(m[k])
            if (abs(v - c[k]) > 0.01) if k == "fps" else (v != c[k]):
                problems.append("%s: %s is %s, classic %s" % (a, k, m[k], c[k]))
    bodies = {}
    for b in BODIES:
        path = os.path.join(ps, "bodies", "%s.json" % b)
        if not os.path.exists(path):
            missing.append("body %s (no bodies/%s.json)" % (b, b))
            continue
        bodies[b] = json.load(open(path))["frames"]
        if b not in meta["standingHeight"]:
            missing.append("standingHeight for %s" % b)
    counts = collections.Counter()
    layer = collections.defaultdict(lambda: collections.Counter())      # (layer, facing) -> frames with art
    head = collections.defaultdict(lambda: collections.Counter())       # (style, facing) -> frames with art
    frames_per_facing = collections.Counter()
    styles = ([("hair", s) for s in meta["hairStyles"]] + [("facial", s) for s in meta["facialHair"]]
              + [("headwear", s) for s in meta["headwear"]])
    for a in required + extra:
        for f in facings_for(a):
            name = "%s@%s" % (a, f)
            m = anims.get(name)
            if not m:
                if a in required:
                    missing.append("anim %s (no metadata)" % name)
                continue
            for b, fr in bodies.items():
                recs = fr.get(name)
                if recs is None:
                    if a in required:
                        missing.append("anim %s on %s" % (name, b))
                    continue
                if len(recs) != m["frameCount"]:
                    problems.append("%s on %s: %d frames, metadata says %d" % (name, b, len(recs), m["frameCount"]))
                counts[f] += 1
                full.append("%-28s %-3s %-11s %2d frames" % (a, f, b, len(recs)))
                if b != "h4-average":
                    continue                                  # layer and head coverage: one body is representative
                for r in recs:
                    frames_per_facing[f] += 1
                    for k in ("skin", "jersey", "detail", "shorts", "shoe", "sole", "shirtHem"):
                        if k in F and r[F[k]]:
                            layer[(k, f)][0] += 1
                    for k, names in (("wear", meta["wearRegions"]), ("prints", meta["prints"]),
                                     ("legPrints", meta["legPrints"]), ("shortsPrints", meta.get("courtCollections", [])),
                                     ("shoePrints", meta.get("courtCollections", []))):
                        lst = r[F[k]] if k in F else None
                        for i, n in enumerate(names):
                            if lst and i < len(lst) and lst[i]:
                                layer[("%s.%s" % (k, n), f)][0] += 1
                    u = r[F["uniforms"]] if "uniforms" in F else None
                    for i, n in enumerate(meta["uniformPatterns"]):
                        if u and (u[2 * i] or u[2 * i + 1]):
                            layer[("uniforms.%s" % n, f)][0] += 1
                    bt = r[F["boots"]] if "boots" in F else None
                    if bt and any(bt):
                        layer[("boots", f)][0] += 1
                    ov = meta["overlays"][r[F["head"]][0]]
                    for (kind, s), pid in zip(styles, ov):
                        if pid != -1:
                            head[("%s/%s" % (kind, s), f)][0] += 1
    # ---- 2/3. heads and layers: a style or layer with no art at a facing is missing
    hidden = []
    for kind, s in styles:
        for f in FACINGS:
            if head[("%s/%s" % (kind, s), f)][0] == 0:
                if kind == "facial" and f in BACK_FACINGS:
                    hidden.append("%s/%s at %s" % (kind, s, f))   # on the face: hidden by the head from behind
                else:
                    missing.append("head %s/%s at %s" % (kind, s, f))
    want_layers = ["skin", "jersey", "detail", "shorts", "shoe", "sole", "shirtHem", "boots"]
    want_layers += ["wear.%s" % n for n in meta["wearRegions"] if n not in LEGACY_WEAR]
    want_layers += ["prints.%s" % n for n in meta["prints"]] + ["legPrints.%s" % n for n in meta["legPrints"]]
    want_layers += ["uniforms.%s" % n for n in meta["uniformPatterns"]]
    want_layers += ["shortsPrints.%s" % n for n in meta.get("courtCollections", [])]
    want_layers += ["shoePrints.%s" % n for n in meta.get("courtCollections", [])]
    for need in ("shirtHem", "shortsPrints", "shoePrints"):
        if need not in F:
            missing.append("frame field %s" % need)
    if not meta.get("courtCollections"):
        missing.append("courtCollections list (shortsPrints / shoePrints designs)")
    for wr in ("bootShaft", "bootTop"):
        if wr not in meta["wearRegions"]:
            missing.append("wear region slot %s (kept empty, the game expects 10 slots)" % wr)
    for ly in want_layers:
        for f in FACINGS:
            if layer[(ly, f)][0] == 0:
                missing.append("layer %s at %s" % (ly, f))

    # ---- report
    nb = len(bodies)
    print("3D set coverage (%s)" % os.path.relpath(ps, ROOT))
    print("  bodies: %d of 35; frame fields: %s" % (nb, ", ".join(fields)))
    print("  wear regions: %s (bootShaft, bootTop legacy: always empty)" % ", ".join(meta["wearRegions"]))
    print("  animations: %d required + %d more (inbounds, free throws, flashy moves...)" % (len(required), len(extra)))
    for f in FACINGS:
        print("    %-3s %5d anim x body sets" % (f, counts[f]))
    print("  heads (frames with art at each facing, body h4-average):")
    for kind, s in styles:
        print("    %-24s %s" % ("%s/%s" % (kind, s), "  ".join("%s %5d" % (f, head[("%s/%s" % (kind, s), f)][0])
                                                            for f in FACINGS)))
    print("  layers (frames with art at each facing, body h4-average; frames per facing: %s):"
          % ", ".join("%s %d" % (f, frames_per_facing[f]) for f in FACINGS))
    for ly in want_layers:
        print("    %-28s %s" % (ly, "  ".join("%s %5d" % (f, layer[(ly, f)][0]) for f in FACINGS)))
    if hidden:
        print("  not visible (facial hair on the far side of the head, correct): %s" % ", ".join(hidden))
    if problems:
        print("PROBLEMS (%d):" % len(problems))
        for p in problems:
            print("  " + p)
    print("MISSING (%d):" % len(missing))
    for m in missing:
        print("  " + m)
    if args.full:
        with open(args.full, "w") as fh:
            fh.write("\n".join(full) + "\n")
        print("wrote %d anim x facing x body lines to %s" % (len(full), args.full))
    return 1 if (missing or problems) else 0


if __name__ == "__main__":
    sys.exit(main())
