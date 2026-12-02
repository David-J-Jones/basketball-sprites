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

    kind, right = "body", True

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


def hair_sprite(name, yaw, facial=False, table_name=None):
    """{(dx2, dz2): (tag, depth)} on a half-pixel grid around the head centre
    (dx right, dz up, in half art px), depth along +Y from the head centre."""
    key = (name, yaw, facial, table_name)
    if key in _HAIR_SPRITES:
        return _HAIR_SPRITES[key]
    F, R, U = frame_axes(yaw)
    loc = hair3d.Local(F, R, U)
    maker = getattr(hair3d, table_name) if table_name else (hair3d.facial if facial else hair3d.styles)
    table = maker(sys.modules[__name__], loc, LIGHT)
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
    torso_d = b["torso_r"] * 0.82                     # half the chest's depth, front to back
    torso_lat = 0.9 * b["torso_r"] / 4.7              # how far apart the torso's two halves sit
    sh_w = torso_lat + torso_d + b["arm_r"] * 0.45    # shoulders just outside the chest, so the arms show
    sh_up = b["shoulder"] + pose.get("shrug", 0)
    shoulder_c = v_add(hip, v_mul(tdir, sh_up))
    neck = v_add(hip, v_mul(tdir, b["neck"]))
    prims = []
    near_side = v_dot(R, (0, -1, 0)) >= 0                   # is the player's right toward the camera?

    def mark(kind, right=True):
        prims[-1].kind, prims[-1].right = kind, right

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
        mark("thigh", right)
        hem = v_add(h, v_mul(limb_dir(F, U, th), b["thigh"] * hem_t))
        prims.append(Capsule(h, hem, b["thigh_r"] + 0.5, b["thigh_r"] + 0.9,
                             lambda hit: shade_tag(hit["n"], cl[0], cl[1]) if hit["t"] < 0.9 else cl[1], g,
                             caps=(True, False)))
        mark("hem", right)
        prims.append(Capsule(knee, ankle, b["shin_r"] * 1.05, b["shin_r"] * 0.75,
                             lambda hit: shade_tag(hit["n"], sock[0], sock[1]) if hit["t"] > 0.62
                             else shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        mark("shin", right)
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
        mark("shoe", right)
        prims[-1].sole_z = base[2] - 0.55
        return ankle

    nl, fl = pose["near_leg"], pose["far_leg"]
    ank_r = leg(True, nl)
    ank_l = leg(False, fl)

    # ---- torso: two side-by-side capsules give it width as well as depth
    num = look.get("number")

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
        if num and fwd_ < -b["torso_r"] * 0.55 and number_pixel(num, across, up, sh_up - 2.2):
            return "trim0"                                    # the number on the back
        if num and fwd_ > b["torso_r"] * 0.6 and number_pixel(num, -across * 1.6, up * 1.6, (sh_up - 3.4) * 1.6):
            return "trim1"                                    # a smaller one on the front
        return shade_tag(hit["n"], "jersey0", "jersey1")
    torso_r = torso_d
    lat = torso_lat
    for s in (1, -1):
        lo = v_add(hip, v_add(v_mul(tdir, 2.0), v_mul(R, s * lat * 0.85)))
        hi = v_add(hip, v_add(v_mul(tdir, sh_up - 1.0), v_mul(R, s * lat)))
        prims.append(Capsule(lo, hi, torso_r, torso_r * 1.02, jersey_mat, "body"))
        mark("torso")
    if b["belly"]:
        bl = v_add(hip, v_add(v_mul(tdir, 3.4), v_mul(F, 1.4)))
        prims.append(Capsule(bl, v_add(bl, v_mul(tdir, 1.6)), b["torso_r"] * 0.8, None, jersey_mat, "body"))
        mark("torso")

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
        mark("seat")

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
        prims.append(Sphere(s, 1.55, lambda hit: shade_tag(hit["n"], "jersey0", "jersey1"), "body"))
        mark("shoulder", right)
        prims.append(Capsule(s, elbow, b["arm_r"], b["arm_r"] * 0.95,
                             lambda hit: shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        mark("upper", right)
        prims.append(Capsule(elbow, hand, b["arm_r"] * 0.9, b["arm_r"] * 0.85,
                             lambda hit: shade_tag(hit["n"], sk[0], sk[1], sk[2]), g))
        mark("fore", right)
        prims.append(Sphere(hand, 1.6, lambda hit: shade_tag(hit["n"], sk[0], sk[1]), g))
        mark("hand", right)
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

    # ---- the ball: one spec, or a blend of two for in-between frames
    def ball_part(sp):
        kind, a_, b_ = sp[:3]
        dep = sp[3] if len(sp) > 3 else G.BALL_DEPTH[kind]
        if kind == "near":
            return v_add(hand_r, comb((F, a_), (U, -b_))), False, dep
        if kind == "far":
            return v_add(hand_l, comb((F, a_), (U, -b_))), False, dep
        if kind == "between":
            return v_add(v_mul(v_add(hand_r, hand_l), 0.5), comb((F, a_), (U, -b_))), False, dep
        if kind == "hip":
            return v_add(hip, comb((F, a_), (U, -b_), (R, dep * 4.0))), False, dep
        return comb((F, a_), (R, dep * 4.0)), True, dep             # on the floor: height set once placed
    spec = pose.get("ball")
    parts = []
    if spec:
        if spec[0] == "lerp":
            _, sa, sb, t = spec
            parts = [ball_part(sa) + (1 - t,), ball_part(sb) + (t,)]
        else:
            parts = [ball_part(spec) + (1.0,)]
    return prims, {"ball_parts": parts, "hc": hc, "F": F, "R": R, "U": U, "tdir": tdir, "hip": hip, "hand_r": hand_r, "hand_l": hand_l, "ankles": (ank_r, ank_l), "ball": None,
                   "ball_ground": False}


_STAND = {}


def stand_hip_height():
    """Hip height above the floor when standing, per body (jumps rise from it)."""
    key = id(G.B)
    if key not in _STAND:
        prims, _ = build(G.STAND_POSE, 0, {})
        _STAND[key] = -min(min(p.a[2] - p.ra, p.b[2] - p.rb) for p in prims)
    return _STAND[key]


def raster(pose, yaw, look=None):
    """Ray-cast the body (no hair) once. Returns the state compose() and the
    pipeline helpers work from: per pixel depth, tag, group and the part it
    came from."""
    look = look or {}
    yaw = yaw + pose.get("turn", 0)                   # a spin turns the body within the animation
    prims, info = build(pose, yaw, look)
    if "lift" in pose:
        lowest = -stand_hip_height() - pose.get("lift", 0)
    else:
        lowest = min(min(p.a[2] - p.ra, p.b[2] - p.rb) for p in prims)   # feet on the floor
    # bob > 0 sinks the upper body (legs stay planted); bob < 0 lifts it all
    bob = pose.get("bob", 0)
    for pr in prims:
        pr.shift(-min(bob, 0) if pr.group.startswith("leg") else -bob)
        if hasattr(pr, "sole_z"):
            pr.sole_z += -min(bob, 0)
    info["hc"] = (info["hc"][0], info["hc"][1], info["hc"][2] - bob)
    for k in ("hand_r", "hand_l"):
        info[k] = (info[k][0], info[k][1], info[k][2] - bob)
    ox, oz = G.HIP_X, lowest
    parts = info.get("ball_parts") or []
    if parts:
        pts, w_sum, dep = (0.0, 0.0, 0.0), 0.0, 0.0
        for pt, ground, d, w in parts:
            pt = (pt[0], pt[1], oz + G.BALL_R) if ground else (pt[0], pt[1], pt[2] - bob)
            pts = v_add(pts, v_mul(pt, w))
            dep += d * w
            w_sum += w
        info["ball"] = v_mul(pts, 1.0 / w_sum)
        info["side_depth"] = dep / w_sum
        info["ball_ground"] = all(g for _, g, _, _ in parts)
    depth, tag, group, src = {}, {}, {}, {}
    for pr in prims:                                          # only scan each primitive's own box
        x0 = max(0, int(math.floor(pr.box[0] + ox)))
        x1 = min(FRAME_W - 1, int(math.ceil(pr.box[1] + ox)))
        y0 = max(0, int(math.floor(GROUND + 1 - (pr.box[3] - oz))))
        y1 = min(FRAME_H - 1, int(math.ceil(GROUND + 1 - (pr.box[2] - oz))))
        for py in range(y0, y1 + 1):
            z = oz + (GROUND + 1 - (py + 0.5))
            for px in range(x0, x1 + 1):
                h = pr.hit((px + 0.5) - ox, z)
                if h is None:
                    continue
                q = (px, py)
                if q in depth and h["y"] >= depth[q]:
                    continue
                t = pr.mat(h)
                if t is None:
                    continue
                depth[q], tag[q], group[q], src[q] = h["y"], t, pr.group, (pr, h)
    clipped = any(pr.box[0] + ox < 0 or pr.box[1] + ox >= FRAME_W for pr in prims if pr.group != "head") and False
    return {"depth": depth, "tag": tag, "group": group, "src": src, "info": info, "ox": ox, "oz": oz,
            "yaw": yaw, "look": look, "clipped": clipped}


def _screen(st, p):
    return (p[0] + st["ox"], GROUND + 1 - (p[2] - st["oz"]))


def _outline(depth, tag, group, region=None):
    """Outline pixels around the silhouette, and where a part sits clearly in
    front of another (another group, 1.6 px nearer). Optionally only within region."""
    out = {}
    for (px, py), d in depth.items():
        if region and not (region[0] <= px <= region[2] and region[1] <= py <= region[3]):
            continue
        for q in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1)):
            if q not in tag:
                out[q] = "outline"
            elif group[q] != group[(px, py)] and depth[q] > d + 1.6:
                out[q] = "outline"
    return out


BOOT_TOP = 0.42


def _finish(st, boots=False):
    """Final body tags: wear regions on the skin (sleeves, wristbands, long
    shorts, tall socks, trousers) and, for boots, the boot over shin and shoe."""
    out = {}
    for q, t in st["tag"].items():
        pr, h = st["src"][q]
        k = pr.kind
        base = t
        if boots and k == "shin" and h["t"] >= BOOT_TOP:
            lit = v_dot(h["n"], LIGHT) >= -0.12
            out[q] = "bsb" if h["t"] < BOOT_TOP + 0.08 else ("bs0" if lit else "bs1")
            continue
        if boots and k == "shoe":
            out[q] = "bh0" if h["p"][2] < pr.sole_z else ("bv0" if v_dot(h["n"], LIGHT) >= -0.12 else "bv1")
            continue
        if base.startswith("skin"):
            near = "sn" if pr.right else "sf"
            if k == "upper":
                t = G.wear(base, "sa") if h["t"] < 0.55 else G.wear(base, "sb", near)
            elif k == "fore":
                t = G.wear(base, "sb", near, "wr") if h["t"] > 0.72 else G.wear(base, "sb", near)
            elif k == "thigh":
                t = G.wear(base, "tl")
            elif k == "shin":
                t = G.wear(base, "pl", "sh") if h["t"] > 0.18 else G.wear(base, "pl")
        out[q] = t
    return out


def compose(st, hair=None, facial=None, headwear=None, boots=False, base=None):
    """Pixels for the frame with optional hair / facial hair / headwear (cached
    3D overlays, depth-tested against the body) and boots."""
    if base is None:
        depth, group = st["depth"], st["group"]
        tag = _finish(st, boots)
        out = dict(tag)
        out.update({q: v for q, v in _outline(depth, tag, group).items() if q not in tag})
        out.update(_outline(depth, tag, group))
        base = out
        if not (hair or facial or headwear):
            return {p: t for p, t in base.items() if 0 <= p[0] < FRAME_W and 0 <= p[1] < FRAME_H}
    depth, tag, group = dict(st["depth"]), _finish(st, boots), dict(st["group"])
    hc = st["info"]["hc"]
    changed = []
    for name, facial_, table in ((facial, True, None), (hair, False, None), (headwear, False, "headwear")):
        if not name:
            continue
        spr = hair_sprite(name, st["yaw"], facial_, table)
        cover = {}
        for (dx2, dz2), (t, dy) in spr.items():
            px = int(math.floor(hc[0] + dx2 / 2 + 0.25 + st["ox"]))
            py = int(math.floor(GROUND + 1 - (hc[2] + dz2 / 2 + 0.25 - st["oz"])))
            y = hc[1] + dy
            if (px, py) in cover and cover[(px, py)][1] <= y:
                continue
            cover[(px, py)] = (t, y)
        for q, (t, y) in cover.items():
            if q not in depth or y < depth[q] - 0.3:
                depth[q], tag[q], group[q] = y, t, "head"
                changed.append(q)
    out = dict(base)
    if changed:
        _composite_overlay(out, base, changed, depth, tag, group)
        if HAIR_CAL is not None and (hair or facial) and not headwear:
            _calibrate_shading(out, base, st, hair, facial)
    return {p: t for p, t in out.items() if 0 <= p[0] < FRAME_W and 0 <= p[1] < FRAME_H}


def _composite_overlay(out, base, changed, depth, tag, group):
    """Write an overlay's pixels into out: its own pixels and the outlines round
    them; every other pixel keeps exactly what the plain frame had."""
    cset = set(changed)
    for q in changed:
        out[q] = tag[q]
    xs = [q[0] for q in changed]
    ys = [q[1] for q in changed]
    region = (min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2)
    for q, v in _outline(depth, tag, group, (region[0] - 1, region[1] - 1, region[2] + 1, region[3] + 1)).items():
        if q not in cset and (q not in base or base[q] == "outline" or (q in depth and q in tag)):
            if q in base and base[q] != "outline" and q not in cset:
                neighbours = ((q[0] + 1, q[1]), (q[0] - 1, q[1]), (q[0], q[1] + 1), (q[0], q[1] - 1))
                if not any(n in cset for n in neighbours):
                    continue                              # only outline next to the overlay itself
            out[q] = v


# ------------------------------------------------------------------ hair shading calibration
# The game tints a hair mask with the hair colour and draws the detail layer
# on top untinted, so light detail pixels lighten every hair colour (a grey
# sheen on black hair) and dark ones set how much shadow it has. The 3D hair
# shells sit a pixel proud of the skull and use more highlights and less
# shade than the hand-drawn side view, so each style is re-balanced here to
# the side view's measured shading (tools/calibrate_hair_shading.py writes
# the table, tools/measure_hair_shading.py checks it):
#   out:     alpha of the overlay's outline, drawn as hair darkened by it
#            (tinted, so it adds no light; -1 = no outline, the base tag)
#   keep_hi: fraction of highlight pixels kept (the best-lit ones)
#   shade:   fraction of base pixels turned to shade (> 0, the least lit
#            first) or of shade pixels turned to base (< 0, the most lit first)
#   fill:    fraction of see-through (faded) hair made opaque shade, least lit
#            first, so the hair covers the scalp as much as the side view's
#   dim_fixed: 0..1 fraction of gold beads drawn in shaded gold, 1..2 then
#            that fraction of those in deep gold (least lit first)
# per body ({body: {"hair/<style>" or "facial/<style>": {...}}}): the side
# view's own hair sits differently on each build, so each body matches its own.
HAIR_CAL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hair_shading.json")
try:
    import json as _json
    with open(HAIR_CAL_PATH) as _fh:
        HAIR_CAL = _json.load(_fh)
except FileNotFoundError:
    HAIR_CAL = {}
# tag families: base, shade, faded base, faded shade, highlight, outline prefix
HAIR_TAGS = dict(base="hair0", shade="hair1", faded="hairF", faded_shade="hairF1", hi="hairL", out="hairO")
FACIAL_TAGS = dict(base="fh0", shade="fh1", faded="stub", faded_shade=None, hi="fh2", out="fhO")
SCREEN_LIGHT = (-0.6, -0.8)                 # toward the light on screen (upper left)
FIXED_DIM = {"gold": "gold_dk", "gold_dk": "gold_deep"}   # dim_fixed: beads in shade (least lit first)


def _calibrate_shading(out, base, st, hair, facial):
    """Re-balance an overlay's shading tags in place (see HAIR_CAL)."""
    hc = st["info"]["hc"]
    cx, cy = hc[0] + st["ox"], GROUND + 1 - (hc[2] - st["oz"])

    def lit(q):
        return (q[0] - cx) * SCREEN_LIGHT[0] + (q[1] - cy) * SCREEN_LIGHT[1]

    mine = [q for q, t in out.items() if base.get(q) != t]
    for name, fam, owns_outline in ((hair, HAIR_TAGS, True), (facial, FACIAL_TAGS, not hair)):
        if not name:
            continue
        p = HAIR_CAL.get(G.BODY_NAME, {}).get(("facial/" if fam is FACIAL_TAGS else "hair/") + name)
        if not p:
            continue
        if p.get("fill") and fam["faded_shade"]:
            faded = sorted((q for q in mine if out[q] == fam["faded"]), key=lit)
            for q in faded[:int(round(p["fill"] * len(faded)))]:
                out[q] = fam["shade"]
        his = sorted((q for q in mine if out[q] == fam["hi"]), key=lit, reverse=True)
        for q in his[int(round(p["keep_hi"] * len(his))):]:
            out[q] = fam["base"]
        sh = p["shade"]
        if sh > 0:
            cand = sorted((q for q in mine if out[q] == fam["base"] or
                           (fam["faded_shade"] and out[q] == fam["faded"])), key=lit)
            for q in cand[:int(round(sh * len(cand)))]:
                out[q] = fam["shade"] if out[q] == fam["base"] else fam["faded_shade"]
        elif sh < 0:
            cand = sorted((q for q in mine if out[q] in (fam["shade"], fam["faded_shade"])), key=lit, reverse=True)
            for q in cand[:int(round(-sh * len(cand)))]:
                out[q] = fam["base"] if out[q] == fam["shade"] else fam["faded"]
        dim = p.get("dim_fixed", 0.0)
        for step in (0, 1):                       # 0..1: gold -> gold_dk, 1..2: gold_dk -> gold_deep
            f = max(0.0, min(1.0, dim - step))
            if f:
                src = {k for k, v in FIXED_DIM.items() if (k == "gold") == (step == 0)}
                beads = sorted((q for q in mine if out[q] in src), key=lit)
                for q in beads[:int(round(f * len(beads)))]:
                    out[q] = FIXED_DIM[out[q]]
        if owns_outline:
            a = p["out"]
            fill = fam["faded"] if fam is FACIAL_TAGS else fam["base"]
            for q in mine:
                if out[q] == "outline":
                    out[q] = fill if a < 0 else "%s%d" % (fam["out"], a)


def _ball_depth(st):
    """ballDepth as the side view means it (+1 near the camera, in front of the
    body; -1 far side, behind it), turned with the player: the pose's own
    near / far side depth weighed by how much the player's right faces the
    camera, plus in front of / behind the body by how much he faces it."""
    info = st["info"]
    d = info.get("side_depth")
    if d is None:
        return 0.0
    F, R_ = info["F"], info["R"]
    fwd = v_dot(v_sub(info["ball"], info["hip"]), F)
    toward = d * (-R_[1]) + (1.0 if fwd >= 0 else -1.0) * (-F[1])
    return round(max(-1.0, min(1.0, toward)), 2)


def _ball(st):
    info = st["info"]
    if info["ball"] is None:
        return None
    bp = info["ball"]
    dep = _ball_depth(st)
    sx, sy = _screen(st, bp)
    return (sx, sy, dep)


def render(pose, yaw, look):
    """Pixels {(x, y): tag} in the 64 x 80 frame (feet on GROUND, jumps
    raised from standing height like the side view), plus the ball."""
    st = raster(pose, yaw, look)
    px = compose(st, look.get("hair"), look.get("facial"), look.get("headwear"), look.get("boots", False))
    return px, {"ball": _ball(st)}


def render_compat(pose, yaw):
    """The plain frame and an info dict shaped like generate_sprites.render()'s,
    so build_body() can take 3D frames as they are."""
    st = raster(pose, yaw)
    info = st["info"]
    bald = compose(st)
    F, R_, tdir, hip = info["F"], info["R"], info["tdir"], info["hip"]
    b = G.B
    print_uv, leg_uv = {}, {}
    for q, (pr, h) in st["src"].items():
        rel = v_sub(h["p"], hip)
        if pr.kind == "torso":
            up = v_dot(rel, tdir)
            phi = math.atan2(abs(v_dot(rel, R_)), v_dot(rel, F))            # 0 at the chest .. pi at the back
            print_uv[q] = (up, b["torso_r"] * math.cos(phi))
        elif pr.kind == "seat":
            leg_uv[q] = (-v_dot(rel, tdir), v_dot(rel, F))
        elif pr.kind in ("thigh", "hem"):
            leg_uv[q] = (h["t"] * b["thigh"] * (0.68 if pr.kind == "hem" else 1.0), v_dot(h["n"], F) * b["thigh_r"])
        elif pr.kind == "shin":
            leg_uv[q] = (b["thigh"] + h["t"] * b["shin"], v_dot(h["n"], F) * b["shin_r"])
    # the game's own layers (2k-league tools/sprites/generate_store.py, here in 3D):
    # shirt hem = trim / shorts pixels 0..2.6 art px up the torso from the hip;
    # court designs on the shorts (across each leg's span on screen, from its
    # outer edge, like the side view's) and on the sneakers (heel to toe)
    hem_px, shorts_px, shoe_px, leg_rows = set(), {}, {}, {}
    for q, (pr, h) in st["src"].items():
        t_ = st["tag"].get(q)
        if t_ is None:
            continue
        base_t = G.split_tag(t_)[0]
        if pr.kind == "seat" and base_t in ("trim0", "shorts0", "shorts1"):
            if 0.0 <= v_dot(v_sub(h["p"], hip), tdir) <= 2.6:
                hem_px.add(q)
        if pr.kind in ("seat", "thigh", "hem") and base_t in ("shorts0", "shorts1", "shorts2"):
            right = pr.right if pr.kind != "seat" else v_dot(v_sub(h["p"], hip), R_) >= 0
            leg_rows.setdefault((right, q[1]), []).append(q[0])
        if pr.kind == "shoe" and base_t in ("shoe0", "shoe1"):
            shoe_px[q] = h["t"]                               # 0 = heel, 1 = toe
    # shorts: per leg and row, how far in from the leg's outer edge on screen
    # (the side away from the other leg), as a fraction of the leg's width there
    centre = {}
    for (right, _), xs in leg_rows.items():
        c_ = centre.setdefault(right, [0.0, 0])
        c_[0] += sum(xs)
        c_[1] += len(xs)
    centre = {k: v[0] / v[1] for k, v in centre.items()}
    for (right, row), xs in leg_rows.items():
        x0, x1 = min(xs), max(xs)
        other = centre.get(not right)
        out_right = (centre[right] >= other) if other is not None else (R_[0] >= 0) == right
        w_ = max(1, x1 - x0 + 1)
        for x in xs:
            shorts_px[(x, row)] = ((x1 - x) if out_right else (x - x0)) / w_
    # the hot dog suit's bun pants: the legs and seat in toasted bun colors
    dog_legs = {}
    for q, (pr, h) in st["src"].items():
        if pr.kind in ("seat", "thigh", "hem", "shin"):
            lt = v_dot(h["n"], LIGHT)
            key = "crust_hi" if lt > 0.45 else ("crust" if lt > -0.2 else "crust_dk")
            dog_legs[q] = G.HOT_DOG[key] + (255,)
    peel_flaps = _peel_flaps(st)
    car_extras = _car_extras(st, pose)
    hc = info["hc"]
    neck = v_sub(hc, comb((info["U"], HEAD_UP), (F, HEAD_FWD)))
    nx, ny = _screen(st, neck)
    head_origin = (int(round(nx)) - G.HEAD_ANCHOR[0], int(round(ny)) - G.HEAD_ANCHOR[1])
    legs = [q[1] for q, (pr, h) in st["src"].items() if pr.group.startswith("leg")]
    ball = _ball(st)
    out = {
        "hip": _screen(st, hip),
        "near_hand": _screen(st, info["hand_r"]),
        "far_hand": _screen(st, info["hand_l"]),
        "ball": [ball[0], ball[1]] if ball else None,
        "ball_depth": round(ball[2], 2) if ball else None,
        "lift": max(0, GROUND - max(legs)) if legs else 0,
        "clipped": any(not (0 <= q[0] < FRAME_W and 0 <= q[1] < FRAME_H) for q in st["tag"]),
        "head_origin": head_origin,
        "print_uv": print_uv, "leg_print_uv": leg_uv,
        "peel_flaps": peel_flaps, "car_extras": car_extras,
        "dog_extras": dog_legs,
        "hem_px": hem_px, "shorts_design": shorts_px, "shoe_design": shoe_px,
        "restyle": lambda style, fac, hw=None: compose(st, style, fac, hw, base=bald),
        "booted": lambda: compose(st, boots=True),
    }
    return bald, out



# ------------------------------------------------------------------ costume extras in 3D
def _splatter(st):
    """A depth-tested pixel writer for extras: put(p3, colour, over) draws a 3D
    point where it isn't hidden by the body; over(q) says which body pixels
    it may cover when it is nearer (default: any)."""
    depth, out, zbuf = st["depth"], {}, {}

    def put(p3, col, over=None):
        sx, sy = _screen(st, p3)
        q = (int(math.floor(sx)), int(math.floor(sy)))
        if not (0 <= q[0] < FRAME_W and 0 <= q[1] < FRAME_H):
            return
        d = p3[1]
        if q in depth and (d > depth[q] - 0.3 or (over and not over(q))):
            return                                            # behind the body, or a part it must not cover
        if q in zbuf and zbuf[q] <= d:
            return
        zbuf[q] = d
        out[q] = col
    return put, out, zbuf


def _ring(out, depth, col):
    """A dark outline round extras where they stick out into empty space."""
    for (x, y) in list(out):
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in out and n not in depth and 0 <= n[0] < FRAME_W and 0 <= n[1] < FRAME_H:
                out[n] = col


def _peel_flaps(st):
    """Banana-peel flaps: four strips that hang from the waist all round the
    body and curl outward past the legs (never over the arms or torso)."""
    info, b = st["info"], G.B
    F, R_, tdir, hip = info["F"], info["R"], info["tdir"], info["hip"]
    BAN = G.BANANA
    put, out, _ = _splatter(st)

    def legs_only(q):
        pr = st["src"].get(q)
        return pr is not None and (pr[0].kind in ("thigh", "hem", "shin", "shoe", "seat"))
    waist = v_add(hip, v_mul(tdir, 1.6))
    flap_r, length = b["hip_r"] + 0.4, b["thigh"] * 1.25
    for a_deg in (25, 155, 215, 335):
        a = math.radians(a_deg)
        radial = comb((F, math.cos(a)), (R_, math.sin(a)))
        tang = comb((F, -math.sin(a)), (R_, math.cos(a)))
        outside = radial[1] < 0                               # we see the strip's outer (peel) face
        steps = int(length * 3)
        for k in range(steps + 1):
            t = k / steps
            centre = comb((waist, 1.0), (radial, flap_r + 3.6 * t * t), (tdir, -t * length))
            w = 1.8 * (1 - 0.45 * t)
            for jj in range(-int(w * 2), int(w * 2) + 1):
                j_ = jj / 2
                curl = abs(j_) >= w - 0.8                     # the edges curl out and show the inside
                p3 = v_add(centre, v_add(v_mul(tang, j_), v_mul(radial, 0.5 if curl else 0.0)))
                if t > 0.86:
                    col = BAN["end"]
                elif (curl and t > 0.15) or not outside:
                    col = BAN["inner"]
                elif jj == 0:
                    col = BAN["peel_ridge"]
                else:
                    lit = v_dot(radial, LIGHT) + 0.3 * j_ * v_dot(tang, LIGHT)
                    col = BAN["peel_hi"] if lit > 0.05 else BAN["peel"]
                put(p3, col + (255,), legs_only)
    _ring(out, st["depth"], (60, 36, 10, 255))
    return out


def _car_extras(st, pose):
    """The rocket car: a box standing on its tail round the torso (windows and
    roof on the back, the skirt on the front), wheels at the feet and at the
    hands (the spokes turn with the legs), and a boost flame out of the tail."""
    info, b = st["info"], G.B
    F, R_, tdir, hip = info["F"], info["R"], info["tdir"], info["hip"]
    depth = st["depth"]
    put, out, zbuf = _splatter(st)
    top_u, bot_u, half, wide = b["neck"] + 2.0, -b["thigh"] * 0.9, 7.0, 4.2
    # ---- the body: ray-cast the box (the camera looks along +Y)
    corners = [comb((hip, 1.0), (tdir, u_), (F, v_), (R_, w_)) for u_ in (bot_u, top_u) for v_ in (-half, half)
               for w_ in (-wide, wide)]
    sxs = [_screen(st, c_)[0] for c_ in corners]
    sys_ = [_screen(st, c_)[1] for c_ in corners]
    axes = ((tdir, bot_u, top_u), (F, -half, half), (R_, -wide, wide))
    body = {}
    for py in range(max(0, int(min(sys_)) - 1), min(FRAME_H, int(max(sys_)) + 2)):
        for px in range(max(0, int(min(sxs)) - 1), min(FRAME_W, int(max(sxs)) + 2)):
            o = (px + 0.5 - st["ox"], -100.0, GROUND + 1 - (py + 0.5) + st["oz"])
            rel = v_sub(o, hip)
            t0, t1, face = -1e9, 1e9, None
            for k_, (ax, lo, hi) in enumerate(axes):
                o_, d_ = v_dot(rel, ax), ax[1]
                if abs(d_) < 1e-9:
                    if not (lo <= o_ <= hi):
                        t0 = 1e9
                    continue
                ta, tb = (lo - o_) / d_, (hi - o_) / d_
                side = -1 if ta < tb else 1
                if ta > tb:
                    ta, tb = tb, ta
                if ta > t0:
                    t0, face = ta, (k_, side)
                t1 = min(t1, tb)
            if t0 > t1 or face is None:
                continue
            hit = v_add(o, (0.0, t0, 0.0))
            r_ = v_sub(hit, hip)
            u_, v_, w_ = v_dot(r_, tdir), v_dot(r_, F), v_dot(r_, R_)
            q = (px, py)
            if q in depth and hit[1] > depth[q] - 0.3:
                continue                                      # an arm (or the ball) in front of the car
            k_, sd = face
            if k_ == 2:                                       # the doors: as the side view draws them
                if 2.0 < u_ < top_u and -6.2 < v_ < -2.2:
                    col = (18, 60, 150) if 6.0 < u_ < 6.9 else \
                        ((170, 215, 250) if math.floor(u_ * 0.8 - v_) % 4 == 0 else (44, 64, 98))
                elif v_ < -6.2:
                    col = (110, 170, 255)
                elif v_ > 6.0:
                    col = (24, 24, 30)
                elif 2.3 < v_ < 3.5 and u_ < 9.0:
                    col = (255, 140, 30)
                elif 3.5 <= v_ < 4.0 and u_ < 9.0:
                    col = (245, 245, 250)
                elif abs(v_ - 0.6) < 0.5 and -1 < u_ < 8:
                    col = (18, 60, 150)
                elif u_ < bot_u + 1.2:
                    col = (24, 24, 30)
                else:
                    col = (30, 100, 230)
            elif k_ == 1:                                     # roof (back) / underside (front)
                if sd < 0:
                    col = ((44, 64, 98) if 2.0 < u_ < top_u - 1.0 and abs(w_) < wide - 1.0 else (110, 170, 255))
                else:                                         # the chassis: a centre rib and two axles
                    col = (44, 46, 56) if (abs(w_) < 0.6 or abs(u_ - (bot_u + 2.0)) < 0.5
                                           or abs(u_ - (top_u - 4.0)) < 0.5) else (24, 24, 30)
            else:                                             # the nose (top) and the tail bumper
                col = (30, 100, 230) if sd > 0 else (24, 24, 30)
            body[q] = (col + (255,), hit[1])
    for q, (col, d) in body.items():
        out[q], zbuf[q] = col, d
    for (x, y) in list(body):                                 # crisp dark edge (drawn over the outlines)
        if any(n not in body and (n not in depth or depth[n] > body[(x, y)][1])
               for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
            out[(x, y)] = (20, 20, 26, 255)
    # ---- boost flame out of the tail, down and back
    spin = math.radians(pose["near_leg"][0] * 3 + pose["far_leg"][0] * 2)
    noz = comb((hip, 1.0), (tdir, bot_u + 0.5), (F, -4.0))
    fdir = v_norm(comb((tdir, -0.85), (F, -0.55)))
    fl_len = 8.0 + 1.5 * math.sin(spin * 3)
    for k in range(int(fl_len * 3)):
        t = k / (fl_len * 3)
        c_ = v_add(noz, v_mul(fdir, t * fl_len))
        w = 2.2 * (1 - t) + 0.4
        col = (255, 250, 210) if t < 0.25 else (255, 200, 60) if t < 0.55 else (255, 120, 30) if t < 0.8 \
            else (220, 50, 30)
        for jj in range(-2, 3):
            for kk in range(-2, 3):
                p3 = comb((c_, 1.0), (F, jj * w / 4), (R_, kk * w / 4))
                q = tuple(int(math.floor(v)) for v in _screen(st, p3))
                if q not in out:
                    put(p3, col + (255,))
    # ---- wheels: discs facing sideways, at the feet and at the hands
    CAR = {"tire": (28, 28, 34, 255), "wall": (64, 64, 72, 255), "rim": (196, 202, 214, 255),
           "hub": (112, 118, 130, 255), "spoke": (60, 64, 74, 255)}
    ank_r, ank_l = info["ankles"]
    for c_, r in ((ank_l, 3.0), (ank_r, 3.2), (info["hand_l"], 3.1), (info["hand_r"], 3.4)):
        steps = int(r / 0.3) + 1
        for i in range(steps + 1):
            rr = r * i / steps
            n_t = max(8, int(2 * math.pi * rr / 0.3))
            for k in range(n_t):
                th = 2 * math.pi * k / n_t
                if rr > r - 1.0:
                    col = CAR["tire"]
                elif rr > r - 1.7:
                    col = CAR["wall"]
                elif rr < 0.8:
                    col = CAR["hub"]
                else:
                    col = CAR["spoke"] if (th - spin) % (math.pi / 2) < 0.45 else CAR["rim"]
                for w_ in (-0.6, 0.0, 0.6):
                    p3 = comb((c_, 1.0), (tdir, math.cos(th) * rr), (F, math.sin(th) * rr), (R_, w_))
                    sx, sy = _screen(st, p3)
                    q = (int(math.floor(sx)), int(math.floor(sy)))
                    if not (0 <= q[0] < FRAME_W and 0 <= q[1] < FRAME_H):
                        continue
                    if q in zbuf and zbuf[q] <= p3[1]:
                        continue
                    if q in depth and p3[1] > depth[q] - 0.3:
                        continue
                    zbuf[q], out[q] = p3[1], col
    _ring(out, depth, (20, 20, 26, 255))
    return out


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
