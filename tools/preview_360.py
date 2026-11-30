#!/usr/bin/env python3
"""360 showcases from the built atlas:

  previews/360_turntable.gif   a player running a full circle and a ball
                               handler driving at angles with a crossover,
                               facings picked the way PlayerAnimator does
  previews/360_uniforms.png    four uniforms from all 8 facings

Run:  python3 tools/preview_360.py   (after generate_sprites.py)
"""
import math
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview_movement as pm  # noqa: E402

FACINGS = ["E", "SE", "S", "SW", "W", "NW", "N", "NE"]
MIRRORED = {"W": "E", "SW": "SE", "NW": "NE"}


def has_facings(anim):
    return anim + "@S" in pm.ANIMS


def sprite_anim(anim, d):
    """Same as spriteAnim() in directions.ts (without the classic-version fallback)."""
    if d in ("E", "W") or not has_facings(anim):
        return anim, d in ("W", "SW", "NW")
    drawn = MIRRORED.get(d, d)
    return (anim if drawn == "E" else "%s@%s" % (anim, drawn)), d in MIRRORED


def facing8(vx, vy):
    return FACINGS[int(round(math.atan2(vy, vx) / (math.pi / 4))) % 8]


def draw(img, anim, i, look, colors, d, x, y):
    name, flip = sprite_anim(anim, d)
    im, ball, depth = pm.sprite(name, i % pm.ANIMS[name]["frameCount"], look, colors, flip)
    tl = (int(x - pm.FW / 2), int(y - pm.FH))
    if ball and depth < 0:
        pm.draw_ball(img, tl[0] + ball[0], tl[1] + ball[1] + depth * 4 * pm.S)
    img.alpha_composite(im, tl)
    if ball and depth >= 0:
        pm.draw_ball(img, tl[0] + ball[0], tl[1] + ball[1] + depth * 4 * pm.S)


def turntable(out):
    W, H = 900, 420
    cols, shorts = pm.uni("MIA", "city")
    cols2, shorts2 = pm.uni("CHI", "retro90")
    look_a, look_b = pm.with_shorts(pm.look1, shorts), pm.with_shorts(pm.look3, shorts2)
    frames = []
    n = 120
    for k in range(n):
        img = Image.new("RGBA", (W, H), (176, 124, 72, 255))
        d = ImageDraw.Draw(img)
        for x in range(0, W, 90):
            d.line([(x, 120), (x - 40, H)], fill=(160, 110, 60), width=2)
        d.ellipse([60, 150, 420, 400], outline=(245, 240, 225), width=4)
        # a runner going round the circle (counter-clockwise on screen)
        a = 2 * math.pi * k / n
        cx, cy, rx, ry = 240, 275, 150, 95
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        vx, vy = -rx * math.sin(a), ry * math.cos(a)
        draw(img, "run", k, look_a, cols, facing8(vx, vy), x, y + 40)
        # a ball handler driving at angles with a crossover in the middle
        t = k / n
        path = [(560, 380, "dribble_run"), (640, 260, "crossover_up"), (760, 300, "dribble_run_far"),
                (840, 180, "dribble_run_far")]
        seg = min(2, int(t * 3))
        u = t * 3 - seg
        (x0, y0, anim), (x1, y1, _) = path[seg], path[seg + 1]
        x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        fac = facing8(x1 - x0, y1 - y0)
        fi = k if anim != "crossover_up" else int(u * pm.ANIMS["crossover_up"]["frameCount"])
        draw(img, anim, fi, look_b, cols2, fac, x, y)
        d.rectangle([0, 0, W, 26], fill=(20, 16, 30, 210))
        d.text((10, 7), "360: running a circle   |   driving at angles with a crossover", fill=(255, 255, 255))
        frames.append(img.convert("RGB"))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=50, loop=0, optimize=True)


def uniforms(out):
    kits = [("PHX", "city"), ("CHI", "retro90"), ("BOS", "away"), ("MIA", "city")]
    looks = [pm.look1, pm.look2, pm.look3, pm.look4]
    cw, ch = 150, 250
    sheet = Image.new("RGBA", (cw * 8 + 70, ch * len(kits)), (226, 228, 236, 255))
    d = ImageDraw.Draw(sheet)
    for r, (tid, kind) in enumerate(kits):
        cols, shorts = pm.uni(tid, kind)
        d.text((6, r * ch + ch // 2), "%s %s" % (tid, kind), fill=(40, 40, 50))
        for c, f in enumerate(FACINGS):
            draw(sheet, "idle", 0, pm.with_shorts(looks[r], shorts), cols, f, 70 + c * cw + cw // 2, r * ch + ch - 6)
            if r == 0:
                d.text((70 + c * cw + cw // 2 - 6, 4), f, fill=(40, 40, 50))
    sheet.convert("RGB").save(out)


if __name__ == "__main__":
    turntable(os.path.join(pm.ROOT, "previews", "360_turntable.gif"))
    uniforms(os.path.join(pm.ROOT, "previews", "360_uniforms.png"))
    print("wrote previews/360_turntable.gif and previews/360_uniforms.png")
