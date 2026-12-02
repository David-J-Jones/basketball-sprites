"""Hand-built 3D hair and facial hair for render3d.

Every style is real geometry around the head, in the head's own frame:
f forward, r to the player's right, u up, in art px from the head centre
(the skull is a sphere of radius HEAD_R). A style is a list of primitives
(render3d.Capsule / Sphere in that local frame) whose material picks a tag
from the local hit point, so each style keeps its look (fades, waves,
cornrow rows, a side part, curl highlights) from every direction.
"""
import math

HEAD_R = 5.4


# ------------------------------------------------------------------ helpers
def hairline(nf, nr, nu, front, side, back):
    """Is a direction on the head above the hairline? front / side / back
    are the hairline heights (as nu, -1..1) at the forehead, over the ears and
    at the nape, blended smoothly round the head."""
    h2 = nf * nf + nr * nr or 1e-6
    level = (front * max(nf, 0) ** 2 + back * max(-nf, 0) ** 2 + side * nr * nr) / h2
    return nu >= level


def lit_tag(n, light, a="hair0", b="hair1", thr=-0.1):
    return a if n[0] * light[0] + n[1] * light[1] + n[2] * light[2] >= thr else b


def speck(p, k=5, a=1.7, b=1.3):
    return (int(math.floor(p[0] * a)) + int(math.floor(p[2] * b)) + int(math.floor(p[1]))) % k == 0


class Local:
    """Turns local (f, r, u) into world offsets for a facing, and back."""

    def __init__(self, F, R, U):
        self.F, self.R, self.U = F, R, U

    def w(self, f, r, u):
        F, R, U = self.F, self.R, self.U
        return (F[0] * f + R[0] * r + U[0] * u, F[1] * f + R[1] * r + U[1] * u, F[2] * f + R[2] * r + U[2] * u)

    def l(self, v):
        F, R, U = self.F, self.R, self.U
        return (v[0] * F[0] + v[1] * F[1] + v[2] * F[2], v[0] * R[0] + v[1] * R[1] + v[2] * R[2],
                v[0] * U[0] + v[1] * U[1] + v[2] * U[2])


def unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


