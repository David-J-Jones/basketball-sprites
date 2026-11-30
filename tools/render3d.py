#!/usr/bin/env python3
"""360-degree player renderer (prototype).

The side-view renderer in generate_sprites.py draws every pose in one plane.
This one turns the same poses into a 3D skeleton (each joint angle is a
direction in the body's own forward/up plane), places it at any facing
(yaw), and draws it as pixel art by casting a ray through every pixel into
a handful of 3D primitives: capsules for limbs, spheres for joints, the head
and the hair. Each pixel gets the same tags as the side view (skin0, jersey1,
outline...), so the existing masks / atlas / tinting pipeline can take the
frames as they are.

Coordinates (art px): X to the right, Y into the screen (away from the
camera), Z up. The camera looks along +Y, orthographic.

Facing: yaw 0 faces right (the current side view), -90 faces the camera
(front), 90 faces away (back), 180 faces left.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_sprites as G  # noqa: E402

FRAME_W, FRAME_H, GROUND = G.FRAME_W, G.FRAME_H, G.GROUND

# 8 directions; only 5 are drawn, the rest are mirror images
DIRS = {"E": 0, "SE": -45, "S": -90, "SW": -135, "W": 180, "NW": 135, "N": 90, "NE": 45}
MIRROR = {"W": "E", "SW": "SE", "NW": "NE"}
DRAWN = ["E", "SE", "S", "NE", "N"]

LIGHT = (-0.55, -0.5, 0.67)                 # from the upper left, toward the camera
_ln = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / _ln for c in LIGHT)


# ------------------------------------------------------------------ vectors
def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_norm(a):
    n = math.sqrt(v_dot(a, a)) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def comb(*terms):
    out = (0.0, 0.0, 0.0)
    for v, k in terms:
        out = v_add(out, v_mul(v, k))
    return out


# ------------------------------------------------------------------ primitives
class Capsule:
    """Segment a-b with radius ra at a and rb at b. mat(hit) -> tag or None."""

    def __init__(self, a, b, ra, rb=None, mat=None, group="body", caps=(True, True)):
        self.a, self.b, self.ra = a, b, ra
        self.rb = ra if rb is None else rb
        self.mat, self.group, self.caps = mat, group, caps
        r = max(self.ra, self.rb)
        self.box = (min(a[0], b[0]) - r - 1, max(a[0], b[0]) + r + 1, min(a[2], b[2]) - r - 1, max(a[2], b[2]) + r + 1)

    def shift(self, dz):
        self.a = (self.a[0], self.a[1], self.a[2] + dz)
        self.b = (self.b[0], self.b[1], self.b[2] + dz)
        self.box = (self.box[0], self.box[1], self.box[2] + dz, self.box[3] + dz)

    def hit(self, x, z):
        """Front-most surface point on the ray through screen (x, z), or None."""
        if not (self.box[0] <= x <= self.box[1] and self.box[2] <= z <= self.box[3]):
            return None
        a, b = self.a, self.b
        best = None
        for k in range(9):                                   # sample along the axis, keep the nearest surface
            s = k / 8
            if (s == 0 and not self.caps[0] and k == 0):
                pass
            c = (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, a[2] + (b[2] - a[2]) * s)
            r = self.ra + (self.rb - self.ra) * s
            dx, dz = x - c[0], z - c[2]
            d2 = dx * dx + dz * dz
            if d2 > r * r:
                continue
            y = c[1] - math.sqrt(r * r - d2)
            if best is None or y < best[0]:
                best = (y, s, c, r)
        if best is None:
            return None
        y, s, c, r = best
        if (s == 0 and not self.caps[0]) or (s == 1 and not self.caps[1]):
            return None
        p = (x, y, z)
        n = v_norm(v_sub(p, c))
        return {"y": y, "p": p, "n": n, "t": s}


class Sphere(Capsule):
    def __init__(self, c, r, mat=None, group="body"):
        super().__init__(c, c, r, r, mat, group)


# ------------------------------------------------------------------ hair
# Hair and facial hair are hand-built 3D geometry (hair3d.py), drawn as a
# separate overlay: cached per style and facing (the head never tilts), and
# depth-tested against the body so a raised arm still passes in front.
import hair3d  # noqa: E402

HEAD_UP, HEAD_FWD, HEAD_R = 5.5, 0.3, hair3d.HEAD_R
_HAIR_SPRITES = {}


def hair_sprite(name, yaw, facial=False):
    """{(dx2, dz2): (tag, depth)} on a half-pixel grid around the head centre
    (dx right, dz up, in half art px), depth along +Y from the head centre."""
    key = (name, yaw, facial)
    if key in _HAIR_SPRITES:
        return _HAIR_SPRITES[key]
    F, R, U = frame_axes(yaw)
    loc = hair3d.Local(F, R, U)
    table = (hair3d.facial if facial else hair3d.styles)(sys.modules[__name__], loc, LIGHT)
    prims = table[name]()
    out = {}
    for dz2 in range(-30, 40):
        dz = dz2 / 2 + 0.25
        for dx2 in range(-34, 35):
            dx = dx2 / 2 + 0.25
            best = None
            for pr in prims:
                h = pr.hit(dx, dz)
                if h is None or (best is not None and h["y"] >= best[1]):
                    continue
                h["p_rel"] = h["p"]
                t = pr.mat(h)
                if t is not None:
                    best = (t, h["y"])
            if best:
                out[(dx2, dz2)] = best
    _HAIR_SPRITES[key] = out
    return out


# ------------------------------------------------------------------ the body
def frame_axes(yaw_deg):
    r = math.radians(yaw_deg)
    F = (math.cos(r), math.sin(r), 0.0)
    U = (0.0, 0.0, 1.0)
    R = (math.sin(r), -math.cos(r), 0.0)                    # the player's right (near side when facing right)
    return F, R, U


def limb_dir(F, U, deg):
    """A side-view angle (0 down, 90 forward, 180 up) as a 3D direction."""
    r = math.radians(deg)
    return comb((F, math.sin(r)), (U, -math.cos(r)))


def shade_tag(n, base, dark, deep=None, thr=-0.12, deep_thr=-0.55):
    lt = v_dot(n, LIGHT)
    if deep and lt < deep_thr:
        return deep
    return dark if lt < thr else base


DIGITS = {"0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
          "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001010010",
          "8": "111101111101111", "9": "111101111001111"}


def number_pixel(num, u, v, height, width=3):
    """Is local (u across, v up) inside the jersey number? 3 x 5 digits, 1 px apart."""
    text = str(num)
    total = len(text) * 4 - 1
    col = int(math.floor(u + total / 2))
    row = int(math.floor(height - v))
    if not (0 <= row < 5 and 0 <= col < total):
        return False
    d, c = divmod(col, 4)
    if c == 3:
        return False
    return DIGITS[text[d]][row * 3 + c] == "1"


def build(pose, yaw, look):
    """The primitives for a pose at a facing. look: hair, number."""
    b = G.B
    F, R, U = frame_axes(yaw)
    lean = pose.get("lean", 8)
    tdir = v_norm(comb((F, math.sin(math.radians(lean))), (U, math.cos(math.radians(lean)))))
    hip = comb((F, pose.get("dx", 0)), (U, 0.0))
    hip_w = 2.1 * b["hip_r"] / 4.5
    sh_w = 3.7 * b["torso_r"] / 4.7
    sh_up = b["shoulder"] + pose.get("shrug", 0)
    shoulder_c = v_add(hip, v_mul(tdir, sh_up))
    neck = v_add(hip, v_mul(tdir, b["neck"]))
    prims = []
    near_side = v_dot(R, (0, -1, 0)) >= 0                   # is the player's right toward the camera?

    def side_tags(right, skin=True):
        # limbs on the side away from the camera are a step darker, like the side view's far limbs
        near = (right == near_side)
        return near

    # ---- legs
    def leg(right, spec):
        th, sh_ = spec[0], spec[1]
        fr = spec[2] if len(spec) > 2 else 0
        near = side_tags(right)
        side = 1 if right else -1
        h = v_add(hip, v_mul(R, side * hip_w))
        knee = v_add(h, v_mul(limb_dir(F, U, th), b["thigh"]))
        ankle = v_add(knee, v_mul(limb_dir(F, U, sh_), b["shin"]))
        sk = ("skin0", "skin1", "skin2") if near else ("skin1", "skin2", "skin2")
        cl = ("shorts0", "shorts1") if near else ("shorts1", "shorts2")
        sock = ("sock0", "sock1") if near else ("sock1", "sock1")
        g = "legR" if right else "legL"
        hem_t = 0.68
        prims.append(Capsule(h, knee, b["thigh_r"] * 1.08, b["thigh_r"] * 0.82,
                             lambda hit: shade_tag(hit["n"], cl[0], cl[1]) if hit["t"] < hem_t
                             else shade_tag(hit["n"], sk[0], sk[1]), g))
        hem = v_add(h, v_mul(limb_dir(F, U, th), b["thigh"] * hem_t))
        prims.append(Capsule(h, hem, b["thigh_r"] + 0.5, b["thigh_r"] + 0.9,
                             lambda hit: shade_tag(hit["n"], cl[0], cl[1]) if hit["t"] < 0.9 else cl[1], g,
                             caps=(True, False)))
        prims.append(Capsule(knee, ankle, b["shin_r"] * 1.05, b["shin_r"] * 0.75,
                             lambda hit: shade_tag(hit["n"], sock[0], sock[1]) if hit["t"] > 0.62
                             else shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        r_ = math.radians(fr)
        fwd = v_norm(comb((F, math.cos(r_)), (U, -math.sin(r_))))
        down = v_norm(comb((F, math.sin(r_)), (U, math.cos(r_)))) if False else v_mul(U, -1)
        base = v_add(ankle, v_mul(down, 1.2))
        heel, toe = v_sub(base, v_mul(fwd, 1.2)), v_add(base, v_mul(fwd, 2.8))
        shoe = ("shoe0", "shoe1") if near else ("shoe1", "shoe1")

        def shoe_mat(hit):
            if hit["p"][2] < base[2] - 0.55:
                return "sole"
            return shade_tag(hit["n"], shoe[0], shoe[1])
        prims.append(Capsule(heel, toe, 1.75, 1.55, shoe_mat, g))
        return ankle

    nl, fl = pose["near_leg"], pose["far_leg"]
    ank_r = leg(True, nl)
    ank_l = leg(False, fl)

    # ---- torso: two side-by-side capsules give it width as well as depth
    num = look.get("number", 23)

    def jersey_mat(hit):
        p = hit["p"]
        rel = v_sub(p, hip)
        up = v_dot(rel, tdir)
        across = v_dot(rel, R)
        fwd_ = v_dot(rel, F)
        if up < 2.4:
            return None                                       # tucked in: the shorts take over
        if up > sh_up - 1.6 and abs(across) < 1.8 and fwd_ > 0:
            return "trim0"                                    # neckline
        if up > sh_up - 0.4 and abs(across) > sh_w - 0.3 and fwd_ > -0.5:
            return "trim0"                                    # arm-hole trim, a thin edge
        # seen from behind the player's right is on screen right; from the front it's on the left
        if fwd_ < -b["torso_r"] * 0.55 and number_pixel(num, across, up, sh_up - 2.2):
            return "trim0"                                    # the number on the back
        if fwd_ > b["torso_r"] * 0.6 and number_pixel(num, -across * 1.6, up * 1.6, (sh_up - 3.4) * 1.6):
            return "trim1"                                    # a smaller one on the front
        return shade_tag(hit["n"], "jersey0", "jersey1")
    torso_r = b["torso_r"] * 0.82
    lat = sh_w - torso_r * 0.55
    for s in (1, -1):
        lo = v_add(hip, v_add(v_mul(tdir, 2.0), v_mul(R, s * lat * 0.85)))
        hi = v_add(hip, v_add(v_mul(tdir, sh_up - 1.0), v_mul(R, s * lat)))
        prims.append(Capsule(lo, hi, torso_r, torso_r * 1.02, jersey_mat, "body"))
    if b["belly"]:
        bl = v_add(hip, v_add(v_mul(tdir, 3.4), v_mul(F, 1.4)))
        prims.append(Capsule(bl, v_add(bl, v_mul(tdir, 1.6)), b["torso_r"] * 0.8, None, jersey_mat, "body"))

    def shorts_mat(hit):
        up = v_dot(v_sub(hit["p"], hip), tdir)
        if up > 2.6:
            return None
        if up > 1.7:
            return "trim0"                                    # waistband
        return shade_tag(hit["n"], "shorts0", "shorts1")
    for s in (1, -1):
        a_ = v_add(hip, v_add(v_mul(tdir, -1.4), v_mul(R, s * hip_w * 0.75)))
        b_ = v_add(hip, v_add(v_mul(tdir, 2.7), v_mul(R, s * hip_w * 0.8)))
        prims.append(Capsule(a_, b_, b["hip_r"] * 0.86, b["hip_r"] * 0.9, shorts_mat, "body", caps=(False, True)))

    # ---- arms
    reach = pose.get("reach", 1.0)

    def arm(right, spec):
        near = side_tags(right)
        side = 1 if right else -1
        s = v_add(shoulder_c, v_mul(R, side * sh_w))
        s = v_sub(s, v_mul(tdir, 0.6))
        elbow = v_add(s, v_mul(limb_dir(F, U, spec[0]), b["upper"] * reach))
        hand = v_add(elbow, v_mul(limb_dir(F, U, spec[1]), b["fore"] * reach))
        sk = ("skin0", "skin1", "skin2") if near else ("skin1", "skin2", "skin2")
        g = "armR" if right else "armL"
        prims.append(Sphere(s, 2.0, lambda hit: shade_tag(hit["n"], "jersey0", "jersey1"), "body"))
        prims.append(Capsule(s, elbow, b["arm_r"], b["arm_r"] * 0.95,
                             lambda hit: shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        prims.append(Capsule(elbow, hand, b["arm_r"] * 0.9, b["arm_r"] * 0.85,
                             lambda hit: shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        prims.append(Sphere(hand, 1.6, lambda hit: shade_tag(hit["n"], sk[0], sk[1]), g))
        return hand

    na, fa = pose["near_arm"], pose["far_arm"]
    hand_r = arm(True, na)
    hand_l = arm(False, fa)

    # ---- neck and head
    # the head sits upright on the neck, like the side view's head grid (centre 5.5 px above the neck point)
    hc = v_add(neck, comb((U, HEAD_UP - pose.get("head_dy", 0)), (F, HEAD_FWD + pose.get("head_dx", 0))))
    hr = HEAD_R
    prims.append(Capsule(v_sub(neck, v_mul(tdir, 2.2)), v_add(neck, v_mul(tdir, 1.2)), b["neck_r"] * 1.15, None,
                         lambda hit: shade_tag(hit["n"], "skin0", "skin1"), "head"))

    def local(n):
        return v_dot(n, F), v_dot(n, R), v_dot(n, U)

    def eye_dirs(sign):
        return v_norm((0.84, sign * 0.38, 0.06)), v_norm((0.8, sign * 0.38, 0.34))

    def face_mat(hit):
        nf, nr, nu = local(hit["n"])
        for sign in (1, -1):
            e, br = eye_dirs(sign)
            d = nf * e[0] + nr * e[1] + nu * e[2]
            if d > 0.988:
                return "eye"
            if d > 0.972 and abs(nr) > abs(e[1]) - 0.02 and nu < 0.16:
                return "eye_white"
            if nf * br[0] + nr * br[1] + nu * br[2] > 0.986:
                return "brow"
        if nf > 0.8 and -0.52 < nu < -0.36 and abs(nr) < 0.2:
            return "lip"
        return shade_tag(hit["n"], "skin0", "skin1", "skin2", deep_thr=-0.7)
    prims.append(Sphere(hc, hr, face_mat, "head"))
    prims.append(Sphere(v_add(hc, comb((F, hr - 0.2), (U, -1.2))), 1.05,
                        lambda hit: shade_tag(hit["n"], "skin0", "skin2"), "head"))      # nose
    for s in (1, -1):
        prims.append(Sphere(v_add(hc, comb((R, s * (hr - 0.3)), (F, -0.6), (U, -0.4))), 1.2,
                            lambda hit: shade_tag(hit["n"], "skin1", "skin2"), "head"))  # ears

    # ---- the ball
    ball = None
    spec = pose.get("ball")
    if spec and spec[0] != "lerp":
        kind, a_, b_ = spec[:3]
        dep = spec[3] if len(spec) > 3 else G.BALL_DEPTH[kind]
        if kind == "near":
            ball = v_add(hand_r, comb((F, a_), (U, -b_)))
        elif kind == "far":
            ball = v_add(hand_l, comb((F, a_), (U, -b_)))
        elif kind == "between":
            ball = v_add(v_mul(v_add(hand_r, hand_l), 0.5), comb((F, a_), (U, -b_)))
        elif kind == "hip":
            ball = v_add(hip, comb((F, a_), (U, -b_), (R, dep * 4.0)))
        else:
            ball = comb((F, a_), (R, dep * 4.0), (U, -100.0))     # on the floor; z fixed after placement
    return prims, {"hc": hc, "F": F, "R": R, "U": U, "hip": hip, "hand_r": hand_r, "hand_l": hand_l, "ankles": (ank_r, ank_l), "ball": ball,
                   "ball_ground": bool(spec and spec[0] == "ground")}


_STAND = {}


def stand_hip_height():
    """Hip height above the floor when standing, per body (jumps rise from it)."""
    key = id(G.B)
    if key not in _STAND:
        prims, _ = build(G.STAND_POSE, 0, {})
        _STAND[key] = -min(min(p.a[2] - p.ra, p.b[2] - p.rb) for p in prims)
    return _STAND[key]


def render(pose, yaw, look):
    """Pixels {(x, y): tag} in the 64 x 80 frame, feet on GROUND, plus info.
    Grounded poses stand on the floor; 'lift' poses raise the hips that far
    above standing height (the baked-in hop of jumps), as the side view does."""
    prims, info = build(pose, yaw, look)
    lift = pose.get("lift", 0)
    if "lift" in pose:
        lowest = -stand_hip_height() - lift
    else:
        lowest = min(min(p.a[2] - p.ra, p.b[2] - p.rb) for p in prims)   # feet on the floor
    # bob > 0 sinks the upper body (legs stay planted); bob < 0 lifts it all
    bob = pose.get("bob", 0)
    for pr in prims:
        pr.shift(-min(bob, 0) if pr.group.startswith("leg") else -bob)
    info["hc"] = (info["hc"][0], info["hc"][1], info["hc"][2] - bob)
    if info["ball"] is not None and not info["ball_ground"]:
        bz = info["ball"]
        info["ball"] = (bz[0], bz[1], bz[2] - bob)
    lift = 0
    ox, oz = G.HIP_X, lowest
    depth, tag, group = {}, {}, {}
    for py in range(FRAME_H):
        z = oz + (GROUND + 1 - (py + 0.5)) - lift + (pose.get("bob", 0) * 0)
        for px in range(FRAME_W):
            x = (px + 0.5) - ox
            best = None
            for pr in prims:
                h = pr.hit(x, z)
                if h is None or (best is not None and h["y"] >= best[0]):
                    continue
                t = pr.mat(h)
                if t is None:
                    continue
                best = (h["y"], t, pr.group)
            if best:
                depth[(px, py)], tag[(px, py)], group[(px, py)] = best
    # hair and facial hair: cached 3D sprites around the head centre, depth-tested
    # against the body so a raised arm still passes in front of the face
    hc = info["hc"]
    hcx, hcz = hc[0] + ox, None
    for kind, facial in (("facial", True), ("hair", False)):
        name = look.get(kind)
        if not name:
            continue
        spr = hair_sprite(name, yaw, facial)
        cover = {}
        for (dx2, dz2), (t, dy) in spr.items():
            x = hc[0] + dx2 / 2 + 0.25
            zz = hc[2] + dz2 / 2 + 0.25
            px = int(math.floor(x + ox))
            py = int(math.floor(GROUND + 1 - (zz - oz)))
            y = hc[1] + dy
            q = (px, py)
            if q in cover and cover[q][1] <= y:
                continue
            cover[q] = (t, y)
        for q, (t, y) in cover.items():
            if q not in depth or y < depth[q] - 0.3:
                depth[q], tag[q], group[q] = y, t, "head"
                info.setdefault(kind + "_px", {})[q] = t
    # outlines: around the silhouette, and where a part sits clearly in front of another
    out = dict(tag)
    for (px, py), d in depth.items():
        for q in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
            if q not in tag:
                out[q] = "outline"
            elif group[q] != group[(px, py)] and depth[q] > d + 1.6:
                out[q] = "outline"
    pixels = {p: t for p, t in out.items() if 0 <= p[0] < FRAME_W and 0 <= p[1] < FRAME_H}

    def screen(p):
        return (p[0] + ox, GROUND + 1 - (p[2] - oz) - lift)
    ball = None
    if info["ball"] is not None:
        bp = info["ball"]
        if info["ball_ground"]:
            ball = (bp[0] + ox, GROUND + 1 - G.BALL_R, -bp[1] / 4.0)
        else:
            sx, sy = screen(bp)
            ball = (sx, sy, max(-1.0, min(1.0, -bp[1] / 4.0)))
    return pixels, {"ball": ball, "hair_px": info.get("hair_px", {}), "facial_px": info.get("facial_px", {})}


def mirror(pixels, ball):
    out = {(FRAME_W - 1 - x, y): t for (x, y), t in pixels.items()}
    b = (FRAME_W - ball[0], ball[1], ball[2]) if ball else None
    return out, b


def render_dir(pose, d, look):
    """A pose in one of the 8 directions (mirrored ones are flipped copies)."""
    if d in MIRROR:
        px, info = render(pose, DIRS[MIRROR[d]], look)
        m, b = mirror(px, info["ball"])
        return m, {"ball": b}
    return render(pose, DIRS[d], look)
