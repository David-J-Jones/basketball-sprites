#!/usr/bin/env python3
"""Dead-ball showcase: previews/dead_ball_demo.gif.

Two scenes drawn from the built atlas:
  1. Inbounds: four passers on the baseline, facing up the court in 3D,
     hold it overhead, then a chest, bounce, overhead and lob pass in to
     a teammate.
  2. A free throw: set, three dribbles, the toss, then the shot with the
     follow-through held while the lane crashes on the release.

Run:  python3 tools/preview_dead_ball.py   (after generate_sprites.py)
"""
import math
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview_movement as pm  # noqa: E402
import preview_360 as p3  # noqa: E402

DT = 1 / 30
W, H = 960, 440
FLOOR = (176, 124, 72, 255)


def timeline(steps):
    """[(anim, plays or seconds-for-loops)] -> list of (t0, t1, anim)."""
    out, t = [], 0.0
    for anim, n in steps:
        a = pm.ANIMS[anim]
        dur = n if a["loop"] else a["frameCount"] / a["fps"]
        out.append((t, t + dur, anim))
        t += dur
    return out


def at(tl, t):
    """(anim, frame index, seconds into it) at time t; holds the last frame."""
    for t0, t1, anim in tl:
        if t < t1:
            a = pm.ANIMS[anim]
            i = int((t - t0) * a["fps"])
            return anim, (i % a["frameCount"]) if a["loop"] else min(i, a["frameCount"] - 1), t - t0
    anim = tl[-1][2]
    return anim, pm.ANIMS[anim]["frameCount"] - 1, 99.0


def start_of(tl, anim):
    return next(t0 for t0, _, a in tl if a == anim)


def hand_point(anim, i, look, colors, d, x, y):
    name, flip = p3.sprite_anim(anim, d)
    _, ball, depth = pm.sprite(name, i, look, colors, flip)
    return x - pm.FW / 2 + ball[0], y - pm.FH + ball[1] + depth * 4 * pm.S


def header(img, text):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 28], fill=(20, 16, 30, 220))
    d.text((12, 8), text, fill=(255, 255, 255))


# ---------------------------------------------------------------- inbounds
PASSES = [  # anim, passer facing, receiver offset, label
    ("inbound_pass_chest", "NE", (90, -170), "CHEST"),
    ("inbound_pass_bounce", "N", (0, -175), "BOUNCE"),
    ("inbound_pass_overhead", "NW", (-90, -170), "OVERHEAD"),
    ("inbound_lob", "N", (0, -195), "LOB"),
]


def inbound_frames(look_sets):
    frames = []
    n = int(4.2 / DT)
    tls = []
    for k, (anim, _, _, _) in enumerate(PASSES):
        steps = [("inbound_hold", 0.9 + 0.3 * k)]
        if k == 0:
            steps.append(("inbound_slap", 1))
        steps.append((anim, 1))
        tls.append(timeline(steps))
    for f in range(n):
        t = f * DT
        img = Image.new("RGBA", (W, H), FLOOR)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 360, W, H], fill=(70, 44, 30, 255))              # out of bounds
        d.line([(0, 360), (W, 360)], fill=(245, 240, 225), width=5)      # baseline
        for k, (anim, face, (rx, ry), label) in enumerate(PASSES):
            look, cols = look_sets[k]
            px, py = 120 + k * 240, 420
            qx, qy = px + rx, py + ry
            cur, i, _ = at(tls[k], t)
            rel_t = start_of(tls[k], anim) + pm.ANIMS[anim]["events"]["release"] / pm.ANIMS[anim]["fps"]
            flight = 0.75 if anim == "inbound_lob" else 0.4
            # receiver, waiting with his hands up toward the passer
            p3.draw(img, "idle", int(t * 6), look_sets[(k + 1) % 4][0], look_sets[(k + 1) % 4][1],
                    "S", qx, qy)
            p3.draw(img, cur, i, look, cols, face, px, py)
            if t >= rel_t:
                rp = hand_point(anim, pm.ANIMS[anim]["events"]["release"], look, cols, face, px, py)
                u = min(1.0, (t - rel_t) / flight)
                cx, cy = qx, qy - 120
                x = rp[0] + (cx - rp[0]) * u
                y = rp[1] + (cy - rp[1]) * u
                if anim == "inbound_lob":
                    y -= 110 * math.sin(math.pi * u)
                elif anim == "inbound_pass_bounce":
                    floor_y = (rp[1] + cy) / 2 + 90
                    y = (rp[1] + (floor_y - rp[1]) * (u / 0.5)) if u < 0.5 else \
                        (floor_y + (cy - floor_y) * ((u - 0.5) / 0.5))
                pm.draw_ball(img, x, y)
            d.text((px - 26, 368), label, fill=(255, 236, 170))
        header(img, "INBOUNDS: hold it overhead, slap, then chest / bounce / overhead / lob (3D facings)")
        frames.append(img.convert("RGB"))
    return frames