# ------------------------------------------------------------------ hair styles
def styles(R3, L, light):
    """name -> list of primitives (built lazily per facing)."""
    Cap, Sph = R3.Capsule, R3.Sphere

    def cap(thick, front, side, back, tag_fn=None, centre=(0, 0, 0.15)):
        def mat(hit):
            nf, nr, nu = L.l(hit["n"])
            if not hairline(nf, nr, nu, front, side, back):
                return None
            if tag_fn:
                return tag_fn(hit, nf, nr, nu)
            return lit_tag(hit["n"], light)
        return Sph(L.w(*centre), HEAD_R + thick, mat, "hair")

    def strand(a, b, r0, r1, tags=("hair0", "hair1"), tip=None):
        def mat(hit):
            if tip and hit["t"] > (0.955 if tip == "gold" else 0.86):
                if tip == "gold":                             # beads: lit on the light side, deep gold in shade
                    return "gold" if sum(x * y for x, y in zip(hit["n"], light)) > 0.5 else "gold_dk"
                return tip
            return lit_tag(hit["n"], light, *tags)
        return Cap(L.w(*a), L.w(*b), r0, r1, mat, "hair")

    def blob(c, r, cut=None, tag_fn=None):
        def mat(hit):
            lf, lr, lu = L.l(hit["p_rel"])
            if cut and cut(lf, lr, lu):
                return None
            if tag_fn:
                return tag_fn(hit)
            return lit_tag(hit["n"], light)
        return Sph(L.w(*c), r, mat, "hair")

    face_window = lambda f, r, u: f > 2.2 and u < 1.6 and abs(r) < 4.6      # noqa: E731

    def curly_tags(hit, *_):
        lt = sum(a * b for a, b in zip(hit["n"], light))
        if lt > 0.15 and speck(hit["p"], 5):
            return "hairL"                                    # curl highlights, on the lit side only
        if lt < -0.35 and speck(hit["p"], 4, 1.3, 1.9):
            return "hair0"                                    # a few curls catching light in the shade
        return lit_tag(hit["n"], light)

    out = {}
    out["buzz"] = lambda: [cap(0.2, 0.55, 0.12, -0.45, lambda h, *a: "hairF")]
    out["crew"] = lambda: [cap(0.55, 0.5, 0.15, -0.5,
                               lambda h, nf, nr, nu: "hairL" if nu > 0.75 and speck(h["p"], 6) else lit_tag(h["n"], light))]
    out["fade"] = lambda: [cap(0.65, 0.5, 0.05, -0.55,
                               lambda h, nf, nr, nu: lit_tag(h["n"], light) if nu > 0.42 else "hairF")]
    out["waves"] = lambda: [cap(0.4, 0.5, 0.15, -0.5,
                                lambda h, nf, nr, nu: ("hairL", "hair0", "hair1")[
                                    int(math.acos(max(-1, min(1, nu * 0.9 - nf * 0.4))) * 6) % 3])]
    out["cornrows"] = lambda: [cap(0.45, 0.5, 0.1, -0.55,
                                   lambda h, nf, nr, nu: "hairF" if int(math.floor(nr * 7 + 0.5)) % 2 == 0
                                   else lit_tag(h["n"], light))]

    def curly():
        def mat(hit, nf, nr, nu):
            return curly_tags(hit)
        prims = [cap(1.1, 0.45, 0.1, -0.5, mat)]
        for k in range(10):                                   # curls round the hairline
            a = math.radians(k * 36)
            prims.append(blob((math.cos(a) * 4.4, math.sin(a) * 4.4, 3.2), 2.0, tag_fn=curly_tags))
        return prims
    out["curly"] = curly

    out["afro"] = lambda: [blob((-0.6, 0, 2.1), 8.0,
                                cut=lambda f, r, u: (f > 1.0 and u < 0.9 and abs(r) < 5.0) or u < -2.8,
                                tag_fn=curly_tags),
                           cap(0.3, 0.5, 0.1, -0.5)]

    def high_top():
        def mat(hit):
            lf, lr, lu = L.l(hit["p_rel"])
            if lu < 1.6 and lf > 1.5:
                return None
            if sum(a * b for a, b in zip(hit["n"], light)) > 0.15 and speck(hit["p"], 6):
                return "hairL"
            return lit_tag(hit["n"], light)
        prims = [cap(0.3, 0.45, 0.0, -0.55, lambda h, *a: "hairF")]
        for k in range(4):                                    # a flat-topped column, slightly wider at the top
            u = 2.0 + k * 1.5
            prims.append(Sph(L.w(-0.4, 0, u), 5.1 + k * 0.1, mat, "hair"))
        return prims
    out["high_top"] = high_top

    def ridge(width_r, height, n, spiky=False, start=70):
        prims = [cap(0.15, 0.55, 0.25, -0.5, lambda h, *a: "hairF")]   # shaved sides
        for k in range(n):
            t = k / (n - 1)
            a = math.radians(start + t * (215 - start))       # from the forehead, over the crown, down the back
            base = (math.cos(a) * 4.6, 0, math.sin(a) * 4.6 + 0.8)
            if spiky:
                tip = (base[0] * 1.25 - 0.8, 0, base[2] + height)
                prims.append(strand(base, tip, width_r, 0.35))
            else:
                prims.append(blob((base[0] * 0.95, 0, base[2] + 0.8), width_r, tag_fn=curly_tags))
        return prims
    out["mohawk"] = lambda: ridge(1.5, 3.6, 5, spiky=True)
    out["frohawk"] = lambda: ridge(2.4, 0, 6, start=58)          # starts behind the hairline, clear of the face

    def spiky():
        prims = [cap(0.4, 0.5, 0.15, -0.5)]
        # separate, tapering spikes that fan out from the crown, alternating
        # tones so each one reads on its own; gaps between them make the
        # outline jagged from every side
        spikes = [  # (forward, right, base up, lean forward, lean right, length)
            (2.6, 0.0, 3.6, 1.3, 0.0, 4.6), (0.6, 0.0, 4.6, 0.3, 0.0, 5.6), (-1.6, 0.0, 4.4, -0.8, 0.0, 5.2),
            (-3.6, 0.0, 3.2, -1.8, 0.0, 4.2),
            (1.4, 2.8, 3.8, 0.6, 1.8, 4.4), (-1.0, 3.2, 3.6, -0.4, 2.2, 4.4),
            (1.4, -2.8, 3.8, 0.6, -1.8, 4.4), (-1.0, -3.2, 3.6, -0.4, -2.2, 4.4),
            (-3.2, 2.6, 2.4, -1.6, 1.8, 3.6), (-3.2, -2.6, 2.4, -1.6, -1.8, 3.6),
        ]
        for k, (f, r, u, lf, lr, ln) in enumerate(spikes):
            tags = ("hair0", "hair1") if k % 2 == 0 else ("hair1", "hair0")
            prims.append(strand((f, r, u), (f + lf, r + lr, u + ln), 1.15, 0.12, tags, tip="hairL"))
        return prims
    out["spiky"] = spiky

    def man_bun():
        return [cap(0.45, 0.5, 0.15, -0.35,
                    lambda h, nf, nr, nu: "hair1" if abs(nr) < 0.12 and nu > 0.2 else lit_tag(h["n"], light)),
                blob((-4.6, 0, 4.0), 2.6, tag_fn=curly_tags),
                blob((-3.4, 0, 3.0), 1.2, tag_fn=lambda h: "hair1")]   # the hair tie
    out["man_bun"] = man_bun

    out["pompadour"] = lambda: [cap(0.5, 0.5, 0.2, -0.5, lambda h, nf, nr, nu: "hairF" if nu < 0.3 else
                                    lit_tag(h["n"], light)),
                                blob((2.4, 0, 6.2), 3.2, tag_fn=lambda h: "hairL" if L.l(h["n"])[2] > 0.5
                                     and L.l(h["n"])[0] > -0.2 else lit_tag(h["n"], light)),
                                blob((0.4, 0, 5.4), 3.4),
                                blob((-1.8, 0, 4.4), 3.0)]

    def side_part():
        def mat(hit, nf, nr, nu):
            if abs(nr - 0.32) < 0.06 and nf > -0.3 and nu > 0.4:
                return None                                    # the part: a line of bare scalp
            return lit_tag(hit["n"], light)
        return [cap(0.75, 0.48, 0.15, -0.5, mat), blob((1.2, -2.4, 4.2), 2.6)]   # volume on the far side of the part
    out["side_part"] = side_part

    def hanging(n, length, r0, r1, tags=("hair0", "hair1"), tip=None, spread=150, front=True):
        prims = []
        for k in range(n):
            a = math.radians(180 - spread / 2 + k * spread / (n - 1))
            root = (math.cos(a) * 4.3, math.sin(a) * 4.6, 1.4)
            end = (root[0] * 1.15 - 0.6, root[1] * 1.12, 1.4 - length - (k % 3) * 0.7)
            tg = tags if k % 2 == 0 else (tags[1], tags[0])  # neighbouring strands in different tones
            prims.append(strand(root, end, r0, r1, tg, tip if k % 2 == 0 else None))
        if front:                                             # two framing the face, behind the cheeks
            for s in (1, -1):
                prims.append(strand((0.4, s * 4.9, 1.6), (0.2, s * 5.3, -5.0), r0, r1, tags, tip))
        return prims

    out["locs"] = lambda: [cap(0.6, 0.5, 0.2, -0.4)] + hanging(13, 9.5, 1.05, 0.85)
    out["braids"] = lambda: [cap(0.45, 0.5, 0.15, -0.4, lambda h, nf, nr, nu: "hairF" if
                                 int(math.floor(nr * 7 + 0.5)) % 2 == 0 else lit_tag(h["n"], light))] + \
        hanging(11, 10.5, 0.8, 0.7, tip="gold")
    def twists():
        prims = [cap(0.5, 0.5, 0.15, -0.5)]
        for ring, n, rad, up, ln in ((0, 5, 1.6, 5.0, 3.2), (1, 9, 3.6, 3.8, 3.0), (2, 12, 4.8, 1.8, 2.6)):
            for k in range(n):                                # short twists standing up and out, row by row
                a = math.radians(k * 360 / n + ring * 15)
                base = (math.cos(a) * rad * 0.9 - 0.3, math.sin(a) * rad, up)
                out_ = 0.35 + ring * 0.2
                tip = (base[0] + math.cos(a) * ln * out_, base[1] + math.sin(a) * ln * out_, up + ln * (1 - out_ * 0.5))
                prims.append(strand(base, tip, 0.95, 0.75, ("hair0", "hair1") if k % 2 else ("hair1", "hair0")))
        return prims
    out["twists"] = twists
    def streaks(hit):
        lf, lr, lu = L.l(hit["p_rel"])
        if int(math.floor(lr * 0.9 + 20)) % 3 == 0:
            return "hair1"                                    # strands running down the back
        if sum(a * b for a, b in zip(hit["n"], light)) > 0.35 and int(math.floor(lr * 0.9 + 20)) % 3 == 1:
            return "hairL"
        return lit_tag(hit["n"], light)
    out["flow"] = lambda: [cap(0.7, 0.45, 0.0, -0.5),
                           blob((-2.6, 0, -1.4), 5.2, cut=lambda f, r, u: f > 0.6 or abs(r) > 5.6, tag_fn=streaks),
                           blob((-1.2, 0, 3.6), 4.4, tag_fn=streaks)]
    out["mullet"] = lambda: [cap(0.55, 0.5, 0.25, -0.4),
                             strand((-3.8, 0, 0.5), (-3.4, 0, -8.2), 3.4, 2.6),
                             strand((-3.0, 2.6, 0.0), (-2.6, 2.8, -6.5), 1.6, 1.2),
                             strand((-3.0, -2.6, 0.0), (-2.6, -2.8, -6.5), 1.6, 1.2)]
    return out


