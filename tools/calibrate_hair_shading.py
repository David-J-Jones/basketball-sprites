#!/usr/bin/env python3
"""Solve the per-style 360 hair shading table (tools/hair_shading.json) so the
3D hair and facial hair match the side view's shading (see
measure_hair_shading.py for the measure and render3d.HAIR_CAL for what the
three numbers do).

Per style, in this order:
  0. fill: make see-through hair opaque (as shade) until it covers the scalp
     as much as the side view's;
  1. keep_hi: keep enough highlight pixels for 360 light to sit just under
     classic light (none for buzz);
  2. shade (signed fraction): move 360 dark onto classic dark, keeping the
     outlines at full strength;
  3. out (outline alpha): only if shade alone can't get there, soften the
     outline (dark too high with no shade left) or strengthen it;
  4. dim_fixed: if fixed-colour beads (braids) still leave it too light,
     draw that fraction of them in their shaded colour.
A style with no dark at all side-on (stubble) gets no outline.

Run:  python3 tools/calibrate_hair_shading.py [body ...]   (all 35 bodies by default; then re-run\n      generate_sprites.py)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import measure_hair_shading as M  # noqa: E402
import render3d as R3  # noqa: E402

OUT_FULL = 230            # outline alpha by default: about the side view's outline (28, 22, 32) on black hair
OUT_MIN, OUT_MAX = 80, 255
LIGHT_MARGIN = 0.97       # aim light this far under the classic value


def key(slot, s):
    return "%s/%s" % (slot, s)


def solve(sampler, body, slot, s):
    cd, cl, cc = sampler.classic(slot, s)
    k = key(slot, s)
    p = {"out": OUT_FULL, "keep_hi": 1.0, "shade": 0.0, "fill": 0.0}

    def at(**kw):
        R3.HAIR_CAL[body][k] = dict(p, **kw)
        return sampler.r360(slot, s)

    if cd < 0.005:                                    # no shading at all side-on (stubble)
        p.update(out=-1, keep_hi=0.0, shade=0.0)
        return p
    # 0. cover: make see-through hair opaque until it covers like the side view
    if slot == "hair" and at()[2] < cc - 0.01:
        lo, hi = 0.0, 1.0
        if at(fill=1.0)[2] < cc - 0.01:
            lo = 1.0
        else:
            for _ in range(12):
                mid = (lo + hi) / 2
                if at(fill=mid)[2] < cc - 0.01:
                    lo = mid
                else:
                    hi = mid
            lo = hi
        p["fill"] = round(lo, 3)
    # 1. highlights: light is linear in the number kept
    target_l = (0.0 if s == "buzz" else cl * LIGHT_MARGIN)
    l1, l0 = at(keep_hi=1.0)[1], at(keep_hi=0.0)[1]
    if l1 <= target_l:
        p["keep_hi"] = 1.0
    elif l1 - l0 < 1e-9:
        p["keep_hi"] = 0.0
    else:
        p["keep_hi"] = round(max(0.0, min(1.0, (target_l - l0) / (l1 - l0))), 3)
    # 2. shade: bisection on the signed fraction (dark grows with it)
    lo, hi = -1.0, 1.0
    d_lo, d_hi = at(shade=lo)[0], at(shade=hi)[0]
    if d_lo <= cd <= d_hi:
        for _ in range(14):
            mid = (lo + hi) / 2
            if at(shade=mid)[0] < cd:
                lo = mid
            else:
                hi = mid
        p["shade"] = round((lo + hi) / 2, 3)
        return tighten(p, at, target_l)
    # 3. the outline: dark is linear in its alpha
    p["shade"] = lo if cd < d_lo else hi
    a1, a0 = OUT_FULL, OUT_MIN
    d1, d0 = at(out=a1)[0], at(out=a0)[0]
    a = a1 if abs(d1 - d0) < 1e-9 else a0 + (cd - d0) * (a1 - a0) / (d1 - d0)
    p["out"] = int(max(OUT_MIN, min(OUT_MAX, round(a / 5) * 5)))
    return tighten(p, at, target_l)


def tighten(p, at, target_l):
    """The shade step moves pixels between tags, so re-check light and drop
    highlights until it's under the target again; then, if fixed-colour beads
    still make it too light, draw more of them in their shaded colour."""
    limit = max(target_l, 1e-9) / LIGHT_MARGIN
    while p["keep_hi"] > 0 and at()[1] > limit:
        p["keep_hi"] = round(max(0.0, p["keep_hi"] - 0.02), 3)
    while at()[1] > limit and p.get("dim_fixed", 0.0) < 2.0:
        p["dim_fixed"] = round(min(2.0, p.get("dim_fixed", 0.0) + 0.05), 3)
    return p


def solve_body(body):
    """The table for one body (runs in a worker)."""
    R3.HAIR_CAL = {body: {}}
    sampler = M.Sampler(body)
    table, lines = {}, []
    for slot, s in M.styles():
        table[key(slot, s)] = solve(sampler, body, slot, s)
        R3.HAIR_CAL[body][key(slot, s)] = table[key(slot, s)]
        cd, cl, cc = sampler.classic(slot, s)
        td, tl, tc = sampler.r360(slot, s)
        v = M.verdict(s, cd, cl, td, tl, cc, tc)
        if v != "ok":
            lines.append("%s %-18s classic %.3f/%.3f  360 %.3f/%.3f   %s" % (body, key(slot, s), cd, cl, td, tl, v))
    return body, table, lines


def main():
    import multiprocessing as mp
    bodies = sys.argv[1:] or list(M.G.BODIES)
    try:
        with open(R3.HAIR_CAL_PATH) as fh:
            out = json.load(fh)
    except FileNotFoundError:
        out = {}
    out = {b: t for b, t in out.items() if b in M.G.BODIES}
    with mp.Pool(min(4, len(bodies))) as pool:
        for body, table, lines in pool.imap_unordered(solve_body, bodies):
            out[body] = table
            print("%s: %s" % (body, "all styles on target" if not lines else "%d off" % len(lines)))
            for ln in lines:
                print("  " + ln)
    with open(R3.HAIR_CAL_PATH, "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote", os.path.relpath(R3.HAIR_CAL_PATH))


if __name__ == "__main__":
    main()