# ------------------------------------------------------------- free throw
def free_throw_frames(shooter, laners):
    look, cols = shooter
    tl = timeline([("ft_set", 1.2), ("ft_dribble", 12 / pm.ANIMS["ft_dribble"]["fps"]), ("ft_toss", 1),
                   ("ft_set", 0.5), ("ft_shot", 1)])
    shot0 = start_of(tl, "ft_shot")
    ev = pm.ANIMS["ft_shot"]["events"]
    fps = pm.ANIMS["ft_shot"]["fps"]
    rel_t = shot0 + ev["release"] / fps
    hold0, hold1 = ev["holdStart"], ev["holdEnd"]
    flight = 1.0
    end_t = rel_t + flight + 1.0
    sx, sy = 190, 380
    rim = (800, 175)
    frames = []
    f = 0
    while f * DT < end_t:
        t = f * DT
        img = Image.new("RGBA", (W, H), FLOOR)
        d = ImageDraw.Draw(img)
        d.rectangle([250, 300, 880, 420], fill=(196, 64, 52, 255))       # the paint
        d.line([(250, 300), (250, 420)], fill=(245, 240, 225), width=5)  # free-throw line
        d.rectangle([840, 70, 852, 220], fill=(230, 230, 236))            # backboard
        d.rectangle([852, 200, 870, 420], fill=(90, 90, 100))             # stanchion
        swish = rel_t + flight <= t < rel_t + flight + 0.35
        d.line([(rim[0] - 34, rim[1]), (rim[0] + 34, rim[1])],
               fill=(255, 230, 80) if swish else (232, 96, 30), width=6)
        for j in range(5):
            nx = rim[0] - 30 + j * 15
            d.line([(nx, rim[1] + 3), (rim[0] - 14 + j * 7, rim[1] + 46)], fill=(250, 250, 250), width=2)
        # lane players: wait, then crash on the release
        for k, (lx, ly) in enumerate([(560, 330), (650, 400)]):
            ll, lc = laners[k]
            if t < rel_t:
                p3.draw(img, "ft_lane_wait", int(t * 5) % 4, ll, lc, "E", lx, ly)
            else:
                a = pm.ANIMS["ft_lane_crash"]
                i = min(int((t - rel_t) * a["fps"]), a["frameCount"] - 1)
                p3.draw(img, "ft_lane_crash", i, ll, lc, "E", lx + min(70, (t - rel_t) * 90), ly)
        # shooter, holding the follow-through until the ball gets there
        cur, i, into = at(tl, t)
        if cur == "ft_shot" and i >= hold0 and t < rel_t + flight:
            i = hold0 + int(into * 4) % (hold1 - hold0 + 1)
        p3.draw(img, cur, i, look, cols, "E", sx, sy)
        if t >= rel_t:
            rp = hand_point("ft_shot", ev["release"], look, cols, "E", sx, sy)
            u = min(1.0, (t - rel_t) / flight)
            x = rp[0] + (rim[0] - rp[0]) * u
            y = rp[1] + (rim[1] - 10 - rp[1]) * u - 150 * math.sin(math.pi * u)
            if u >= 1.0:
                y = rim[1] - 10 + (t - rel_t - flight) * 260
            if y < H:
                pm.draw_ball(img, x, y)
        if swish:
            d.text((rim[0] - 30, rim[1] - 60), "SWISH!", fill=(255, 236, 90))
        label = {"ft_set": "SET", "ft_dribble": "DRIBBLE x3", "ft_toss": "TOSS", "ft_shot": "SHOT"}[cur]
        header(img, "FREE THROW: set, three dribbles, the toss, the shot + held follow-through, lane crashes   " + label)
        frames.append(img.convert("RGB"))
        f += 1
    return frames


def main(out):
    kits = [pm.uni("MIA", "city"), pm.uni("CHI", "retro90"), pm.uni("BOS", "away"), pm.uni("PHX", "city")]
    looks = [pm.look1, pm.look2, pm.look3, pm.look1]
    sets = [(pm.with_shorts(looks[k], kits[k][1]), kits[k][0]) for k in range(4)]
    frames = inbound_frames(sets) + free_throw_frames(sets[1], [sets[0], sets[2]])
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(DT * 1000), loop=0, optimize=True)


if __name__ == "__main__":
    main(os.path.join(pm.ROOT, "previews", "dead_ball_demo.gif"))
    print("wrote previews/dead_ball_demo.gif")