# ------------------------------------------------------------------ facial hair
def facial(R3, L, light):
    Cap, Sph = R3.Capsule, R3.Sphere

    def shell(thick, region, tags=("fh0", "fh1")):
        def mat(hit):
            nf, nr, nu = L.l(hit["n"])
            if nf > 0.8 and -0.58 < nu < -0.45 and abs(nr) < 0.2:
                return None                                   # the lips stay clear
            t = region(nf, nr, nu)
            if not t:
                return None
            if t is True:
                if sum(a * b for a, b in zip(hit["n"], light)) > 0.1 and speck(hit["p"], 7):
                    return "fh2"                              # a few lit strands, so a dark beard shows on dark skin
                return lit_tag(hit["n"], light, *tags)
            return t
        return Sph((0, 0, 0), HEAD_R + thick, mat, "facial")

    # along the jaw, rising to sideburns in front of the ears; clear of the cheeks
    jaw = lambda nf, nr, nu: nf > -0.2 and nu < -0.24 - 0.26 * max(0.0, nf) ** 2 - 0.2 * max(0.0, -nf)  # noqa: E731
    stache = lambda nf, nr, nu: nf > 0.66 and abs(nr) < 0.42 and -0.44 < nu < -0.27  # noqa: E731
    chin = lambda nf, nr, nu: nf > 0.45 and nr * nr / 0.09 + (nu + 0.78) ** 2 / 0.1 < 1   # noqa: E731  a round patch
    strap = lambda nf, nr, nu: nf > -0.25 and -0.82 < nu < -0.56 and nf < 0.92     # noqa: E731
    out = {
        "stubble": lambda: [shell(0.1, lambda *a: "stub" if jaw(*a) else None)],
        "mustache": lambda: [shell(0.6, stache)],
        "goatee": lambda: [shell(0.4, lambda *a: stache(*a) or chin(*a))],
        "chinstrap": lambda: [shell(0.4, lambda *a: strap(*a) or chin(*a))],
        "beard": lambda: [shell(0.7, lambda *a: jaw(*a) or stache(*a))],
        "long_beard": lambda: [shell(0.75, lambda *a: jaw(*a) or stache(*a)),
                               Cap(L.w(3.4, 0, -5.0), L.w(4.0, 0, -9.6), 2.8, 1.6,
                                   lambda h: "fh2" if sum(a * b for a, b in zip(h["n"], light)) > 0.1
                                   and speck(h["p"], 6) else lit_tag(h["n"], light, "fh0", "fh1"),
                                   "facial")],
    }
    return out


# ------------------------------------------------------------------ headwear (park-mode hats)
def headwear(R3, L, light):
    """name -> primitives, like styles(). Hats use the headwear tags (hw0..hw3,
    tinted with the hat color) plus a few fixed colors (gold, glass)."""
    Cap, Sph = R3.Capsule, R3.Sphere

    def lt(n, a="hw0", b="hw1"):
        return lit_tag(n, light, a, b)

    def band(lo, hi, thick=0.55, tag_fn=None):
        def mat(hit):
            nf, nr, nu = L.l(hit["n"])
            if not lo <= nu <= hi:
                return None
            return tag_fn(hit) if tag_fn else lt(hit["n"])
        return Sph((0, 0, 0.1), HEAD_R + thick, mat, "headwear")

    def crown(lo=0.22, thick=0.75, tag_fn=None):
        def mat(hit):
            nf, nr, nu = L.l(hit["n"])
            if nu < lo:
                return None
            return tag_fn(hit) if tag_fn else lt(hit["n"])
        return Sph((0, 0, 0.2), HEAD_R + thick, mat, "headwear")

    def ring(u, rad, r, tag_fn, n=16, centre=(0, 0)):
        prims = []
        pts = [(centre[0] + math.cos(2 * math.pi * k / n) * rad, centre[1] + math.sin(2 * math.pi * k / n) * rad)
               for k in range(n + 1)]
        for (f0, r0), (f1, r1) in zip(pts, pts[1:]):
            prims.append(Cap(L.w(f0, r0, u), L.w(f1, r1, u), r, r, tag_fn, "headwear"))
        return prims

    def column(u0, u1, rad, tag_fn, n=5):
        return [Sph(L.w(0, 0, u0 + (u1 - u0) * k / (n - 1)), rad, tag_fn, "headwear") for k in range(n)]

    def brim(front, length, u, r=0.75):
        # the bill of a cap: a flat fan of short capsules
        prims = []
        for k in range(-3, 4):
            a = math.radians(k * 13)
            base = (front * 4.6 * math.cos(a), 4.6 * math.sin(a) * 0.95, u)
            tip = (front * (4.6 + length) * math.cos(a), (4.6 + length) * math.sin(a) * 0.8, u - 0.4)
            prims.append(Cap(L.w(*base), L.w(*tip), r, r * 0.8, lambda h: lt(h["n"], "hw0", "hw1"), "headwear"))
        return prims

    gold = lambda h: "gold_hi" if sum(a * b for a, b in zip(h["n"], light)) > 0.4 else "gold"   # noqa: E731
    out = {
        "headband": lambda: [band(0.18, 0.4, 0.95)],
        "wide_headband": lambda: [band(0.12, 0.5, 0.95)],
        "tied_headband": lambda: [band(0.2, 0.42, 0.95)] + [
            Cap(L.w(-5.4, s * 0.6, 1.6), L.w(-7.6, s * 1.6, -1.2), 0.7, 0.45, lambda h: lt(h["n"]), "headwear")
            for s in (1, -1)],
        "cap_forward": lambda: [crown(0.18, tag_fn=lambda h: "hw2" if L.l(h["n"])[2] > 0.92 else lt(h["n"]))]
        + brim(1, 3.6, 1.4),
        "cap_backward": lambda: [crown(0.18, tag_fn=lambda h: "hw2" if L.l(h["n"])[2] > 0.92 else lt(h["n"]))]
        + brim(-1, 3.0, 1.2),
        "top_hat": lambda: column(3.2, 12.2, 4.3, lambda h: lt(h["n"]), n=7)
        + [Sph(L.w(0, 0, 4.4), 4.5, lambda h: "hw3" if L.l(h["n"])[2] < 0.35 else lt(h["n"]), "headwear")]
        + ring(3.0, 5.6, 1.1, lambda h: lt(h["n"]), n=20),
        "fedora": lambda: column(3.0, 6.8, 4.6, lambda h: lt(h["n"]), n=4)
        + [band(0.36, 0.56, 0.9, lambda h: "fed_band")] + ring(2.6, 6.0, 0.9, lambda h: lt(h["n"]), n=20),
        "halo": lambda: ring(9.0, 4.0, 0.75, gold, n=18),
        "cat_ears": lambda: [band(0.3, 0.5)] + [
            Cap(L.w(0.4, s * 3.0, 4.4), L.w(0.2, s * 4.2, 8.4), 1.7, 0.3,
                lambda h: "pink_in" if L.l(h["n"])[0] > 0.6 else lt(h["n"]), "headwear") for s in (1, -1)],
        "fishbowl": lambda: [Sph((0, 0, 1.0), 8.6, lambda h: "glass_hi" if sum(a * b for a, b in zip(h["n"], light))
                                 > 0.75 else ("glass_rim" if abs(L.l(h["n"])[0]) < 0.25 else "glass"), "headwear")],
    }

    def propeller(frame):
        cols = ("prop_r", "prop_y", "prop_b", "prop_g")
        prims = [crown(0.2, tag_fn=lambda h: cols[int((math.atan2(L.l(h["n"])[1], L.l(h["n"])[0]) + math.pi)
                                                       / (math.pi / 2)) % 4]),
                 Cap(L.w(0, 0, 6.0), L.w(0, 0, 8.0), 0.45, 0.45, lambda h: "prop_stem", "headwear")]
        for k in range(2):                                    # two blades, turning a quarter per frame
            a = math.radians(frame * 45 + k * 180)
            prims.append(Cap(L.w(0, 0, 8.2), L.w(math.cos(a) * 5.0, math.sin(a) * 5.0, 8.2), 0.55, 0.9,
                             lambda h, c=cols[(frame + k * 2) % 4]: c, "headwear"))
        prims.append(Sph(L.w(0, 0, 8.3), 0.8, lambda h: "prop_hub", "headwear"))
        return prims
    for f in range(4):
        out["propeller_hat_%d" % f] = (lambda f=f: propeller(f))
    return out
