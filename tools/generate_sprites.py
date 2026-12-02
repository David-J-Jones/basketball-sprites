#!/usr/bin/env python3
"""
Procedural pixel-art generator for the basketball player sprites.

The player is drawn at 1x with hard pixels and a dark outline, then split
into layers that the game colors at runtime with React Native's
<Image tintColor> (which paints every visible pixel one flat color):

    skin    white mask   -> tinted with the player's skin tone
    jersey  white mask   -> tinted with the team's jersey color
    trim    white mask   -> tinted with the team's trim color
    detail  full color   -> outlines, black shorts, grey shoes, socks, eyes,
                            plus see-through shading over the tinted parts
    facial  per facial-hair type: white mask (tinted hair color) + detail
    hair    per hair style: white mask (tinted hair color) + detail

Draw order: skin, jersey, trim, detail, facial mask, facial detail,
hair mask, hair detail.

There are 15 bodies: 5 height classes x 3 weight classes. Every piece is
trimmed, de-duplicated, scaled up SCALE times (nearest neighbour, so it
stays crisp) and packed into atlas pages. Each body gets its own pages, so
the app only decodes the bodies that are on court; hair and facial hair
share a common set of pages.

Run:  python3 tools/generate_sprites.py
"""
import hashlib
import re
import collections
import json
import pickle
import multiprocessing
import zlib
import math
import os
import random
import shutil

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITE_DIR = os.path.join(ROOT, "sprites")
RN_DIR = os.path.join(ROOT, "integration", "react-native", "playerSprites")
PREVIEW_DIR = os.path.join(ROOT, "previews")

# virtual frame (the same canvas for every frame, build and layer), at 1x
FRAME_W, FRAME_H = 64, 80
ANCHOR_X, ANCHOR_Y = FRAME_W // 2, FRAME_H   # bottom centre, at the feet
GROUND = FRAME_H - 2      # last row of sole pixels; the outline sits on the bottom row
HIP_X = ANCHOR_X
SCALE = 3                 # detail layers: atlas pixels per art pixel (crisp outlines)
MASK_RES = 2              # tint masks: texels per art pixel (edges hide under outlines)
PAGE_PX = 2040            # max atlas page width/height in pixels
PAD = 1                   # gap between atlas pieces, in stored units

LIGHT = (-0.6, -0.8)      # light from the upper-left
BALL_R = 4.8
BALL_SPIN_FRAMES = 16     # one full turn of backspin
BALL_CELL = 11

# ---------------------------------------------------------------- colors
# Pixels are drawn as tags. Fixed tags always have the same color; tinted
# tags become a white mask pixel plus (optionally) a shading overlay.
FIXED = {
    "outline": (28, 22, 32, 255),
    "eye": (22, 16, 24, 255),
    "eye_white": (236, 232, 226, 255),
    "smear": (255, 255, 255, 150),
    # hats (park mode)
    "hat_band": (176, 30, 44, 255), "fed_band": (40, 34, 30, 255),
    "gold": (255, 206, 64, 255), "gold_hi": (255, 244, 170, 255), "gold_dk": (204, 146, 30, 255), "gold_deep": (150, 104, 22, 255),
    "pink_in": (245, 140, 170, 255),
    "goat_w": (238, 234, 222, 255), "goat_s": (196, 190, 176, 255), "goat_horn": (156, 134, 104, 255),
    "goat_horn_d": (110, 92, 70, 255), "goat_iris": (240, 196, 70, 255), "goat_eye": (24, 20, 18, 255),
    "goat_nose": (150, 104, 98, 255),
    "glass": (200, 236, 255, 80), "glass_hi": (255, 255, 255, 210), "glass_rim": (176, 222, 250, 235),
    "water": (84, 166, 240, 150), "fish": (255, 140, 30, 255), "fish_d": (218, 86, 20, 255),
    "fish_eye": (20, 20, 30, 255), "gravel": (232, 204, 128, 255), "gravel_d": (184, 146, 92, 255),
    "prop_r": (232, 52, 52, 255), "prop_y": (255, 212, 60, 255), "prop_b": (52, 112, 232, 255),
    "prop_g": (52, 190, 92, 255), "prop_stem": (92, 92, 104, 255),
    "prop_r_d": (170, 30, 36, 255), "prop_y_d": (206, 160, 30, 255), "prop_b_d": (32, 74, 170, 255),
    "prop_g_d": (30, 136, 62, 255), "prop_hub": (255, 236, 120, 255), "shine": (255, 255, 255, 120),
    "halo_glow": (255, 240, 150, 90), "hat_white": (246, 246, 246, 255),
    # rocket car
    "car_paint": (30, 100, 230, 255), "car_paint_hi": (110, 170, 255, 255), "car_paint_d": (18, 60, 150, 255),
    "car_grille": (34, 36, 44, 255), "car_grille_hi": (80, 84, 96, 255), "car_light": (255, 246, 190, 255),
    "car_light_glow": (255, 230, 120, 255), "car_bumper": (24, 24, 30, 255), "car_antenna": (150, 150, 160, 255),
    "car_topper": (255, 140, 30, 255),
    # hot dog
    "dog": (200, 72, 48, 255), "dog_hi": (236, 118, 84, 255), "dog_sh": (150, 46, 32, 255),
    "mustard": (255, 210, 40, 255), "mustard_d": (214, 158, 18, 255),
    "bun": (212, 146, 66, 255), "bun_hi": (238, 186, 104, 255), "bun_dk": (170, 104, 42, 255),
    "bun_in": (248, 226, 176, 255),
}
HOT_DOG = {"dog": (200, 72, 48), "dog_hi": (236, 118, 84), "dog_sh": (150, 46, 32), "mustard": (255, 210, 40),
           "crust": (212, 146, 66), "crust_hi": (238, 186, 104), "crust_dk": (170, 104, 42),
           "crumb": (248, 226, 176), "edge": (84, 40, 22)}
TINTED = {  # tag -> (slot, shading overlay drawn over the flat tint, mask alpha)
    "skin0": ("skin", None, 255),
    "skin1": ("skin", (72, 26, 12, 70), 255),
    "skin2": ("skin", (72, 26, 12, 118), 255),
    "skin3": ("skin", (48, 14, 8, 150), 255),
    "brow": ("skin", (20, 10, 8, 190), 255),          # dark enough to read on every skin tone
    "lip": ("skin", (110, 26, 30, 120), 255),
    "jersey0": ("jersey", None, 255),
    "jersey1": ("jersey", (16, 18, 44, 58), 255),
    "trim0": ("trim", None, 255),
    "trim1": ("trim", (16, 18, 44, 70), 255),
    "hair0": ("hair", None, 255),
    "hair1": ("hair", (0, 0, 0, 95), 255),
    "hairF": ("hair", None, 140),        # faded sides: see-through hair
    "hairL": ("hair", (255, 255, 255, 56), 255),       # lit strands
    "fh0": ("facial", None, 255),
    "fh1": ("facial", (0, 0, 0, 95), 255),
    "fh2": ("facial", (255, 255, 255, 64), 255),        # strand highlight, so dark beards show on dark skin
    "stub": ("facial", None, 105),       # stubble: see-through hair color
    "hairF1": ("hair", (0, 0, 0, 95), 140),           # faded and in shade (360 hair, see render3d.HAIR_CAL)
    # outfit: always tinted, so park-mode cosmetics can recolor them. The
    # league defaults (DEFAULT_OUTFIT) reproduce black shorts, white socks
    # and grey shoes.
    "shorts0": ("shorts", None, 255),
    "shorts1": ("shorts", (0, 0, 0, 74), 255),
    "shorts2": ("shorts", (0, 0, 0, 107), 255),
    "sock0": ("sock", None, 255),
    "sock1": ("sock", (16, 18, 44, 58), 255),
    "shoe0": ("shoe", None, 255),
    "shoe1": ("shoe", (0, 0, 0, 64), 255),
    "sole": ("sole", None, 255),
    # 360 hair outlines: hair darkened by a per-style alpha, tinted so they
    # add no light (render3d.HAIR_CAL); "hairO230" and so on
    **{"%sO%d" % (t, a_): (slot_, (0, 0, 0, a_), 255) for t, slot_ in (("hair", "hair"), ("fh", "facial"))
       for a_ in range(0, 256, 5)},
    "hw0": ("headwear", None, 255),
    "hw1": ("headwear", (0, 0, 0, 80), 255),
    "hw2": ("headwear", (255, 255, 255, 80), 255),     # hat highlight
    "hw3": ("headwear", (0, 0, 0, 150), 255),          # hat band / deep shade
    # cowboy boots (a separate overlay, see boot_layers): foot, shaft and heel
    # are tinted separately so the boots can be two-tone
    "bv0": ("bootVamp", None, 255),
    "bv1": ("bootVamp", (0, 0, 0, 80), 255),
    "bvh": ("bootVamp", (255, 255, 255, 90), 255),     # shine on the toe
    "bs0": ("bootShaft", None, 255),
    "bs1": ("bootShaft", (0, 0, 0, 80), 255),
    "bsh": ("bootShaft", (255, 255, 255, 70), 255),
    "bsb": ("bootShaft", (0, 0, 0, 130), 255),         # collar at the top
    "bst": ("bootShaft", (255, 240, 210, 110), 255),   # stitched seam
    "bh0": ("bootSole", None, 255),
    "bh1": ("bootSole", (0, 0, 0, 90), 255),           # heel stack lines
    "bh2": ("bootSole", (255, 255, 255, 60), 255),
}
BOOT_SLOTS = ["bootVamp", "bootShaft", "bootSole"]
BODY_SLOTS = ["skin", "jersey", "trim", "shorts", "sock", "shoe", "sole"]
DEFAULT_OUTFIT = {"shorts": "#3E3E46", "sock": "#F2F2F6", "shoe": "#AAACB4", "sole": "#484852"}

# Wear regions: skin areas an outfit can cover. A skin tag carries them as a
# suffix ("skin0@sa.sb"); each region becomes an extra mask the app draws
# over the skin, tinted with the item's color, only when it's worn.
WEAR_REGIONS = ["sa", "sb", "sn", "sf", "wr", "tl", "sh", "pl"]
WEAR_NAMES = {"sa": "sleeveShort", "sb": "sleeveLong", "sn": "armSleeveNear", "sf": "armSleeveFar",
              "wr": "wristband", "tl": "shortsLong", "sh": "sockTall", "pl": "pantsLong"}
# the game's wear slots end with two legacy cowboy-boot regions nothing draws
# any more (the boots are their own layer): exported as empty slots
WEAR_LEGACY = ["bootShaft", "bootTop"]
_SPLIT = {}


def split_tag(tag):
    """'skin0@sa.sb' -> ('skin0', ('sa', 'sb'))."""
    r = _SPLIT.get(tag)
    if r is None:
        base, _, regs = tag.partition("@")
        r = _SPLIT[tag] = (base, tuple(regs.split(".")) if regs else ())
    return r


def wear(tag, *regions):
    return tag + "@" + ".".join(regions) if regions else tag
WHITE = (255, 255, 255, 255)

# ---------------------------------------------------------------- builds
# 5 height classes scale the bone lengths, 3 weight classes scale the
# thickness. The head is the same size on every body, so taller players
# look lankier, not just bigger.
BASE_BODY = dict(thigh=8.0, shin=8.0, upper=6.0, fore=6.0, shoulder=10.0, neck=12.0,
                 torso_r=4.7, hip_r=4.5, thigh_r=2.1, shin_r=1.6, arm_r=1.5, neck_r=1.6)
HEIGHT_CLASSES = {1: 0.84, 2: 0.89, 3: 0.945, 4: 1.0, 5: 1.055, 6: 1.11, 7: 1.17}
WEIGHT_CLASSES = {"slim": 0.8, "lean": 0.9, "average": 1.0, "solid": 1.15, "heavy": 1.3}
LENGTHS = ("thigh", "shin", "upper", "fore", "shoulder", "neck")


def _make_body(h, w):
    b = {}
    for k, v in BASE_BODY.items():
        b[k] = v * (HEIGHT_CLASSES[h] if k in LENGTHS else WEIGHT_CLASSES[w])
    b["belly"] = w == "heavy"
    return b


BODIES = {"h%d-%s" % (h, w): _make_body(h, w) for h in HEIGHT_CLASSES for w in WEIGHT_CLASSES}
MID_BODY = "h4-average"
B = BODIES[MID_BODY]
BODY_NAME = MID_BODY


def use_body(name):
    global B, BODY_NAME
    B = BODIES[name]
    BODY_NAME = name


def vec(deg, length=1.0):
    """Limb direction. 0 = straight down, 90 = forward (right), 180 = up."""
    r = math.radians(deg)
    return (math.sin(r) * length, math.cos(r) * length)


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def lit(ox, oy):
    return ox * LIGHT[0] + oy * LIGHT[1]


# ---------------------------------------------------------------- layers
class Layer:
    """A sparse set of pixels that gets outlined as one shape."""

    def __init__(self):
        self.px = {}
        self.uv = {}      # shirt-print coordinates for cloth pixels (see PRINTS)

    def mark_uv(self, u, v, store=None):
        """Record print coordinates for the pixel a color function is filling."""
        px, py = self.pos
        (self.uv if store is None else store)[(int(math.floor(px)), int(math.floor(py)))] = (u, v)

    def capsule(self, a, b, r, color_fn):
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        for y in range(int(math.floor(min(ay, by) - r)) - 1, int(math.ceil(max(ay, by) + r)) + 2):
            for x in range(int(math.floor(min(ax, bx) - r)) - 1, int(math.ceil(max(ax, bx) + r)) + 2):
                px, py = x + 0.5, y + 0.5
                t = 0.0 if seg2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg2))
                cx, cy = ax + dx * t, ay + dy * t
                ox, oy = px - cx, py - cy
                if math.hypot(ox, oy) <= r:
                    self.pos = (px, py)   # for color functions that need it
                    c = color_fn(t, ox / r, oy / r)
                    if c is not None:
                        self.px[(x, y)] = c

    def cone(self, a, b, ra, rb, color_fn):
        """Like capsule, but the radius goes from ra at a to rb at b."""
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        r = max(ra, rb)
        for y in range(int(math.floor(min(ay, by) - r)) - 1, int(math.ceil(max(ay, by) + r)) + 2):
            for x in range(int(math.floor(min(ax, bx) - r)) - 1, int(math.ceil(max(ax, bx) + r)) + 2):
                px, py = x + 0.5, y + 0.5
                t = 0.0 if seg2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg2))
                rt = ra + (rb - ra) * t
                ox, oy = px - (ax + dx * t), py - (ay + dy * t)
                if math.hypot(ox, oy) <= rt:
                    self.pos = (px, py)
                    c = color_fn(t, ox / rt, oy / rt)
                    if c is not None:
                        self.px[(x, y)] = c

    def limb(self, a, b, rfn, color_fn, cap_a=True, cap_b=True):
        """A limb from a to b whose radius follows rfn(t) (t 0 at a .. 1 at
        b). An end without a cap is cut off square (a shorts hem)."""
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        r = max(rfn(i / 8) for i in range(9))
        for y in range(int(math.floor(min(ay, by) - r)) - 1, int(math.ceil(max(ay, by) + r)) + 2):
            for x in range(int(math.floor(min(ax, bx) - r)) - 1, int(math.ceil(max(ax, bx) + r)) + 2):
                px, py = x + 0.5, y + 0.5
                tr = 0.0 if seg2 == 0 else ((px - ax) * dx + (py - ay) * dy) / seg2
                if (tr < 0 and not cap_a) or (tr > 1 and not cap_b):
                    continue
                t = max(0.0, min(1.0, tr))
                rt = rfn(t)
                ox, oy = px - (ax + dx * t), py - (ay + dy * t)
                if math.hypot(ox, oy) <= rt:
                    self.pos = (px, py)
                    c = color_fn(t, ox / rt, oy / rt)
                    if c is not None:
                        self.px[(x, y)] = c

    def outline(self):
        out = {}
        glow = getattr(self, "no_outline", ())
        for (x, y) in self.px:
            if (x, y) in glow:
                continue                       # glowing pixels (the halo) get no dark outline
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) not in self.px:
                    out[(nx, ny)] = "outline"
        return out


def shaded(base, shade, thr=0.3):
    def fn(t, ox, oy):
        return shade if lit(ox, oy) < -thr else base
    return fn


# ---------------------------------------------------------------- heads & hair
# Head templates sit on a 15 x 19 grid; the bald skull is at offset (2, 4).
HEAD_GRID_W, HEAD_GRID_H = 15, 19
HEAD_ANCHOR = (7, 15)     # grid pixel that sits on the neck point
SKULL_OFF = (2, 4)
# The face reads at any skin tone: a white of the eye behind the pupil, a
# brow, the ear, a nose that sticks out past the profile, and the lips.
SKULL = [
    "...SSSSS....",
    ".SSSSSSSSs..",
    "SSSSSSSSSSs.",
    "SSSSSSSSSSS.",
    "sSSSSSSSSSS.",
    "sSSSSSbbbS..",
    "ssSaaSSWES..",
    "sSsaaSSSSSN.",
    ".sSSSSSSSSn.",
    "..sSSSSSMMS.",
    "..ssSSSSSs..",
    "....sss.....",
]
SKULL_TAGS = {"S": "skin0", "s": "skin1", "E": "eye", "W": "eye_white", "b": "brow", "a": "skin2",
              "N": "skin0", "n": "skin2", "M": "lip"}

# Hair and facial hair are painted over the skull on the head grid.
# Template chars: H hair, h hair shade, f faded (see-through) hair; for
# facial hair B beard, b beard shade, t stubble. '.' lets the skull show.
HAIR_CHARS = {"H": "hair0", "h": "hair1", "f": "hairF", "L": "hairL"}
FACIAL_CHARS = {"B": "fh0", "b": "fh1", "t": "stub"}

CREW_SRC = [
    "...hhhhh...",
    ".hhHHHHHhh.",
    "hhHHHHHHHHh",
    "hHHHHHHHHHH",
    "hhHHHH....h",
    "hhhH.......",
    "hh.........",
    "hh.........",
    ".h.........",
]
BUZZ_SRC = [
    "...hhhhh...",
    ".hhhHHhhh..",
    "hhHHHHHHh..",
    "hhhhhhhh...",
    "hhh........",
    "hh.........",
    "h..........",
]
FADE_SRC = [
    "..hHHHHHh..",
    ".hHHHHHHHh.",
    "hhHHHHHHHHh",
    "fhHHHHHHHHH",
    "ffhHHH....h",
    "fff........",
    "ff.........",
    "f..........",
]
CORNROWS_SRC = [
    "...hhhhh...",
    ".hHhHhHhh..",
    "hhHhHhHhHh.",
    "hHhHhHhHhHh",
    "hhHhHh....h",
    "hhhH.......",
    "hh.........",
    "hh.........",
    ".h.........",
]


def _from_src(src, chars=HAIR_CHARS, extra=()):
    m = {}
    for r, row in enumerate(src):
        for c, ch in enumerate(row):
            if ch in chars:
                m[(c + SKULL_OFF[0], r + SKULL_OFF[1])] = chars[ch]
    for c, r, tag in extra:           # extra pixels in head-grid coords
        m[(c, r)] = tag
    return m


def _skull_pixels():
    return {(c + SKULL_OFF[0], r + SKULL_OFF[1])
            for r, row in enumerate(SKULL) for c, ch in enumerate(row) if ch != "."}


def _afro():
    m = {}
    cx, cy, rx, ry = 6.3, 7.2, 6.8, 7.0
    for r in range(HEAD_GRID_H):
        for c in range(HEAD_GRID_W):
            dx, dy = (c + 0.5 - cx) / rx, (r + 0.5 - cy) / ry
            if dx * dx + dy * dy > 1:
                continue
            if c >= 7 and r >= 8:        # keep the face clear
                continue
            if r >= 13 and c >= 4:       # and the jaw
                continue
            shade = lit(dx, dy) < -0.3 or (c * 3 + r * 5) % 7 == 0
            m[(c, r)] = "hair1" if shade else "hair0"
    return m


def _locs():
    m = _from_src(CROWN_VOLUME_SRC)
    # rope-like locs hanging down the back to the shoulders
    for r, c0, c1 in [(7, 1, 1), (8, 0, 2), (9, 0, 2), (10, 0, 3), (11, 0, 3), (12, 0, 4),
                      (13, 1, 4), (14, 1, 5), (15, 1, 5), (16, 2, 5), (17, 2, 5), (18, 3, 4)]:
        for c in range(c0, c1 + 1):
            twist = (r + c) % 3 == 0
            m[(c, r)] = "hair1" if (c % 2 == 1 or twist or c == c1) else "hair0"
    return m


CROWN_VOLUME_SRC = [
    "..hHHHHHh..",
    ".hHHhHHhHh.",
    "hHhHHhHHhHh",
    "hHHhHHhHHHH",
    "hhHHhH....h",
    "hhhH.......",
    "hh.........",
    "hh.........",
    ".h.........",
]

MOHAWK_SRC = [
    "...HHHHH...",
    ".ffHHHHHhf.",
    "fff......f.",
    "ff.........",
    "f..........",
]
FLOW_SRC = [
    "...hhhhh...",
    ".hhHHHHHhh.",
    "hHHHhHHHHHh",
    "hHHHHHHHHHH",
    "hhHHHHH...h",
    "hhHH.......",
    "hhh........",
    "hhh........",
    ".hh........",
]


def _mohawk():
    m = _from_src(MOHAWK_SRC)
    for r, c0, c1 in [(1, 6, 9), (2, 5, 10), (3, 4, 11)]:          # the fin above the skull
        for c in range(c0, c1 + 1):
            m[(c, r)] = "hair1" if (c + r) % 3 == 0 else "hair0"
    return m


def _high_top():
    m = _from_src(CREW_SRC)
    for r in range(0, 4):                                        # tall flat box on top
        for c in range(4, 12):
            m[(c, r)] = "hair1" if c in (4, 11) or r == 0 else ("hair0" if (c + r) % 4 else "hair1")
    return m


def _twists():
    m = _from_src(CREW_SRC)
    for c in range(4, 12):                                       # short twists poke up
        if c % 2 == 0:
            m[(c, 3)] = "hair1"
    for (c, r), tag in list(m.items()):
        if tag == "hair0" and c % 2 == 1:
            m[(c, r)] = "hair1"
    return m


def _curly():
    m = {}
    cx, cy, rx, ry = 7.0, 6.6, 5.6, 4.4
    for r in range(HEAD_GRID_H):
        for c in range(HEAD_GRID_W):
            dx, dy = (c + 0.5 - cx) / rx, (r + 0.5 - cy) / ry
            if dx * dx + dy * dy > 1 or (c >= 8 and r >= 8):
                continue
            m[(c, r)] = "hair1" if lit(dx, dy) < -0.25 or (c * 5 + r * 3) % 4 == 0 else "hair0"
    for (c, r), tag in _from_src(CREW_SRC).items():             # keep the back and sideburns
        m.setdefault((c, r), tag)
    return m


def _flow():
    m = _from_src(FLOW_SRC)
    for r, c0, c1 in [(8, 1, 2), (9, 1, 2), (10, 1, 3), (11, 1, 3), (12, 2, 4), (13, 2, 4), (14, 3, 4)]:
        for c in range(c0, c1 + 1):
            m[(c, r)] = "hair1" if c == c1 or r >= 13 else "hair0"
    return m


WAVES_SRC = [
    "...hHhHh...",
    ".hHhHhHhh..",
    "hHhHhHhHh..",
    "hhHhHhHh...",
    "hhh........",
    "hh.........",
    "h..........",
]
MULLET_SRC = [
    "...hhhhh...",
    ".hhHHHHHhh.",
    "hhHHHHHHHHh",
    "hHHHHHHHHHH",
    "hHHHHH....h",
    "hHHH.......",
    "hHH........",
    "hHH........",
    "hHh........",
]
SIDE_PART_SRC = [
    "..hHH.HHHh.",
    ".hHHH.HHHHh",
    "hhHHHHHHHHH",
    "hHHHHHHHHHH",
    "hhHHHH....H",
    "hhhH.......",
    "hh.........",
    "hh.........",
    ".h.........",
]


def _grid(rows, r0=0, base=None):
    """Hair template in head-grid coordinates over an optional base style;
    '.' keeps the base, '_' clears a pixel (the scalp shows)."""
    m = dict(base or {})
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "_":
                m.pop((c, r0 + r), None)
            elif ch != ".":
                m[(c, r0 + r)] = HAIR_CHARS[ch]
    return m


def _crew_open_top():
    """Crew without its dark top edge, so volume added above it joins on."""
    m = _from_src(CREW_SRC)
    for (c, r), t in list(m.items()):
        if r <= 5 and t == "hair1" and 4 <= c <= 11:
            m[(c, r)] = "hair0"
    return m


def _spiky():
    # a few chunky gelled spikes raked back, lit on the leading edge
    return _grid([
        ".....H...H.....",
        "....HL..HL..H..",
        "...HLH.HLH.HL..",
        "..HHLHHHLHHLHH.",
        "..hHHHHHHHHHHh.",
    ], 0, _crew_open_top())


def _man_bun():
    m = _from_src(BUZZ_SRC)
    for (c, r), tag in list(m.items()):                          # pulled back tight: sleek, with a shine line
        if tag == "hair0" and r == 6:
            m[(c, r)] = "hair1"
    for r in range(0, 5):                                        # the bun on top at the back
        for c in range(1, 6):
            if (c + 0.5 - 3.4) ** 2 / 4.4 + (r + 0.5 - 2.4) ** 2 / 4.2 <= 1:
                m[(c, r)] = "hair1" if c <= 2 or r >= 4 or (c + r) % 3 == 0 else "hair0"
    return m


def _braids():
    m = _from_src(CORNROWS_SRC)
    for c0 in (1, 3):                                            # box braids down the back, banded
        for r in range(9, 19):
            c = c0 - (1 if r > 15 and c0 == 1 else 0)
            m[(c, r)] = "hair1" if r % 3 == 0 else "hair0"
            m[(c + 1, r)] = "hair1"
    m[(1, 18)] = "gold"                                          # a bead at the tip
    m[(3, 18)] = "gold"
    return m


def _mullet():
    m = _from_src(MULLET_SRC)
    for r, c0, c1 in [(13, 1, 3), (14, 1, 4), (15, 2, 4), (16, 2, 4), (17, 3, 4)]:   # business at the back
        for c in range(c0, c1 + 1):
            m[(c, r)] = "hair1" if c == c1 or r >= 16 or c % 2 == 0 else "hair0"
    return m


def _pompadour():
    # combed up off the forehead into a rounded quiff, swept back over the crown
    return _grid([
        "........HHH....",
        "......HHLLHH...",
        "....hHHLLHHHH..",
        "..hHHHLHHHHHHH.",
    ], 1, _crew_open_top())


def _frohawk():
    # a ridge of curls along the top, short faded sides and back
    base = _from_src(BUZZ_SRC)
    for (c, r), t in list(base.items()):
        if r >= 5:
            base[(c, r)] = "hairF"                   # the sides are faded down to the skin
    return _grid([
        "......HhH......",
        ".....HLHHHH....",
        "....HHLHhHLH...",
        "...hHHHHHLHHh..",
        "...hHhHHHHhHH..",
    ], 0, base)


def _side_part():
    # a little height combed over on top, and the side combed down and back
    # (no part line on the sprite: at this size it read as a stripe)
    m = _grid([
        "......HHHH.....",
        "....HHLLLLHH...",
        "...HLLHHHHHHH..",
    ], 2, _crew_open_top())
    for c, r in ((4, 6), (6, 7), (8, 7), (5, 8)):   # strands angled down the side
        m[(c, r)] = "hairL"
    return m


def _waves():
    m = _from_src(WAVES_SRC)
    m[(2, 9)] = "hair1"
    return m


HAIR_STYLES = {
    "buzz": _from_src(BUZZ_SRC),
    "fade": _from_src(FADE_SRC, extra=[(c, 3, "hair1") for c in range(5, 10)]),
    "crew": _from_src(CREW_SRC),
    "cornrows": _from_src(CORNROWS_SRC, extra=[(1, 12, "hair1"), (1, 13, "hair0"), (2, 14, "hair1")]),
    "afro": _afro(),
    "locs": _locs(),
    "mohawk": _mohawk(),
    "high_top": _high_top(),
    "twists": _twists(),
    "curly": _curly(),
    "flow": _flow(),
    "waves": _waves(),
    "spiky": _spiky(),
    "man_bun": _man_bun(),
    "braids": _braids(),
    "mullet": _mullet(),
    "pompadour": _pompadour(),
    "frohawk": _frohawk(),
    "side_part": _side_part(),
}

# facial hair, in skull coordinates (face on the right, mouth at row 9 col 8)
STUBBLE_SRC = [
    "", "", "", "", "", "",
    "....t......",
    "....t......",
    "....tttttt.",
    "...ttttt.t.",
    "...tttttt..",
    "....ttt....",
]
MUSTACHE_SRC = [
    "", "", "", "", "", "", "", "",
    ".......BBB.",
    ".........b.",
]
GOATEE_SRC = [
    "", "", "", "", "", "", "", "",
    ".......BBB.",
    ".........b.",
    "......BBB..",
    "....BBb....",
    ".....bb....",
]
BEARD_SRC = [
    "", "", "", "", "",
    "....b......",
    "....B......",
    "...bB......",
    "...BBBBBBB.",
    "..bBBBBB.b.",
    "..bBBBBBB..",
    "..bBBBBbb..",
    "...bbbb....",
    "....bb.....",
]
CHINSTRAP_SRC = [
    "", "", "", "", "", "",
    "....b......",
    "...bb......",
    "..bb.......",
    "..b........",
    "..bb....b..",
    "...bbbbb...",
]
LONG_BEARD_SRC = [
    "", "", "", "", "",
    "....b......",
    "....B......",
    "...bB......",
    "...BBBBBBB.",
    "..bBBBBB.b.",
    "..bBBBBBB..",
    "..bBBBBBb..",
    "...BBBBB...",
    "...bBBBb...",
    "....bBb....",
    ".....b.....",
]
def _strands(m):
    """Light strands through full facial hair (every third lit pixel)."""
    return {p: ("fh2" if t == "fh0" and (p[0] * 2 + p[1]) % 3 == 0 else t) for p, t in m.items()}


FACIAL_HAIR = {
    "stubble": _from_src(STUBBLE_SRC, FACIAL_CHARS),
    "mustache": _from_src(MUSTACHE_SRC, FACIAL_CHARS),
    "goatee": _strands(_from_src(GOATEE_SRC, FACIAL_CHARS)),
    "beard": _strands(_from_src(BEARD_SRC, FACIAL_CHARS)),
    "chinstrap": _strands(_from_src(CHINSTRAP_SRC, FACIAL_CHARS)),
    "long_beard": _strands(_from_src(LONG_BEARD_SRC, FACIAL_CHARS)),
}


def _headwear(rows, tails=()):
    """Headbands sit across the forehead just above the eyes, from one pixel
    behind the skull (so they wrap over hair) to the brow."""
    skull = _skull_pixels()
    m = {}
    for r in rows:
        for c in range(1, HEAD_GRID_W):
            if (c, r) in skull or c == 1:
                m[(c, r)] = "hw1" if c <= 4 else "hw0"
    for c, r in tails:
        m[(c, r)] = "hw1" if (c + r) % 2 else "hw0"
    return m


def _tpl(rows, chars, r0, c0=0):
    """Pixel template: rows of chars from head-grid row r0, column c0
    ('.' = nothing). chars maps a char to a tag."""
    m = {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != ".":
                m[(c0 + c, r0 + r)] = chars[ch]
    return m


HAT_CHARS = {"H": "hw0", "h": "hw1", "L": "hw2", "d": "hw3", "w": "hat_white", "b": "hat_band",
             "G": "gold", "g": "gold_hi", "D": "gold_dk", "o": "halo_glow", "p": "pink_in",
             "K": "goat_horn", "k": "goat_horn_d", "e": "goat_iris", "x": "goat_eye", "n": "goat_nose"}
GLOW_TAGS = {"gold", "gold_hi", "gold_dk", "halo_glow"}

# Hats are drawn on the head grid (face to the right; the skull covers
# columns 2-12, rows 4-15, eyes on row 9). Tinted parts: H base, h shade,
# L highlight, d deep shade; other letters are fixed colors.
TOP_HAT = _tpl([
    "...hHHHHHHHh...",
    "...hLHHHHHHh...",
    "...hLHHHHHHh...",
    "...hLHHHHHHh...",
    "...hHHHHHHHh...",
    "...hHHHHHHHh...",
    "...hHHHHHHHh...",
    "...LLLLLLLLL...",          # band: a light line over a dark stripe, visible on any hat color
    ".h.ddddddddd.h.",          # (the brim curls up at the ends)
    ".hHHHHHHHHHHHh.",
    "..hhhhhhhhhhh..",
], HAT_CHARS, -4)

CAP_FORWARD = _tpl([
    "......hdh........",
    "....hHLLLHh......",
    "...hHLLHHHHh.....",
    "..hHHLHHHwwHh....",
    "..hHHHHHHwwHHh...",
    "..hhhhhhhhhhhLLLH",
    ".............ddd.",
], HAT_CHARS, 2)

CAP_BACKWARD = _tpl([
    "........hdh......",
    "......hLLLHHh....",
    ".....hLLHHHHHh...",
    "....hHLHHHHHHdh..",        # the strap gap shows above the forehead
    "....hHHHHHHHHdHh.",
    "HLLLhhhhhhhhhhh..",
    ".ddd.............",
], HAT_CHARS, 2, -2)

HALO = _tpl([
    "....ooooooo....",
    "...oGgggggGo...",
    "...oDGGGGGDo...",
    "....ooooooo....",
], HAT_CHARS, -4)

CAT_EARS = _tpl([
    "..h.....H......",
    "..hh...HpH.....",
    "..hhh..HppH....",
    "..hhhh.HpppH...",
    "..hhhh.HHHHHH..",
    "...ddddddddd...",          # thin headband
], HAT_CHARS, -2)

FEDORA = _tpl([
    ".....hLdLh......",
    "....hHLLHHHh....",
    "....hHLHHHHh....",
    "h...dddddddd....",         # band; the back of the brim flips up
    "hHHHHHHHHHHHHHh.",
    ".............HLh",         # the front of the brim snaps down
], HAT_CHARS, 1)


def _goat_head():
    """A whole goat head over the player's: the cranium covers his head, a
    long muzzle sticks out front, an ear out the back, horns curling up and
    back, a yellow eye with a black pupil, and a little beard. Fur is
    tinted (white by default)."""
    m = {}
    skull = _skull_pixels()
    cranium = set(skull) | {(c, r) for c in range(3, 12) for r in range(3, 5)} | \
        {(c, 5) for c in range(2, 13)} | {(13, r) for r in range(7, 13)}
    muzzle = {(c, r) for r in range(9, 14) for c in range(12, 17)
              if not (c == 16 and r in (9, 13)) and not (c >= 15 and r == 13)}
    for c, r in cranium | muzzle:
        if r <= 6 and 5 <= c <= 10:
            m[(c, r)] = "hw2"                                         # light on top of the head
        elif c <= 3 or r >= 13 or (c >= 12 and r == 13):
            m[(c, r)] = "hw1"
        else:
            m[(c, r)] = "hw0"
    for c, r in ((-1, 8), (0, 8), (1, 8), (0, 9), (1, 9), (2, 9)):
        m[(c, r)] = "hw1"                                             # ear sticking out the back
    m[(0, 9)] = "pink_in"
    horn = [(5, 3), (5, 2), (4, 1), (3, 0), (2, 0), (1, 1), (0, 2), (0, 3), (1, 4)]
    for c, r in horn:
        m[(c, r)] = "goat_horn"
    for c, r in ((4, 2), (3, 1), (1, 2), (1, 3)):
        m[(c, r)] = "goat_horn_d"
    m[(9, 8)], m[(10, 8)] = "goat_iris", "goat_eye"                   # eye with a dark pupil
    m[(16, 10)] = "goat_nose"
    for c in (14, 15, 16):
        m[(c, 12)] = "goat_nose"                                      # mouth line
    for c, r in ((11, 14), (12, 14), (11, 15), (12, 15), (11, 16)):
        m[(c, r)] = "hw1"                                             # beard
    return m


def _fishbowl():
    """A round fishbowl worn on top of the head: glass, water, gravel and a goldfish."""
    m = {}
    cx, cy, rad = 7.5, -0.5, 5.6
    for r in range(-7, 6):
        for c in range(1, 15):
            d = math.hypot(c + 0.5 - cx, (r + 0.5 - cy) * 1.05)
            if d > rad:
                continue
            if r <= -5:
                m[(c, r)] = "glass_rim" if r == -5 else "glass"
            elif r >= 4:
                m[(c, r)] = "gravel" if (c + r) % 2 else "gravel_d"
            else:
                m[(c, r)] = "water" if r >= -3 else "glass"
    for c, r in ((4, -3), (3, -2), (3, -1)):
        m[(c, r)] = "glass_hi"
    fish = {(7, 0): "fish_eye", (8, 0): "fish", (9, 0): "fish", (8, 1): "fish_d", (10, -1): "fish_d",
            (10, 0): "fish", (10, 1): "fish_d", (8, -1): "fish"}
    m.update(fish)
    return m


def _propeller(frame):
    """Four-panel beanie with a visor and a propeller on top; four frames of spin."""
    m = {}
    rows = [(3, 4, 10), (4, 3, 11), (5, 2, 12), (6, 2, 12), (7, 2, 12)]
    for r, c0, c1 in rows:
        for c in range(c0, c1 + 1):
            panel = "prop_r" if c <= 4 else "prop_y" if c <= 7 else "prop_b" if c <= 10 else "prop_g"
            m[(c, r)] = panel + "_d" if r == 7 or c == c0 else panel
    m[(5, 4)] = m[(6, 4)] = "shine"
    m[(13, 7)], m[(14, 7)] = "prop_g", "prop_g_d"                     # visor
    m[(7, 1)] = m[(7, 2)] = "prop_stem"
    blades = [
        ([(c, 0) for c in range(2, 7)], [(c, 0) for c in range(8, 13)]),
        ([(c, 0) for c in range(4, 7)], [(c, 0) for c in range(8, 11)]),
        ([(6, 0)], [(8, 0)]),
        ([(c, 0) for c in range(4, 7)], [(c, 0) for c in range(8, 11)]),
    ][frame]
    left, right = ("prop_r", "prop_b") if frame < 3 else ("prop_b", "prop_r")
    for p_ in blades[0]:
        m[p_] = left
    for p_ in blades[1]:
        m[p_] = right
    m[(7, 0)] = "prop_hub"
    return m


def _rocket_car_top():
    """The front of the upright car over the head, the same width as the
    body: front bumper on top, a headlight, the hood with a highlight, the
    windshield on the roof side flowing into the side windows, the underside
    skirt down the front, and a little antenna with a ball topper."""
    m = {}
    for r in range(-1, 16):
        for c in range(0, 15):
            if (r <= 0 and (c <= 1 or c >= 13)) or (r == -1 and (c <= 2 or c >= 12)):
                continue                                              # rounded nose
            if r <= 0:
                tag = "car_bumper"
            elif c >= 13:
                tag = "car_bumper"                                    # underside skirt
            elif r in (2, 3) and 9 <= c <= 11:
                tag = "car_light"
            elif r in (1, 4) and 9 <= c <= 11:
                tag = "car_light_glow"
            elif r >= 8 and c <= 4 - (r - 8) // 3:
                tag = "car_grille_hi" if (r + c) % 4 == 0 else "car_grille"   # windshield glass
            elif c == 0:
                tag = "car_paint_hi"                                  # roof edge
            elif r <= 4 and 2 <= c <= 7:
                tag = "car_paint_hi"
            elif r == 7 and 3 <= c <= 11:
                tag = "car_paint_d"                                   # hood line
            else:
                tag = "car_paint"
            m[(c, r)] = tag
    for r in range(-5, -1):
        m[(4, r)] = "car_antenna"
    for c, r in ((3, -7), (4, -7), (5, -7), (3, -6), (4, -6), (5, -6), (4, -8)):
        m[(c, r)] = "car_topper"
    return m


def _hot_dog_top():
    """A soft bun hood: a short, wide toasted cap over the head with a big
    opening for the face, a mustard zigzag across the crown and a pale cut
    edge round the face. Rounds into the bun on the body (hot_dog pants)."""
    m = {}
    for r in range(0, 17):
        for c in range(-1, 16):
            e = ((c + 0.5 - 6.5) / 8.2) ** 2 + ((r + 0.5 - 8.0) / 8.6) ** 2
            if e > 1 or (r > 12 and c > 3):
                continue                                              # open below the jaw at the front
            f = ((c + 0.5 - 10.6) / 4.9) ** 2 + ((r + 0.5 - 11.2) / 5.6) ** 2
            if f < 1:
                continue                                              # face opening
            if f < 1.35:
                m[(c, r)] = "bun_in"                                  # the soft inside round the face
            elif 0 <= c <= 11 and r == 3 + abs(c % 4 - 2) - (1 if 3 <= c <= 9 else 0):
                m[(c, r)] = "mustard"                                 # zigzag over the crown
            elif e > 0.8 and (c > 6 or r > 9):
                m[(c, r)] = "bun_dk"
            elif c < 6 and r < 7 and e < 0.6:
                m[(c, r)] = "bun_hi"
            else:
                m[(c, r)] = "bun"
    return m

HEADWEAR = {
    "headband": _headwear([8]),
    "wide_headband": _headwear([7, 8]),
    "tied_headband": _headwear([8], tails=[(0, 8), (0, 9), (1, 9), (0, 10), (0, 11), (1, 12)]),
    "top_hat": TOP_HAT,
    "cap_forward": CAP_FORWARD,
    "cap_backward": CAP_BACKWARD,
    "halo": HALO,
    "cat_ears": CAT_EARS,
    "fedora": FEDORA,
    "goat_head": _goat_head(),
    "fishbowl": _fishbowl(),
    "propeller_hat_0": _propeller(0),
    "propeller_hat_1": _propeller(1),
    "propeller_hat_2": _propeller(2),
    "propeller_hat_3": _propeller(3),
    "rocket_car_top": _rocket_car_top(),
    "hot_dog_top": _hot_dog_top(),
}
# what each piece of headwear hides: hats sit where the hair is
HEADWEAR_HIDES = {k: ["hair"] for k in ("top_hat", "cap_forward", "cap_backward", "fedora", "fishbowl",
                                         "propeller_hat_0", "propeller_hat_1", "propeller_hat_2",
                                         "propeller_hat_3")}
HEADWEAR_HIDES["goat_head"] = ["hair", "facial"]
HEADWEAR_HIDES["rocket_car_top"] = ["hair", "facial"]
HEADWEAR_HIDES["hot_dog_top"] = ["hair"]
# drawn the same in every frame (arms pass behind it) to keep its memory tiny
STATIC_HEADWEAR = {"goat_head", "rocket_car_top", "hot_dog_top"}


# ---------------------------------------------------------------- shirt prints
# Full-color prints for park-mode tees, as functions of shirt coordinates:
# u runs up the torso from the hip (about 2..10 art px), v across it
# (about -4..4, + toward the chest). The sleeves continue the same space.
def _h(a, b):
    """Stable hash of an integer cell -> 0..1."""
    n = (a * 374761393 + b * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) / 0xFFFFFFFF


def _hex(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def print_hawaiian(u, v):
    base, petal, eye, leaf = _hex("#1f93c2"), _hex("#f25c8f"), _hex("#ffd84a"), _hex("#2fa35a")
    row = math.floor(u / 4.0)
    cu, cv = row * 4.0 + 2.0, (math.floor((v + row * 2.5) / 5.0) * 5.0 + 2.5) - row * 2.5
    d = math.hypot(u - cu, v - cv)
    if d < 0.8:
        return eye
    if d < 1.9 and (abs(u - cu) < 0.9 or abs(v - cv) < 0.9 or d < 1.4):
        return petal
    lu, lv = u - cu + 1.6, v - cv - 2.0
    if abs(lu + lv * 0.5) < 0.7 and abs(lv) < 1.6:
        return leaf
    return base


def print_tie_dye(u, v):
    bands = ["#ff4d6d", "#ff9f1c", "#ffe14d", "#3bd16f", "#3a9bff", "#a35bff"]
    a = math.atan2(v - 0.5, u - 6.0)
    r = math.hypot(v - 0.5, u - 6.0)
    k = (a / (2 * math.pi) * 2 + r * 0.32) % 1.0
    return _hex(bands[int(k * len(bands)) % len(bands)])


def print_wave(u, v):
    navy, mid, crest, foam = _hex("#18307a"), _hex("#2c62b8"), _hex("#6fb6ee"), _hex("#f4f8ff")
    w = (u - 1.4 * math.sin(v * 1.2 + u * 0.35)) % 4.0
    if w < 0.9:
        return foam if math.sin(v * 1.2 + u * 0.35) > 0.35 else crest
    if w < 1.8:
        return mid
    return navy


def print_us_flag(u, v):
    red, white, blue = _hex("#c8213a"), _hex("#f5f5f5"), _hex("#1f3a8a")
    if u > 6.5 and v > -0.5:
        return white if (math.floor(u) * 2 + math.floor(v)) % 3 == 0 else blue
    return red if math.floor(u) % 2 == 0 else white


def print_camo(u, v):
    cols = [_hex("#5a6b35"), _hex("#34462a"), _hex("#7a5a3a"), _hex("#b5aa78")]
    n = math.sin(u * 0.9 + v * 0.4) + math.sin(v * 1.1 - u * 0.5 + 1.3) + 0.6 * math.sin(u * 1.7 + v * 1.9)
    return cols[0 if n < -0.8 else 1 if n < 0.1 else 2 if n < 0.9 else 3]


def print_flames(u, v):
    black, red, orange, yellow = _hex("#1e1a1f"), _hex("#d8301f"), _hex("#f5841f"), _hex("#ffd23f")
    h = 5.0 + 1.8 * math.sin(v * 1.4) + 1.0 * math.sin(v * 3.1 + 1.0)
    return yellow if u < h - 2.2 else orange if u < h - 1.1 else red if u < h else black


def print_checker(u, v):
    return _hex("#141418") if (math.floor(u / 2) + math.floor(v / 2)) % 2 else _hex("#f2f2f2")


def print_galaxy(u, v):
    if _h(math.floor(u * 1.3), math.floor(v * 1.3)) > 0.9:
        return _hex("#ffffff")
    n = math.sin(u * 0.7 - v * 0.9) + 0.5 * math.sin(v * 1.7 + 1.0)
    return _hex("#b04cc4") if n > 0.9 else _hex("#4b3fb8") if n > 0.1 else _hex("#261547")


def print_plaid(u, v):
    fu, fv = math.floor(u) % 4, math.floor(v) % 4
    if fu == 0 and fv == 0:
        return _hex("#2a0a0e")
    if fu == 0 or fv == 0:
        return _hex("#5e1116")
    if fu == 2 or fv == 2:
        return _hex("#d2544c")
    return _hex("#b0242a")


def print_retro_stripes(u, v):
    band = math.floor(u)
    return {5: _hex("#7a3f1d"), 6: _hex("#e8731f"), 7: _hex("#f4b631")}.get(band, _hex("#f1e2c0"))


def print_polka_dots(u, v):
    row = math.floor(u / 3)
    cu, cv = row * 3 + 1.5, math.floor((v + row * 1.5) / 3) * 3 + 1.5 - row * 1.5
    return _hex("#ffffff") if math.hypot(u - cu, v - cv) < 0.9 else _hex("#d8283a")


def print_lightning(u, v):
    zig = 1.8 * (1 - abs(((u * 0.55) % 2.0) - 1.0) * 2)      # zigzag bolt up the chest
    d = abs(v - 0.5 - zig)
    return _hex("#fff4a8") if d < 0.6 else _hex("#ffc61a") if d < 1.5 else _hex("#18181d")


def print_suit_brown(u, v):
    """Brown suit jacket: white shirt front and white tie at the chest, dark
    lapel, white pocket square. The front of the chest is v > ~2.5."""
    brown, lapel, shirt, tie, tie_edge, square = (_hex("#7a4a26"), _hex("#4e2c14"), _hex("#d8c6a2"),
                                                   _hex("#ffffff"), _hex("#b9b4ac"), _hex("#ffffff"))
    if u > 3.6 and v > 3.2:
        return tie_edge if u > 9.4 else tie            # tie, darker knot at the collar
    if u > 5.0 and v > 2.3:
        return shirt
    if u > 4.0 and v > 1.5:
        return lapel
    if 6.6 < u < 7.6 and -0.2 < v < 1.2:
        return square
    if 2.2 < u < 2.9:
        return lapel                                   # jacket button line / hem shadow
    return brown


BANANA = {"peel": _hex("#ffe44a"), "peel_hi": _hex("#fff4a6"), "peel_ridge": _hex("#e0b628"),
          "inner": _hex("#f6efce"), "fruit": _hex("#efe2a8"), "fruit_line": _hex("#e2d08a"),
          "spot": _hex("#7a5a22"), "end": _hex("#5a3a14")}


def print_banana_top(u, v):
    """The peeled banana: pale fruit up the torso with faint lengthwise lines,
    and the ragged top edge of the peel around the waist where it starts to
    hang down (see the banana_peel pants)."""
    edge = 3.0 + 0.7 * math.sin(v * 2.6 + 0.5)
    if u < edge - 0.7:
        return BANANA["peel"] if math.floor(v * 1.2) % 3 else BANANA["peel_ridge"]
    if u < edge:
        return BANANA["inner"]                                 # the peel's pale inside, folded over
    if abs(((v + 4) % 2.2) - 1.1) < 0.25:
        return BANANA["fruit_line"]
    return BANANA["fruit"]


def print_rocket_car_body(u, v):
    """The upright rocket car's middle: blue paint, a dark windshield across
    the chest (the nose is the hat), an orange stripe up the side."""
    if u > 7.0 and v > -1.6:
        return (150, 205, 245) if (math.floor(u * 2 + v) % 5 == 0) else (36, 54, 84)   # windshield
    if -0.5 < v < 0.7 and u < 7.0:
        return (255, 140, 30)                                  # racing stripe
    if abs(v - 0.1) < 1.1 and u < 7.0:
        return (245, 245, 250)                                 # white edges of the stripe
    return (110, 170, 255) if v < -2.4 else (30, 100, 230)


def print_hot_dog(u, v):
    """Under the hot dog's bun (see the hot_dog pants): sausage-colored, so
    the short sleeves read as part of the costume."""
    return HOT_DOG["dog_sh"] if v > 2.5 else HOT_DOG["dog"]


PRINTS = {
    # id: (label, fn)
    "hawaiian": ("Hawaiian", print_hawaiian),
    "tie_dye": ("Tie-dye", print_tie_dye),
    "wave": ("Wave", print_wave),
    "us_flag": ("US flag", print_us_flag),
    "camo": ("Camo", print_camo),
    "flames": ("Flames", print_flames),
    "checker": ("Checkerboard", print_checker),
    "galaxy": ("Galaxy", print_galaxy),
    "plaid": ("Plaid flannel", print_plaid),
    "retro_stripes": ("70s stripes", print_retro_stripes),
    "polka_dots": ("Polka dots", print_polka_dots),
    "lightning": ("Lightning bolt", print_lightning),
    "suit_brown": ("Brown suit jacket", print_suit_brown),
    "banana_top": ("Banana", print_banana_top),
    "rocket_car_body": ("Rocket car body", print_rocket_car_body),
    "hot_dog": ("Hot dog", print_hot_dog),
}


# Pants details drawn over the tinted pants (None = let the tint show):
# u runs down the leg from the hip (about -2.6 at the waist to ~16 at the
# ankle), v across it.
def legprint_parachute(u, v):
    """80s parachute pants: shiny nylon streaks, diagonal zippers on the thigh
    and shin, a knee seam and elastic ankle cuffs. Use any bright tint."""
    ankle = B["thigh"] + B["shin"] * 0.82
    if u > ankle:
        return (0, 0, 0, 96)                                   # elastic cuff
    for z in (3.4 + 0.9 * v, B["thigh"] + 3.0 - 0.9 * v):
        if abs(u - z) < 0.55:
            return (236, 236, 244, 255) if math.floor(u * 2) % 2 else (150, 152, 166, 255)   # zipper
    if abs(u - B["thigh"]) < 0.5:
        return (0, 0, 0, 72)                                   # knee seam
    if v < -0.6 and math.floor(u) % 3 == 0:
        return (255, 255, 255, 120)                            # nylon sheen
    if -0.1 < u < 0.6:
        return (0, 0, 0, 60)                                   # hip yoke seam
    return None


def legprint_banana_peel(u, v):
    """Banana-peel pants: the peel hangs down from the waist in strips that
    split apart near the top (showing the pale inside), with ridges, brown
    speckles and the dark peel end at the ankles where the feet come out."""
    ankle = B["thigh"] + B["shin"] * 0.82
    if u > ankle:
        return BANANA["end"] + (255,)
    if u < -2.0:
        return BANANA["inner"] + (255,)                        # the fold at the waist
    gap = max(0.0, (2.0 - u) * 0.22)                           # strips peel apart toward the top
    for b in (-0.8, 0.8):
        d = abs(v - b)
        if d < gap:
            return BANANA["inner"] + (255,)
        if d < gap + 0.22:
            return BANANA["peel_ridge"] + (255,)
    if _h(math.floor(u * 1.5), math.floor(v * 2 + 7)) > 0.95:
        return BANANA["spot"] + (255,)
    if v < -1.3:
        return BANANA["peel_hi"] + (255,)
    return BANANA["peel"] + (255,)


def legprint_rocket_car(u, v):
    """The car's back half: blue paint over the hips, an orange side skirt,
    and the dark undercarriage down to the rear wheels (drawn separately)."""
    if u < B["thigh"] * 0.7:
        if 1.0 < u < 1.8:
            return (255, 140, 30, 255)
        return (110, 170, 255, 255) if v < -1.2 else (30, 100, 230, 255)
    return (52, 54, 64, 255) if math.floor(u) % 3 else (34, 36, 44, 255)


def legprint_hot_dog(u, v):
    """Below the bun the legs are in the pants color (the store preset uses
    mustard yellow tights)."""
    return None


# pants layers drawn over the outline/shading layer (they bring their own edges)
LEG_PRINTS_OVER = {"rocket_car", "hot_dog"}

# Court-collection designs, painted on the shorts and the sneakers (the game's
# own store items, 2k-league tools/sprites/generate_store.py): (base, accent,
# light). Shorts: the accent band down the outer 23% of each leg, light to
# 36%, base after (Sunset adds an accent stripe every 6 rows). Sneakers: light
# at the toe end past 74%, the accent band 30-60%, base elsewhere.
COURT_COLLECTIONS = {
    "sunset": ((0x27, 0x21, 0x3E), (0xF2, 0x77, 0x62), (0xFF, 0xC8, 0x75)),
    "glacier": ((0x16, 0x3F, 0x51), (0x47, 0xC7, 0xD4), (0xDD, 0xFA, 0xF4)),
    "after_hours": ((0x18, 0x1C, 0x32), (0xB3, 0xF4, 0x5B), (0x93, 0x81, 0xE8)),
}


def court_shorts_colour(design, f, row):
    """f: 0 at the outer side of the leg .. 1 at the inner side; row: art px row."""
    base, accent, light = COURT_COLLECTIONS[design]
    if f < 0.23 or (design == "sunset" and row % 6 == 0):
        return accent
    return light if f < 0.36 else base


def court_shoe_colour(design, t):
    """t: 0 at the heel .. 1 at the toe."""
    base, accent, light = COURT_COLLECTIONS[design]
    return light if t > 0.74 else accent if 0.3 <= t <= 0.6 else base


LEG_PRINTS = {
    "parachute": ("Parachute pants", legprint_parachute),
    "rocket_car": ("Rocket car", legprint_rocket_car),
    "banana_peel": ("Banana peel", legprint_banana_peel),
    "hot_dog": ("Hot dog", legprint_hot_dog),
}



# ---------------------------------------------------------------- team uniforms
# Uniform patterns: two tinted accent layers (a, b) over the jersey and shorts
# colors, so every team can wear any pattern in its own colors (see
# teamUniforms.ts). A shirt pattern is a function of
#   h    0 at the hem .. 1 at the shoulders
#   arc  art px around the body from the centre of the chest (signed; the
#        side seam is at about +-7.4, the middle of the back at +-14.8)
# and a shorts pattern of
#   h    0 at the waistband .. 1 at the hem
#   s    art px from the side seam (signed)
# Each returns "a", "b" or None (the base color shows).
UNI_ARC = math.pi * 4.7             # arc length round half the torso (back centre)


def _bayer(i, j):
    return ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))[j % 4][i % 4] / 16


def _side_stripe(h, s):
    return "a" if abs(s) < 0.55 else "b" if abs(s) < 0.95 else None


def _hem(h, s, a=0.8, b=0.9):
    return "b" if h > b else "a" if h > a else None


def uni_classic(h, arc):
    """Side panels from the arm hole to the hem, piped."""
    d = abs(abs(arc) - UNI_ARC / 2)
    return "a" if d < 1.1 else "b" if d < 1.6 else None


def uni_retro(h, arc):
    """Two stripes round the hem, 70s style."""
    return "a" if 0.07 < h < 0.15 else "b" if 0.19 < h < 0.25 else None


def uni_chest_band(h, arc):
    """A wide band across the chest, edged."""
    return "a" if 0.56 < h < 0.74 else "b" if 0.5 < h < 0.8 else None


def uni_pinstripes(h, arc):
    return "a" if (abs(arc) % 2.2) < 0.75 else None


def uni_chevron(h, arc):
    """A V across the chest, pointing down."""
    d = h - 0.5 - 0.28 * min(1.0, abs(arc) / 7.4)
    return "a" if abs(d) < 0.07 else "b" if abs(d) < 0.11 else None


def uni_yoke(h, arc):
    """Contrast shoulders, piped where they meet the body."""
    return "a" if h > 0.8 else "b" if h > 0.75 else None


def uni_fade(h, arc):
    """Dithered fade from the hem up."""
    level = max(0.0, min(1.0, (0.62 - h) / 0.5))
    return "a" if _bayer(int(math.floor(arc * 1.0 + 40)), int(math.floor(h * 16))) < level else None


def uni_two_tone(h, arc):
    """Bottom half in the accent, split by a stripe."""
    return "a" if h < 0.44 else "b" if h < 0.5 else None


def uni_spots(h, arc):
    """Big blotches (cow print)."""
    x, y = arc / 2.6, h * 4.2
    for cx in (math.floor(x), math.floor(x) + 1):
        for cy in (math.floor(y), math.floor(y) + 1):
            if _h(int(cx) + 31, int(cy) + 7) > 0.55:
                ox, oy = 0.3 + 0.4 * _h(int(cx), int(cy) + 3), 0.3 + 0.4 * _h(int(cx) + 5, int(cy))
                if math.hypot(x - cx - ox + 0.5, (y - cy - oy + 0.5) * 1.2) < 0.42:
                    return "a"
    return None


def uni_skyline(h, arc):
    """A city skyline across the bottom, with lit windows."""
    col = int(math.floor((arc + 40) / 1.4))
    top = 0.16 + 0.3 * _h(col, 11)
    if h < top:
        if h < top - 0.06 and int(math.floor(h * 22)) % 3 == 1 and int(math.floor((arc + 40) * 1.4)) % 2 == 0:
            return "b"
        return "a"
    return None


def uni_flames(h, arc):
    """Flames licking up from the hem."""
    top = 0.22 + 0.2 * abs(math.sin(arc * 0.9)) + 0.07 * math.sin(arc * 2.3)
    return "b" if h < top - 0.12 else "a" if h < top else None


def uni_waves(h, arc):
    """Rolling water across the lower body."""
    w = 0.36 + 0.05 * math.sin(arc * 1.7)
    return "a" if h < w - 0.05 else "b" if h < w else None


def uni_plaid(h, arc):
    hb = int(math.floor(h * 10)) % 3 == 0
    vb = int(math.floor((arc + 40) / 1.5)) % 3 == 0
    return "b" if hb and vb else "a" if hb or vb else None


def uni_lightning(h, arc):
    """A zigzag bolt down the front."""
    k = (h * 6) % 2
    c = 1.4 + (k if k < 1 else 2 - k) * 2.2
    return "a" if abs(arc - c) < 0.65 else "b" if abs(arc - c) < 1.0 else None


def uni_stars(h, arc):
    """A starry yoke over a striped hem."""
    if h > 0.76:
        return "b" if _h(int(math.floor((arc + 40) * 0.9)), int(math.floor(h * 14))) > 0.82 else "a"
    return "a" if int(math.floor(h * 14)) % 2 == 0 and h < 0.3 else None


def uni_honeycomb(h, arc):
    """Hexagon cells (bees)."""
    y = h * 7
    row = int(math.floor(y))
    x = arc / 1.8 + (0.5 if row % 2 else 0)
    fx, fy = x - math.floor(x), y - row
    return "a" if fx < 0.18 or fy < 0.16 else None


# shorts that go with each shirt pattern
def short_classic(h, s):
    return _side_stripe(h, s)


def short_hem(h, s):
    return _hem(h, s)


def short_full(h, s):
    return "a" if h > 0.15 else None


UNIFORM_PATTERNS = {
    # id: (label, shirt, shorts)
    "classic": ("Classic", uni_classic, short_classic),
    "retro": ("Retro stripes", uni_retro, short_hem),
    "chest_band": ("Chest band", uni_chest_band, short_hem),
    "pinstripes": ("Pinstripes", uni_pinstripes, short_classic),
    "chevron": ("Chevron", uni_chevron, short_classic),
    "yoke": ("Yoke", uni_yoke, short_classic),
    "fade": ("Fade", uni_fade, short_hem),
    "two_tone": ("Two-tone", uni_two_tone, short_full),
    "spots": ("Spots", uni_spots, lambda h, s: uni_spots(h, s * 2.6 + 3)),
    "skyline": ("Skyline", uni_skyline, short_hem),
    "flames": ("Flames", uni_flames, lambda h, s: uni_flames(1 - h, s * 2)),
    "waves": ("Waves", uni_waves, lambda h, s: "a" if h > 0.62 + 0.06 * math.sin(s * 2.4) else None),
    "plaid": ("Plaid", uni_plaid, lambda h, s: uni_plaid(h * 0.6, s * 2)),
    "lightning": ("Lightning", uni_lightning, short_classic),
    "stars": ("Stars", uni_stars, short_hem),
    "honeycomb": ("Honeycomb", uni_honeycomb, lambda h, s: uni_honeycomb(h * 0.5, s * 2)),
}


def uniform_layers(info, bald):
    """Per pattern, the a and b masks for one frame: shirt pixels from the
    print coordinates (jersey only, not the arms), shorts from the pants
    coordinates (shorts cloth only)."""
    top = B["shoulder"] + 2.0
    hem = B["thigh"] * 0.55
    shirt, shorts = [], []
    for p, (u, v) in info["print_uv"].items():
        if split_tag(bald.get(p, ""))[0] in ("jersey0", "jersey1"):
            h = (u - 2.6) / (top - 2.6)
            arc = math.acos(max(-1.0, min(1.0, v / B["torso_r"]))) * 4.7
            shirt.append((p, h, arc))
    for p, (u, v) in info["leg_print_uv"].items():
        if split_tag(bald.get(p, ""))[0].startswith("shorts"):
            shorts.append((p, (u + 1.6) / (hem + 1.6), v))
    out = []
    for _, sfn, kfn in UNIFORM_PATTERNS.values():
        a, b = {}, {}
        for p, h, arc in shirt:
            r = sfn(h, arc)
            if r:
                (a if r == "a" else b)[p] = WHITE
        for p, h, s_ in shorts:
            r = kfn(h, s_)
            if r:
                (a if r == "a" else b)[p] = WHITE
        out.append((a, b))
    return out

def blit_head(layer, origin, style=None, facial=None, headwear=None):
    ox, oy = origin
    for r, row in enumerate(SKULL):
        for c, ch in enumerate(row):
            if ch != ".":
                layer.px[(ox + c + SKULL_OFF[0], oy + r + SKULL_OFF[1])] = SKULL_TAGS[ch]
    if facial:
        for (c, r), tag in FACIAL_HAIR[facial].items():
            layer.px[(ox + c, oy + r)] = tag
    if style:
        for (c, r), tag in HAIR_STYLES[style].items():
            layer.px[(ox + c, oy + r)] = tag
    if headwear:
        layer.hat_px = set()
        for (c, r), tag in HEADWEAR[headwear].items():
            layer.px[(ox + c, oy + r)] = tag
            if headwear not in ("headband", "wide_headband", "tied_headband"):
                layer.hat_px.add((ox + c, oy + r))
            if tag in GLOW_TAGS:
                layer.no_outline = getattr(layer, "no_outline", set())
                layer.no_outline.add((ox + c, oy + r))

# ---------------------------------------------------------------- ball (separate sheet)
BALL_COLORS = {
    "glint": (255, 244, 224, 255), "hi": (255, 196, 132, 255), "light": (250, 152, 74, 255),
    "base": (232, 114, 38, 255), "shade": (196, 82, 28, 255), "deep": (146, 56, 22, 255),
    "bounce": (214, 98, 40, 255), "seam": (56, 24, 14, 255), "seam_lit": (96, 42, 20, 255),
}
# Seams in ball coordinates (u right, v down, the ball is the unit disc),
# as implicit curves f(u, v) = 0: the classic small-ball design of two
# crossing curves and two side arcs.
BALL_SEAM_CURVES = [
    lambda u, v: v - (0.10 + 0.30 * u * u),                 # "equator", sagging like a great circle
    lambda u, v: u - (-0.08 + 0.26 * v * v),                # "meridian", bowing to the right
    lambda u, v: u - (0.50 + 0.30 * v * v),                 # right side arc  )
    lambda u, v: u + (0.62 + 0.24 * v * v),                 # left side arc   (
]


def ball_layer(center, rot_deg=0.0, squash=0.0):
    """Shaded pixel-art basketball. rot_deg spins the seams in the picture
    plane (counter-clockwise on screen: backspin for a ball moving right), so
    0..360 degrees is a full turn; the light stays put. squash > 0 flattens
    it for the bounce."""
    cx, cy = center
    rx = BALL_R * (1 + 0.18 * squash)
    ry = BALL_R * (1 - 0.22 * squash)
    L = (-0.5, -0.62, 0.6)
    ln = math.sqrt(sum(v * v for v in L))
    L = tuple(v / ln for v in L)
    th = math.radians(rot_deg)
    ct, st = math.cos(th), math.sin(th)
    layer = Layer()
    for y in range(int(cy - ry) - 2, int(cy + ry) + 3):
        for x in range(int(cx - rx) - 2, int(cx + rx) + 3):
            nx = (x + 0.5 - cx) / rx
            ny = (y + 0.5 - cy) / ry
            d2 = nx * nx + ny * ny
            if d2 > 1.0:
                continue
            nz = math.sqrt(max(0.0, 1 - d2))
            light = nx * L[0] + ny * L[1] + nz * L[2]
            if light > 0.93:
                c = BALL_COLORS["hi"]
            elif light > 0.62:
                c = BALL_COLORS["light"]
            elif light > -0.12:
                c = BALL_COLORS["base"]
            elif nx > 0.2 and ny > 0.3:
                c = BALL_COLORS["bounce"]                      # light bounced up off the floor
            else:
                c = BALL_COLORS["shade"]
            # seams: rotate into ball coordinates; a pixel is on a seam when
            # it is within half a pixel of the curve
            u, v = nx * ct + ny * st, -nx * st + ny * ct
            if d2 < 0.78:
                for f in BALL_SEAM_CURVES:
                    e = 1e-3
                    fv = f(u, v)
                    gu = (f(u + e, v) - fv) / e
                    gv = (f(u, v + e) - fv) / e
                    # gradient in pixels: ball units are rx px wide
                    if abs(fv) / (math.hypot(gu, gv) + 1e-9) * BALL_R < 0.5:
                        c = BALL_COLORS["seam_lit"] if light > 0.8 else BALL_COLORS["seam"]
                        break
            layer.px[(x, y)] = c
    # specular glint, fixed (the light doesn't spin with the ball)
    g = (int(math.floor(cx - rx * 0.45)), int(math.floor(cy - ry * 0.52)))
    if g in layer.px:
        layer.px[g] = BALL_COLORS["glint"]
    return layer


# ---------------------------------------------------------------- body
def draw_leg(layer, hip, thigh_deg, shin_deg, foot_rot, far, boot=False):
    skin, skin_s = ("skin1", "skin2") if far else ("skin0", "skin1")
    cloth, cloth_s = ("shorts1", "shorts2") if far else ("shorts0", "shorts1")
    sock, sock_s = ("sock1", "sock1") if far else ("sock0", "sock1")
    knee = add(hip, vec(thigh_deg, B["thigh"]))
    ankle = add(knee, vec(shin_deg, B["shin"]))
    td, sd = vec(thigh_deg), vec(shin_deg)

    def leg_uv(u, d, ox, oy, r):
        # pants-print coordinates: u down the leg from the hip, v across it
        layer.mark_uv(u, (ox * -d[1] + oy * d[0]) * r)

    def shin_fn(t, ox, oy):
        leg_uv(B["thigh"] + t * B["shin"], sd, ox, oy, B["shin_r"])
        if t > 0.62:
            return sock_s if lit(ox, oy) < -0.4 else sock
        tag = skin_s if lit(ox, oy) < -0.3 else skin
        return wear(tag, "pl", "sh") if t > 0.18 else wear(tag, "pl")      # trousers, tall socks
    def shin_r(t):
        # the calf swells below the knee, then the leg slims to the ankle
        if t < 0.6:
            return B["shin_r"] * (0.92 + 0.2 * math.sin(math.pi * t / 0.6 * 0.75))
        return B["shin_r"] * (0.92 + 0.2 * math.sin(math.pi * 0.75) + (0.72 - 0.92 - 0.2 * math.sin(math.pi * 0.75))
                              * (t - 0.6) / 0.4)
    layer.limb(knee, ankle, shin_r, shin_fn)

    def thigh_fn(t, ox, oy):
        leg_uv(t * B["thigh"], td, ox, oy, B["thigh_r"])
        if t < 0.55:
            return cloth_s if lit(ox, oy) < -0.2 else cloth
        return wear(skin_s if lit(ox, oy) < -0.3 else skin, "tl")     # long shorts
    # the thigh tapers from the hip to a slimmer knee
    layer.limb(hip, knee, lambda t: B["thigh_r"] * (1.08 - 0.26 * t), thigh_fn)

    # basketball shorts: a straight, slightly flared leg with a square hem
    hem = B["thigh"] * 0.68

    def opening_fn(t, ox, oy):
        leg_uv(t * hem, td, ox, oy, B["thigh_r"] + 0.7)
        if t > 0.86:
            return cloth_s                           # the hem
        return cloth_s if lit(ox, oy) < -0.2 else cloth
    layer.limb(hip, add(hip, vec(thigh_deg, hem)), lambda t: B["thigh_r"] + 0.5 + 0.4 * t, opening_fn,
               cap_b=False)
    # shoe
    fr = math.radians(foot_rot)
    fwd = (math.cos(fr), math.sin(fr))
    down = (-math.sin(fr), math.cos(fr))
    base = add(ankle, (down[0] * 1.2, down[1] * 1.2))
    heel = add(base, (-fwd[0] * 1.5, -fwd[1] * 1.5))
    toe = add(base, (fwd[0] * 3.2, fwd[1] * 3.2))
    upper = "shoe1" if far else "shoe0"

    def shoe_fn(a, h, top):
        if h > SHOE_SOLE:
            return "sole"                                   # a thick, flat cupsole
        if SHOE_LACES[0] < a < SHOE_LACES[1] and h < top + 0.9 and int(math.floor(a * 1.4)) % 2 == 0:
            return "sole"                                   # laces across the instep
        if a < -1.0 and h > -0.3:
            return "shoe1"                                  # heel counter
        return upper
    draw_sneaker(layer, base, fwd, down, shoe_fn)
    if boot:
        draw_boot(layer, knee, ankle, sd, heel, toe, fwd, down, far)
    return ankle


SHOE_BACK, SHOE_FRONT, SHOE_BOTTOM = -2.2, 4.1, 1.5
SHOE_SOLE = 0.55                 # sole from here down (art px below the ankle base)
SHOE_LACES = (0.9, 2.7)


def shoe_top(a):
    """Top edge of the sneaker in foot coordinates (negative is up): a high
    heel counter and collar, then the instep sloping down to the toe box."""
    if a < 0.5:
        return -1.7
    return -1.7 + (a - 0.5) / (SHOE_FRONT - 0.5) * 1.6


def draw_sneaker(layer, base, fwd, down, fn):
    """A side-view sneaker around `base` (just under the ankle): flat sole,
    raised heel, sloping instep, rounded toe. fn(a, h, top) gives the tag,
    with a along the foot (+ toward the toe) and h downward."""
    for y in range(int(base[1]) - 7, int(base[1]) + 8):
        for x in range(int(base[0]) - 7, int(base[0]) + 8):
            px, py = x + 0.5 - base[0], y + 0.5 - base[1]
            a = px * fwd[0] + py * fwd[1]
            h = px * down[0] + py * down[1]
            top = shoe_top(a)
            if not (SHOE_BACK <= a <= SHOE_FRONT and top <= h <= SHOE_BOTTOM):
                continue
            # rounded toe box and heel; the sole keeps a flat bottom
            if a > SHOE_FRONT - 1.1 and h < 0.9 and \
                    math.hypot((a - (SHOE_FRONT - 1.1)) / 1.1, (h - 0.9) / (0.9 - top)) > 1:
                continue
            if a < SHOE_BACK + 0.6 and h < -1.0 and \
                    math.hypot((a - (SHOE_BACK + 0.6)) / 0.6, (h + 1.0) / 0.7) > 1:
                continue
            layer.pos = (x + 0.5, y + 0.5)
            layer.px[(x, y)] = fn(a, h, top)


def draw_boot(layer, knee, ankle, sd, heel, toe, fwd, down, far):
    """Cowboy boot over the leg and sneaker: a shaft that flares out to a
    scalloped top with pull tabs and stitching, a long pointed toe and a
    stacked heel. Always covers the whole sneaker (boot_layers diffs it
    against the plain render)."""
    shade = 0.15 if far else 0.3
    # the side of the leg the toe points to (the shin's front)
    front = (-sd[1], sd[0]) if -sd[1] * fwd[0] + sd[0] * fwd[1] > 0 else (sd[1], -sd[0])
    top = add(knee, vec_from(sd, B["shin"] * 0.42))

    def shaft_fn(t, ox, oy):
        s_ = ox * front[0] + oy * front[1]                  # -1 back .. 1 front
        # V-dipped top edge with a dark collar; pull tabs stand up front and back
        dip = 0.16 * (1 - abs(s_))
        if t < dip:
            return None
        if t < dip + 0.17:
            return "bsb"
        if abs(s_ - 0.1) < 0.24 and 0.42 < t < 0.9:
            return "bst"                                     # stitched seam down the side
        return "bs1" if lit(ox, oy) < -shade else "bs0"
    layer.cone(top, add(ankle, vec_from(sd, 0.4)), B["shin_r"] + 1.05, B["shin_r"] + 0.45, shaft_fn)

    tip = add(toe, (fwd[0] * 2.0 + down[0] * 0.75, fwd[1] * 2.0 + down[1] * 0.75))

    def vamp_fn(t, ox, oy, toe_part=False):
        side = ox * down[0] + oy * down[1]
        if side > (0.5 if toe_part else 0.42):
            return "bh0"                                     # thin sole
        lt = lit(ox, oy)
        if toe_part and lt > 0.3 and 0.15 < t < 0.6 and not far:
            return "bvh"
        return "bv1" if lt < -shade or (far and side < -0.5) else "bv0"
    layer.capsule(heel, toe, 1.6, vamp_fn)
    base = add(heel, (fwd[0] * 1.5, fwd[1] * 1.5))
    draw_sneaker(layer, base, fwd, down,                     # the boot covers every sneaker pixel
                 lambda a, h, top: "bh0" if h > SHOE_SOLE else ("bv1" if far else "bv0"))
    layer.cone(toe, tip, 1.5, 0.45, lambda t, ox, oy: vamp_fn(t, ox, oy, True))
    # stacked heel under the back of the foot, slanting in (a riding heel)
    h_top = add(heel, (down[0] * 1.0 + fwd[0] * 0.2, down[1] * 1.0 + fwd[1] * 0.2))
    h_bot = add(heel, (down[0] * 2.3 + fwd[0] * 0.7, down[1] * 2.3 + fwd[1] * 0.7))

    def heel_fn(t, ox, oy):
        if t > 0.8:
            return "bh1"                                     # heel cap
        return "bh2" if lit(ox, oy) > 0.5 and not far else "bh0"
    layer.cone(h_top, h_bot, 1.25, 1.0, heel_fn)


def vec_from(d, length):
    return (d[0] * length, d[1] * length)


def arm_points(shoulder, upper_deg, fore_deg, reach=1.0):
    elbow = add(shoulder, vec(upper_deg, B["upper"] * reach))
    return elbow, add(elbow, vec(fore_deg, B["fore"] * reach))


def draw_arm(layer, shoulder, upper_deg, fore_deg, far, reach=1.0):
    skin, skin_s = ("skin1", "skin2") if far else ("skin0", "skin1")
    elbow, hand = arm_points(shoulder, upper_deg, fore_deg, reach)
    near = ("sf",) if far else ("sn",)          # one-arm shooting sleeve

    def upper_fn(t, ox, oy):
        tag = skin_s if lit(ox, oy) < -0.3 else skin
        if t < 0.5:
            # short sleeve: print coordinates continue from the shoulder
            layer.mark_uv(B["shoulder"] - 1 - t * B["upper"], ox * B["arm_r"] + (3 if far else -1))
            return wear(tag, "sa")
        return wear(tag, "sb", *near)

    def fore_fn(t, ox, oy):
        tag = skin_s if lit(ox, oy) < -0.3 else skin
        return wear(tag, "sb", *near, "wr") if t > 0.72 else wear(tag, "sb", *near)
    layer.capsule(shoulder, elbow, B["arm_r"], upper_fn)
    layer.capsule(elbow, hand, B["arm_r"] - 0.15, fore_fn)
    layer.capsule(hand, hand, 1.7, shaded(skin, skin_s, 0.5))
    return hand


def render(pose, style=None, stand_hip_y=None, facial=None):
    """Render one pose. Returns (pixels, info): pixels maps (x, y) in the
    virtual frame to a color tag. A pose with mirror=True is drawn facing
    the other way (mirrored about the anchor), for the middle of a spin."""
    grid, info = _render(pose, style, stand_hip_y, facial)
    if not pose.get("mirror"):
        return grid, info

    def mx(x):
        return 2 * HIP_X - 1 - x

    def mgrid(g_):
        return {(mx(x), y): t for (x, y), t in g_.items()}

    def mpt(p_):
        return None if p_ is None else [2 * HIP_X - p_[0], p_[1]]
    out = dict(info)
    for k in ("hip", "near_hand", "far_hand", "ball"):
        out[k] = mpt(info[k])
    hx, hy = info["head_origin"]
    out["head_origin"] = (mx(hx + HEAD_GRID_W - 1), hy)
    for k in ("print_uv", "leg_print_uv", "peel_flaps", "car_extras", "dog_extras"):
        out[k] = mgrid(info[k])
    out["restyle"] = lambda st, fac, hw=None: mgrid(info["restyle"](st, fac, hw))
    out["booted"] = lambda: mgrid(info["booted"]())
    return mgrid(grid), out


def _render(pose, style=None, stand_hip_y=None, facial=None):
    lean = pose.get("lean", 8)
    hip = (HIP_X + pose.get("dx", 0), 100.0)
    tdir = vec(180 - lean)  # up the torso; positive lean tips it forward
    shoulder_up = B["shoulder"] + pose.get("shrug", 0)
    shoulder = add(hip, (tdir[0] * shoulder_up, tdir[1] * shoulder_up))
    neck = add(hip, (tdir[0] * B["neck"], tdir[1] * B["neck"]))

    far_leg, near_leg, body = Layer(), Layer(), Layer()
    body.leg_uv = {}
    far_arm, near_arm, head = Layer(), Layer(), Layer()

    fl, nl = pose["far_leg"], pose["near_leg"]
    far_ankle = draw_leg(far_leg, add(hip, (-0.5, 0)), fl[0], fl[1], fl[2] if len(fl) > 2 else 0, True)
    near_ankle = draw_leg(near_leg, add(hip, (0.5, 0)), nl[0], nl[1], nl[2] if len(nl) > 2 else 0, False)

    # torso: jersey, then the shorts waist over its bottom
    chest_lo = add(hip, (tdir[0] * 2.0, tdir[1] * 2.0))
    chest_hi = add(hip, (tdir[0] * (B["shoulder"] - 1), tdir[1] * (B["shoulder"] - 1)))

    fwd_dir = vec(90 - lean)

    def torso_uv():
        # u: up the torso from the hip; v: across it, + toward the chest
        px, py = body.pos
        rx, ry = px - hip[0], py - hip[1]
        body.mark_uv(rx * tdir[0] + ry * tdir[1], rx * fwd_dir[0] + ry * fwd_dir[1])

    def jersey_fn(t, ox, oy):
        if t > 0.93 and abs(ox) < 0.45:
            return "trim0"          # collar / arm-hole trim
        px, py = body.pos
        if (px - hip[0]) * tdir[0] + (py - hip[1]) * tdir[1] < 1.0:
            return None             # tucked in: the shorts take over below the waistband
        torso_uv()
        return "jersey1" if lit(ox, oy) < -0.35 else "jersey0"
    body.capsule(chest_lo, chest_hi, B["torso_r"], jersey_fn)
    if B["belly"]:
        fwd = vec(90 - lean)
        bl = add(hip, (tdir[0] * 3.2 + fwd[0] * 1.4, tdir[1] * 3.2 + fwd[1] * 1.4))
        body.capsule(bl, add(bl, (tdir[0] * 1.5, tdir[1] * 1.5)), B["torso_r"] * 0.8, jersey_fn)

    waist = 2.6   # distance up the torso from the hip to the top of the shorts

    def shorts_fn(t, ox, oy):
        px, py = body.pos
        along = (px - hip[0]) * tdir[0] + (py - hip[1]) * tdir[1]
        if along > waist:
            return None             # above the waist: leave the jersey
        if along > waist - 1:
            return "trim0"          # waistband
        body.mark_uv(-along, (px - hip[0]) * fwd_dir[0] + (py - hip[1]) * fwd_dir[1], body.leg_uv)
        return "shorts1" if lit(ox, oy) < -0.35 else "shorts0"
    # the seat of the shorts: straight sides, cut square at the bottom (the
    # legs of the shorts carry on below it), so the hips don't read as an egg
    body.limb(add(hip, (tdir[0] * -1.2, tdir[1] * -1.2)), add(hip, (tdir[0] * 1.5, tdir[1] * 1.5)),
              lambda t: B["hip_r"] * (0.94 + 0.06 * t), shorts_fn, cap_a=False)
    body.capsule(shoulder, add(shoulder, (tdir[0] * 1.2, tdir[1] * 1.2)), 2.0,
                 lambda t, ox, oy: torso_uv() or "jersey0")
    # neck + head (rebuilt cheaply for each hair / facial-hair variant)
    hx = int(round(neck[0])) - HEAD_ANCHOR[0] + pose.get("head_dx", 0)
    hy = int(round(neck[1])) - HEAD_ANCHOR[1] + pose.get("head_dy", 0)
    neck_r = B["neck_r"]

    def make_head(st, fac, hw=None):
        h = Layer()
        h.capsule(add(neck, (tdir[0] * -1.5, tdir[1] * -1.5)), neck, neck_r, shaded("skin0", "skin1", 0.1))
        blit_head(h, (hx, hy), st, fac, hw)
        return h
    head = make_head(style, facial)

    reach = pose.get("reach", 1.0)
    fa, na = pose["far_arm"], pose["near_arm"]
    far_hand = draw_arm(far_arm, add(shoulder, (-0.3, 0.3)), fa[0], fa[1], True, reach)
    near_hand = draw_arm(near_arm, shoulder, na[0], na[1], False, reach)

    # motion smear: the path the near hand swept through since earlier poses
    smear = {}
    if pose.get("smear"):
        path = [arm_points(shoulder, u, f, reach)[1] for u, f in pose["smear"]] + [near_hand]
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            steps = int(max(abs(bx - ax), abs(by - ay)) * 2) + 1
            for k in range(steps + 1):
                t = k / steps
                x, y = ax + (bx - ax) * t, ay + (by - ay) * t
                for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1)):
                    smear[(int(x + ox - 0.5), int(y + oy - 0.5))] = "smear"

    # vertical placement: grounded poses stand on the floor, 'lift' poses
    # are raised relative to the standing hip height
    legs_bottom = max(y for (_, y) in list(far_leg.px) + list(near_leg.px))
    if "lift" in pose and stand_hip_y is not None:
        dy = (stand_hip_y - pose["lift"]) - hip[1]
    else:
        dy = GROUND - legs_bottom
    dy = int(round(dy))
    # bob > 0 sinks the upper body (legs stay planted); bob < 0 lifts it all
    bob = pose.get("bob", 0)
    dy_legs = dy + min(bob, 0)
    dy += bob

    if pose.get("arms_behind_head"):
        # arms straight up would hide the face, so tuck them behind the head
        order = [far_arm, far_leg, near_leg, body, near_arm, head]
    else:
        order = [far_arm, far_leg, near_leg, body, head, near_arm]

    # outlines of everything but the head are computed once and reused
    cached = {id(l): (l.outline(), l.px) for l in order if l is not head}
    behind = pose.get("arms_behind_head")
    skull_top = hy + SKULL_OFF[1] + 1

    def paint(grid, layers, head_layer):
        clipped = False
        for layer in layers:
            shift = dy_legs if layer in (far_leg, near_leg) else dy
            srcs = (head_layer.outline(), head_layer.px) if layer is head else cached[id(layer)]
            for src in srcs:
                for (x, y), tag in src.items():
                    y2 = y + shift
                    if 0 <= x < FRAME_W and 0 <= y2 < FRAME_H:
                        grid[(x, y2)] = tag
                    else:
                        clipped = True
        return clipped

    # everything drawn before the head is stacked once
    split = order.index(head)
    under = {}
    for (x, y), tag in smear.items():
        if 0 <= x < FRAME_W and 0 <= y + dy < FRAME_H:
            under[(x, y + dy)] = tag
    under_clipped = paint(under, order[:split], None)

    def compose(head_layer):
        grid = dict(under)
        clipped = paint(grid, order[split:], head_layer) or under_clipped
        if behind:
            # hands raised above the skull stay in front of big hair (afro
            # etc.), but hats stay in front of the arms
            hat = getattr(head_layer, "hat_px", set())
            for layer in (far_arm, near_arm):
                for src in cached[id(layer)]:
                    for (x, y), tag in src.items():
                        if (y < skull_top and (x, y) not in hat and 0 <= x < FRAME_W
                                and 0 <= y + dy < FRAME_H):
                            grid[(x, y + dy)] = tag
        return grid, clipped

    grid, clipped = compose(head)

    def booted():
        """The same pose with cowboy boots (see boot_layers)."""
        swap = {}
        for leg, side, far in ((far_leg, fl, True), (near_leg, nl, False)):
            bl = Layer()
            draw_leg(bl, add(hip, (-0.5 if far else 0.5, 0)), side[0], side[1], side[2] if len(side) > 2 else 0,
                     far, boot=True)
            swap[id(leg)] = (bl.outline(), bl.px)
        g_ = {}
        for (x, y), tag in smear.items():
            if 0 <= x < FRAME_W and 0 <= y + dy < FRAME_H:
                g_[(x, y + dy)] = tag
        for layer in order:
            shift = dy_legs if layer in (far_leg, near_leg) else dy
            srcs = (head.outline(), head.px) if layer is head else swap.get(id(layer), cached.get(id(layer)))
            for src in srcs:
                for (x, y), tag in src.items():
                    if 0 <= x < FRAME_W and 0 <= y + shift < FRAME_H:
                        g_[(x, y + shift)] = tag
        if behind:
            for layer in (far_arm, near_arm):
                for src in cached[id(layer)]:
                    for (x, y), tag in src.items():
                        if y < skull_top and 0 <= x < FRAME_W and 0 <= y + dy < FRAME_H:
                            g_[(x, y + dy)] = tag
        return g_

    # banana-peel flaps: strips that hang from the waist and curl outward
    # past the legs (only where nothing but legs or empty space is drawn,
    # so the arms stay in front of them)
    def leg_or_empty(p):
        t_ = grid.get(p)
        if t_ is None:
            return True
        base, regs = split_tag(t_)
        return base.startswith("shorts") or base.startswith("sock") or "tl" in regs or "pl" in regs

    peel_flaps = {}
    waist_pt = add(hip, (tdir[0] * 1.6, tdir[1] * 1.6))
    flap_r = B["hip_r"] + 0.4
    length = B["thigh"] * 1.25
    for side, flare, wid in ((1.0, 4.2, 1.8), (-1.0, 3.8, 1.8), (0.15, 0.6, 1.5)):
        steps = int(length * 3)
        for k in range(steps + 1):
            t = k / steps
            cx = waist_pt[0] + fwd_dir[0] * side * flap_r + side * flare * t * t * (1 if abs(side) > 0.5 else 0)
            cy = waist_pt[1] + fwd_dir[1] * side * flap_r + t * length
            w = wid * (1 - 0.45 * t)
            for j in range(-int(math.ceil(w)), int(math.ceil(w)) + 1):
                if abs(j) > w:
                    continue
                q = (int(math.floor(cx + j)), int(math.floor(cy)) + dy)
                if not leg_or_empty(q):
                    continue
                outer = j * (1 if side >= 0 else -1) >= w - 0.8      # the edge curling out shows the inside
                if t > 0.86:
                    col = BANANA["end"]
                elif outer and t > 0.15:
                    col = BANANA["inner"]
                elif j == 0:
                    col = BANANA["peel_ridge"]
                else:
                    col = BANANA["peel_hi"] if (j < 0) == (side >= 0) else BANANA["peel"]
                peel_flaps[q] = col + (255,)
    for (x, y) in list(peel_flaps):                                  # dark outline around the flaps
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in peel_flaps and grid.get(n) is None:
                peel_flaps[n] = (60, 36, 10, 255)
    peel_flaps = {p_: c_ for p_, c_ in peel_flaps.items() if 0 <= p_[0] < FRAME_W and 0 <= p_[1] < FRAME_H}

    # rocket-car extras: wheels at the hands (front) and feet (rear), a boost
    # flame out the back. The spokes turn with the legs, so they spin as he runs.
    car_extras = {}
    spin = math.radians(nl[0] * 3 + fl[0] * 2)
    CAR = {"tire": (28, 28, 34, 255), "wall": (64, 64, 72, 255), "rim": (196, 202, 214, 255),
           "hub": (112, 118, 130, 255), "spoke": (60, 64, 74, 255)}

    def wheel(cx, cy, r, ok):
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if d > r or not ok((x, y)):
                    continue
                if d > r - 1.0:
                    col = CAR["tire"]
                elif d > r - 1.7:
                    col = CAR["wall"]
                elif d < 0.8:
                    col = CAR["hub"]
                else:
                    a = (math.atan2(y + 0.5 - cy, x + 0.5 - cx) - spin) % (math.pi / 2)
                    col = CAR["spoke"] if a < 0.45 else CAR["rim"]
                car_extras[(x, y)] = col

    def anywhere(q):
        return 0 <= q[0] < FRAME_W and 0 <= q[1] < FRAME_H

    def car_behind(q):
        return anywhere(q) and (grid.get(q) is None or leg_or_empty(q))

    # the car body, seen from the side and standing on its tail: one slab the
    # width of the nose (the hat), from the neck down to the knees, behind the
    # near arm (that arm holds a front wheel). Roof and windows on the back
    # side, the underside skirt on the front side.
    top_u, bot_u, half = B["neck"] + 2.0, -B["thigh"] * 0.9, 7.0
    near_arm_line = set(near_arm.outline())
    slab = {}
    for y in range(FRAME_H):
        for x in range(FRAME_W):
            rx, ry = x + 0.5 - hip[0], y - dy + 0.5 - hip[1]
            u_ = rx * tdir[0] + ry * tdir[1]
            v_ = rx * fwd_dir[0] + ry * fwd_dir[1]
            if not (bot_u <= u_ <= top_u and -half <= v_ <= half):
                continue
            cu = u_ - bot_u
            cv = min(v_ + half, half - v_)
            if cu < 2.5 and cv < 2.5 and math.hypot(2.5 - cu, 2.5 - cv) > 2.5:
                continue                                              # rounded tail corners
            if (x, y - dy) in near_arm.px or (x, y - dy) in near_arm_line:
                continue
            if 2.0 < u_ < top_u and -6.2 < v_ < -2.2:
                if 6.0 < u_ < 6.9:
                    col = (18, 60, 150)                               # pillar between the windows
                else:
                    col = (170, 215, 250) if math.floor(u_ * 0.8 - v_) % 4 == 0 else (44, 64, 98)  # side windows
            elif v_ < -6.2:
                col = (110, 170, 255)                                 # roof edge catching the light
            elif v_ > 6.0:
                col = (24, 24, 30)                                    # underside skirt
            elif 2.3 < v_ < 3.5 and u_ < 9.0:
                col = (255, 140, 30)                                  # decal stripe
            elif 3.5 <= v_ < 4.0 and u_ < 9.0:
                col = (245, 245, 250)
            elif abs(v_ - 0.6) < 0.5 and -1 < u_ < 8:
                col = (18, 60, 150)                                   # door seam
            elif u_ < bot_u + 1.2:
                col = (24, 24, 30)                                    # rear bumper
            else:
                col = (30, 100, 230)
            slab[(x, y)] = col + (255,)
    for (x, y) in list(slab):                       # crisp dark edge (this layer is drawn over the outlines)
        if any(n not in slab and (n[0], n[1] - dy) not in near_arm.px and (n[0], n[1] - dy) not in near_arm_line
               for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
            slab[(x, y)] = (20, 20, 26, 255)
    car_extras.update(slab)
    # boost flame out of the tail, down and back (behind everything)
    def at(u_, v_):
        return (hip[0] + tdir[0] * u_ + fwd_dir[0] * v_, hip[1] + tdir[1] * u_ + fwd_dir[1] * v_)
    noz = at(bot_u + 0.5, -4.0)
    fdir = (-fwd_dir[0] * 0.55, 0.85)
    fl_len = 8.0 + 1.5 * math.sin(spin * 3)
    for k in range(int(fl_len * 3)):
        t = k / (fl_len * 3)
        cx, cy = noz[0] + fdir[0] * t * fl_len, noz[1] + fdir[1] * t * fl_len
        w = 2.2 * (1 - t) + 0.4
        for j in range(-2, 3):
            q = (int(math.floor(cx + fdir[1] * j * w / 2)), int(math.floor(cy - fdir[0] * j * w / 2)) + dy)
            if not car_behind(q) or q in slab:
                continue
            col = (255, 250, 210, 255) if t < 0.25 else (255, 200, 60, 255) if t < 0.55 else \
                (255, 120, 30, 255) if t < 0.8 else (220, 50, 30, 255)
            car_extras[q] = col
    # rear wheels at the feet (far one only where it's behind)
    wheel(far_ankle[0] + 0.4, far_ankle[1] - 0.2 + dy_legs, 3.0, car_behind)
    wheel(near_ankle[0] + 0.6, near_ankle[1] - 0.2 + dy_legs, 3.2, anywhere)
    # front wheels at the hands: these dribble the ball
    wheel(far_hand[0], far_hand[1] + dy, 3.1, lambda q: anywhere(q) and (grid.get(q) is None or
                                                                          (q[0], q[1] - dy) in far_arm.px))
    wheel(near_hand[0], near_hand[1] + dy, 3.4, anywhere)
    for (x, y) in list(car_extras):                                    # dark outline where it sticks out
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in car_extras and grid.get(n) is None and anywhere(n):
                car_extras[n] = (20, 20, 26, 255)

    # hot dog: the bun front and back, the sausage between them with a mustard
    # squiggle, from the neck (where the hood takes over) to mid-thigh. Drawn
    # over the outlines like the car, behind the near arm.
    dog_extras = {}
    bun_top, bun_bot, half, meat = B["shoulder"] + 2.0, -B["thigh"] * 0.55, 8.0, 2.8
    dog_top, dog_bot = bun_top - 1.2, bun_bot + 1.2
    for y in range(FRAME_H):
        for x in range(FRAME_W):
            if (x, y - dy) in near_arm.px or (x, y - dy) in near_arm_line:
                continue
            rx, ry = x + 0.5 - hip[0], y - dy + 0.5 - hip[1]
            u_ = rx * tdir[0] + ry * tdir[1]
            v_ = rx * fwd_dir[0] + ry * fwd_dir[1]
            av = abs(v_)
            col = None
            if av < meat and dog_bot <= u_ <= dog_top:
                if abs(v_ - 1.3 * math.sin(u_ * 1.25)) < 0.6 and dog_bot + 1.5 < u_ < dog_top - 1:
                    col = HOT_DOG["mustard"]
                elif v_ < -1.6:
                    col = HOT_DOG["dog_hi"]
                elif v_ > 1.9:
                    col = HOT_DOG["dog_sh"]
                else:
                    col = HOT_DOG["dog"]
            elif meat <= av <= half and bun_bot <= u_ <= bun_top:
                # each half is a long loaf: an ellipse across, flat-ish along
                mid_u, len_u = (bun_top + bun_bot) / 2, (bun_top - bun_bot) / 2
                wv = (half - meat) / 2
                cv_ = (av - meat - wv) / wv                           # -1 at the cut .. 1 at the crust
                cu_ = (u_ - mid_u) / len_u
                if cu_ ** 4 + max(cv_, 0) ** 2 * (1 + 0.0 * cu_) > 1 or (cv_ < 0 and cu_ ** 4 > 1 - 0.6 * cv_ ** 2):
                    continue                                          # rounded loaf ends
                lt = -cu_ * 0.5 - (cv_ if v_ < 0 else -cv_) * 0.3     # light from the upper back
                if cv_ < -0.55:
                    col = HOT_DOG["crumb"]                            # the soft inside, cut open
                elif lt > 0.25:
                    col = HOT_DOG["crust_hi"]
                elif lt < -0.35 or cv_ > 0.75:
                    col = HOT_DOG["crust_dk"]
                else:
                    col = HOT_DOG["crust"]
            if col:
                dog_extras[(x, y)] = col + (255,)
    for (x, y) in list(dog_extras):                   # crisp dark edge (drawn over the outline layer)
        if any(n not in dog_extras and (n[0], n[1] - dy) not in near_arm.px
               and (n[0], n[1] - dy) not in near_arm_line
               for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
            dog_extras[(x, y)] = HOT_DOG["edge"] + (255,)
    dog_extras = {p_: c_ for p_, c_ in dog_extras.items() if anywhere(p_)}

    # print coordinates for every visible shirt pixel (torso and short sleeves)
    print_uv = {}
    for (x, y), tag in grid.items():
        base, regs = split_tag(tag)
        q = (x, y - dy)
        if base in ("jersey0", "jersey1") and q in body.uv:
            print_uv[(x, y)] = body.uv[q]
        elif "sa" in regs:
            src = near_arm if q in near_arm.px else far_arm
            if q in src.uv:
                print_uv[(x, y)] = src.uv[q]

    # pants-print coordinates for every visible pants pixel (shorts, long
    # shorts / trouser legs, socks under trousers)
    leg_print_uv = {}
    for (x, y), tag in grid.items():
        base, regs = split_tag(tag)
        if not (base.startswith("shorts") or base.startswith("sock") or "tl" in regs or "pl" in regs):
            continue
        qb, ql = (x, y - dy), (x, y - dy_legs)
        if base.startswith("shorts") and qb in body.leg_uv:
            leg_print_uv[(x, y)] = body.leg_uv[qb]
        else:
            src = near_leg if ql in near_leg.px else far_leg
            if ql in src.uv:
                leg_print_uv[(x, y)] = src.uv[ql]

    def ball_spot(spec):
        """Ball centre (before the vertical shift) and depth for a ball spec.
        Depth: +1 near (camera) side, 0 centred in front, -1 far side."""
        kind, a, b = spec[:3]
        d = spec[3] if len(spec) > 3 else BALL_DEPTH[kind]
        if kind == "near":
            pt = add(near_hand, (a, b))
        elif kind == "far":
            pt = add(far_hand, (a, b))
        elif kind == "between":
            pt = add(((near_hand[0] + far_hand[0]) / 2, (near_hand[1] + far_hand[1]) / 2), (a, b))
        elif kind == "hip":
            pt = add(hip, (a, b))
        else:                    # "ground": resting on the floor, x relative to the hip
            pt = (hip[0] + a, GROUND + 1 - BALL_R - dy)
        return pt, d

    ball = None
    depth = None
    if pose.get("ball"):
        if pose["ball"][0] == "lerp":           # in-between frame: blend two specs
            _, spec_a, spec_b, t = pose["ball"]
            (pa, da), (pb, db) = ball_spot(spec_a), ball_spot(spec_b)
            ball = (pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t)
            depth = round(da + (db - da) * t, 2)
        else:
            ball, depth = ball_spot(pose["ball"])
        ball = [ball[0], ball[1] + dy]

    info = {
        "hip": [hip[0], hip[1] + dy],
        "near_hand": [near_hand[0], near_hand[1] + dy],
        "far_hand": [far_hand[0], far_hand[1] + dy],
        "ball": ball,
        "ball_depth": depth,
        "lift": max(0, GROUND - (legs_bottom + dy_legs)),
        "clipped": clipped,
        "head_origin": (hx, hy + dy),
        "print_uv": print_uv,
        "leg_print_uv": leg_print_uv,
        "peel_flaps": peel_flaps,
        "car_extras": car_extras,
        "dog_extras": dog_extras,
        # same pose with a different hair style / facial hair, without redrawing the body
        "restyle": lambda st, fac, hw=None: compose(make_head(st, fac, hw))[0],
        "booted": booted,
    }
    return grid, info


# ---------------------------------------------------------------- animations
BALL_DEPTH = {"near": 0.5, "far": -0.5, "between": 0.0, "hip": 0.5, "ground": 0.5}


def P(near_leg, far_leg, near_arm, far_arm, **kw):
    d = {"near_leg": near_leg, "far_leg": far_leg, "near_arm": near_arm, "far_arm": far_arm}
    d.update(kw)
    return d


def lerp_pose(a, b, t):
    """In-between of two poses: joint angles and offsets blend linearly,
    on/off switches come from the nearer pose, and the ball blends too."""
    out = dict(a if t < 0.5 else b)
    for k in ("near_leg", "far_leg", "near_arm", "far_arm"):
        ta, tb = list(a[k]), list(b[k])
        n = max(len(ta), len(tb))
        ta += [0] * (n - len(ta))
        tb += [0] * (n - len(tb))
        out[k] = tuple(x + (y - x) * t for x, y in zip(ta, tb))
    for k, default in (("lean", 8), ("dx", 0), ("shrug", 0), ("reach", 1.0)):
        if k in a or k in b:
            out[k] = a.get(k, default) + (b.get(k, default) - a.get(k, default)) * t
    for k in ("bob", "head_dx", "head_dy"):
        if k in a or k in b:
            out[k] = int(round(a.get(k, 0) + (b.get(k, 0) - a.get(k, 0)) * t))
    if a.get("ball") and b.get("ball"):
        out["ball"] = a["ball"] if t == 0 else ("lerp", a["ball"], b["ball"], t)
    return out


def resample(keys, n, loop=True):
    """n evenly spaced poses through a list of key poses."""
    span = len(keys) if loop else len(keys) - 1
    out = []
    for i in range(n):
        pos = i * span / (n if loop else n - 1)
        k = int(pos)
        t = pos - k
        a = keys[k % len(keys)]
        b = keys[(k + 1) % len(keys)] if (loop or k + 1 < len(keys)) else a
        out.append(lerp_pose(a, b, t) if t > 1e-6 else dict(a))
    return out


def swap_sides(pose, legs=True):
    """Mirror a pose through the body: near and far limbs trade places and
    the ball moves to the other side (depth flips)."""
    p = dict(pose)
    p["near_arm"], p["far_arm"] = pose["far_arm"], pose["near_arm"]
    if legs:
        p["near_leg"], p["far_leg"] = pose["far_leg"], pose["near_leg"]
    if pose.get("ball"):
        b = pose["ball"]
        kind = {"near": "far", "far": "near"}.get(b[0], b[0])
        depth = b[3] if len(b) > 3 else BALL_DEPTH[b[0]]
        p["ball"] = (kind, b[1], b[2], -depth)
    return p


# Run cycle: (thigh, shin, foot_rot) per frame for the near leg. The far leg
# uses the same table shifted by half a cycle; arms swing opposite the legs.
RUN_LEG = [
    (34, 12, -6),     # contact, heel strike
    (18, -8, 0),      # down / weight on it
    (0, -22, 10),     # passing under the body
    (-24, -48, 30),   # push off
    (-32, -96, 50),   # kick back
    (-4, -98, 40),    # recovery, heel under butt
    (32, -48, 10),    # knee drive
    (44, -4, -10),    # reach
]
RUN_ARM = [  # (upper, forearm) for the near arm
    (-30, 50), (-20, 60), (0, 80), (25, 115),
    (40, 135), (30, 120), (5, 85), (-25, 55),
]
RUN_BOB = [0, 1, 0, -1, -1, 0, 0, -1]
# The classic run and dribble_run: a step lands on keys 0 and 4 and pushes off
# on 3 and 7, so the body sinks after each landing and is airborne (2 px up)
# on every push-off. That flight phase is most of what makes a run read as
# fast instead of a walk on the spot.
RUN_BOB_LIVE = [0, 1, 0, -2, 0, 1, 0, -2]
RUN_LEAN_LIVE = [14, 13, 15, 17, 14, 13, 15, 17]   # tips into each push-off


def run_arm_live(k):
    """RUN_ARM with a harder pump: the arm drives further each way and the
    elbow closes as it comes forward."""
    up, fo = RUN_ARM[k]
    return (up * 1.3, fo + up * 0.35)


def idle_frames():
    return [P((8, -4, 0), (-6, -2, 0), (22 - b * 2, 50 - b * 4), (-14, 20), lean=4, bob=b)
            for b in [0, 0, 1, 1]]


RUN_FRAMES = 12   # locomotion cycles are 12 frames: 8 key poses + in-betweens


def run_keys():
    return [P(RUN_LEG[i], RUN_LEG[(i + 4) % 8], run_arm_live((i + 4) % 8), run_arm_live(i),
              lean=RUN_LEAN_LIVE[i], bob=RUN_BOB_LIVE[i]) for i in range(8)]


def run_frames():
    return resample(run_keys(), RUN_FRAMES)


def dribble_frames():
    # one bounce per cycle: hand pushes down, ball hits the floor on frame 3
    arm = [(30, 70), (28, 45), (30, 40), (32, 50), (32, 60), (30, 70)]
    ball = [("near", 1.5, 4.5, 1), ("near", 1.5, 5.0, 1), ("hip", 12, 7, 1),
            ("ground", 11, 0, 1), ("hip", 12, 7, 1), ("near", 1.5, 4.8, 1)]
    bob = [0, 1, 1, 1, 0, 0]
    return [P((22, -14, 0), (-14, -34, 12), arm[i], (40, 90), lean=16, bob=bob[i], ball=ball[i])
            for i in range(6)]


def dribble_run_frames():
    # two bounces per stride; the near hand keeps dribbling out in front
    arm = [(32, 72), (30, 45), (30, 38), (32, 60)] * 2
    ball = [("near", 1.5, 4.5, 1), ("hip", 13, 8, 1), ("ground", 13, 0, 1), ("hip", 13, 8, 1)] * 2
    return resample([P(RUN_LEG[i], RUN_LEG[(i + 4) % 8], arm[i], run_arm_live(i),
                       lean=RUN_LEAN_LIVE[i] + 2, bob=RUN_BOB_LIVE[i], ball=ball[i]) for i in range(8)], RUN_FRAMES)


def dribble_far_frames():
    # the same dribble with the far hand (after a crossover up the screen)
    return [swap_sides(p) for p in dribble_frames()]


def dribble_run_far_frames():
    # the legs keep the same stride as dribble_run so the two can swap
    # mid-run; only the dribbling hand changes
    arm = [(32, 72), (30, 45), (30, 38), (32, 60)] * 2
    ball = [("far", 1.5, 4.5, -1), ("hip", 13, 8, -1), ("ground", 13, 0, -1), ("hip", 13, 8, -1)] * 2
    return resample([P(RUN_LEG[i], RUN_LEG[(i + 4) % 8], run_arm_live((i + 4) % 8), arm[i],
                       lean=RUN_LEAN_LIVE[i] + 2, bob=RUN_BOB_LIVE[i], ball=ball[i]) for i in range(8)], RUN_FRAMES)


IDLE_POSE = P((8, -4, 0), (-6, -2, 0), (22, 50), (-14, 20), lean=4)
DRIBBLE_POSE = P((22, -14, 0), (-14, -34, 12), (30, 70), (40, 90), lean=16, ball=("near", 1.5, 4.5, 1))


def run_start_frames():
    # from standing into the first stride; ends one step before run frame 0
    return [
        P((10, -10, 0), (-10, -14, 10), (10, 60), (-10, 30), lean=8, bob=1),       # load
        P((26, -16, 0), (-16, -34, 20), (-12, 58), (18, 105), lean=13, bob=1),     # first push
        P((38, 4, -6), (-26, -56, 32), (-26, 52), (34, 125), lean=15),             # stride out
    ]


def run_stop_frames():
    # plant the lead foot, skid, settle into the idle stance
    return [
        P((44, 10, -10), (-20, -50, 30), (-10, 40), (20, 100), lean=4),
        P((46, 20, -12), (-8, -40, 20), (20, 60), (30, 80), lean=-8, bob=1),
        P((30, 2, 0), (-4, -20, 10), (24, 58), (-6, 36), lean=-2, bob=1),
        P((14, -6, 0), (-6, -4, 0), (22, 52), (-12, 22), lean=3),
        dict(IDLE_POSE),
    ]


# Turns flip facing at events.flipAt. The frames either side of the flip are
# square-on and mirror each other, so the switch doesn't read as a jump.
def turn_frames():
    square = dict(near_leg=(0, -2, 0), far_leg=(0, -2, 0), near_arm=(6, 32), far_arm=(-4, 26))
    return [
        dict(IDLE_POSE),
        P((4, -4, 0), (-2, -4, 0), (12, 42), (-8, 28), lean=2, bob=1),          # gather
        P(**square, lean=-1, bob=1, dx=-1),                                     # square up (old facing)
        P(**square, lean=1, bob=1, dx=1),                                       # square up (new facing)
        P((12, -6, 0), (-8, -6, 5), (18, 48), (-12, 24), lean=6),               # settle
        dict(IDLE_POSE),
    ]


def turn_run_frames():
    square = dict(near_leg=(20, -10, 0), far_leg=(10, -20, 0), near_arm=(20, 60), far_arm=(15, 55))
    return [
        P((44, 10, -10), (-20, -50, 30), (-10, 40), (20, 100), lean=2),          # plant
        P((50, 22, -14), (-4, -36, 20), (30, 70), (40, 90), lean=-10, bob=1),    # skid
        P(**square, lean=-3, bob=1, dx=-1),                                      # low and square (old facing)
        P(**square, lean=10, bob=1, dx=1),                                       # push off (new facing)
        P((30, -20, 0), (-24, -50, 30), (-20, 60), (25, 115), lean=16),          # first stride
        run_keys()[0],                                                           # = run frame 0
    ]


def turn_dribble_frames():
    # the ball bounces between the feet while the body squares up, so the
    # flip happens with the ball on the floor under the player
    square = dict(near_leg=(16, -10, 0), far_leg=(4, -18, 0), near_arm=(25, 40), far_arm=(30, 60))
    return [
        dict(DRIBBLE_POSE),
        P((30, -2, -6), (-10, -30, 15), (28, 45), (40, 80), lean=2, bob=1, ball=("hip", 8, 8, 0.6)),
        P(**square, lean=-2, bob=1, dx=-1, ball=("ground", 0, 0, 0.3)),
        P(**square, lean=4, bob=1, dx=1, ball=("ground", 0, 0, 0.3)),
        P((24, -12, 0), (-12, -30, 10), (28, 45), (40, 85), lean=12, ball=("hip", 10, 8, 1)),
        dict(DRIBBLE_POSE),
    ]


def crossover_up_frames():
    """Crossover from the near hand to the far hand. The near side faces the
    camera, so the player cuts up the screen (away from the camera). Facing
    right that is a cross to his left; flipped to face left it is still up."""
    return [
        # 0 dribbling with the near hand
        P((22, -14, 0), (-14, -34, 12), (30, 70), (40, 90), lean=16, ball=("near", 1.5, 4.5, 1)),
        # 1 sink low and push the ball down across the body
        P((30, -20, 0), (-22, -44, 15), (42, 40), (35, 75), lean=22, bob=1, ball=("hip", 11, 9, 0.5)),
        # 2 ball bounces in front, between the feet
        P((30, -20, 0), (-22, -44, 15), (22, 40), (38, 55), lean=24, bob=1, ball=("ground", 10, 0, 0)),
        # 3 far hand catches it; near foot plants and pushes off
        P((-5, -24, 18), (34, -4, -4), (0, 60), (35, 50), lean=22, bob=1, ball=("far", 1.5, 4.5, -0.6)),
        # 4 far hand dribbles it away, step through
        P((10, -30, 10), (30, -10, -4), (40, 90), (30, 55), lean=18, ball=("far", 1.5, 5.0, -1)),
        # 5 settled, dribbling with the far hand
        swap_sides(P((22, -14, 0), (-14, -34, 12), (30, 70), (40, 90), lean=16, ball=("near", 1.5, 4.5, 1))),
    ]


def crossover_down_frames():
    """Crossover from the far hand back to the near hand: the player cuts
    down the screen, toward the camera. The mirror image of crossover_up."""
    return [swap_sides(p) for p in crossover_up_frames()]


def shoot_frames():
    return [
        # 0 gather: ball at the chest, knees bent
        P((40, -12, 0), (30, -18, 0), (20, 140), (30, 120), lean=-12, ball=("near", 3.0, -1.5)),
        # 1 dip
        P((56, -18, 0), (48, -22, 0), (10, 130), (22, 115), lean=-18, ball=("near", 3.2, -1.5)),
        # 2 rise: legs extend, ball comes up in front of the face
        P((10, -4, 35), (0, -10, 40), (75, 165), (60, 150), lean=-4, head_dx=-2,
          ball=("near", 1.0, -4.5)),
        # 3 airborne, set point above the forehead
        P((20, -12, 25), (8, -20, 30), (88, 180), (80, 170), lean=2, lift=6, head_dx=-2,
          ball=("near", 0.5, -4.5)),
        # 4 release: arm extends up and out
        P((22, -14, 25), (10, -22, 30), (118, 148), (95, 150), lean=0, lift=8, head_dx=-1,
          ball=("near", 2.0, -4.0)),
        # 5 follow-through
        P((22, -14, 25), (10, -22, 30), (122, 140), (100, 130), lean=0, lift=8, head_dx=-2),
        # 6 hang / descend, wrist still flicked
        P((14, -8, 20), (4, -16, 25), (108, 112), (80, 100), lean=-2, lift=4, head_dx=-1),
        # 7 land
        P((48, -16, 0), (40, -22, 0), (60, 80), (30, 60), lean=-16),
    ]


def layup_frames():
    # one-handed layup, always with the near (camera-side) hand
    return [
        # 0 gather the ball at the hip mid-stride
        P((34, 12, -6), (-24, -48, 30), (20, 110), (25, 100), lean=16, ball=("near", 2.5, 0.0)),
        # 1 second step: far foot plants, ball to the chest
        P((-20, -60, 30), (36, 14, -6), (15, 140), (25, 125), lean=10, ball=("near", 3.0, -1.5)),
        # 2 take-off: near knee drives up, ball rising
        P((80, -5, 10), (-12, -18, 40), (95, 160), (80, 140), lean=4, ball=("near", 1.5, -4.0)),
        # 3 rising, ball hand extends toward the rim
        P((88, 5, 5), (-4, -24, 35), (122, 150), (70, 100), lean=0, lift=8, head_dx=-1,
          ball=("near", 1.5, -4.0)),
        # 4 release at the peak
        P((80, 0, 5), (0, -26, 30), (135, 150), (70, 100), lean=-2, lift=11, head_dx=-2,
          ball=("near", 2.0, -4.0)),
        # 5 follow-through
        P((50, -10, 10), (4, -24, 30), (138, 125), (60, 95), lean=0, lift=9, head_dx=-2),
        # 6 dropping
        P((20, -6, 15), (4, -14, 20), (100, 100), (50, 80), lean=2, lift=4),
        # 7 land
        P((48, -16, 0), (40, -22, 0), (50, 80), (30, 60), lean=16),
    ]


def steal_success_frames():
    """A steal that works: swipe, poke the ball loose, chase it down, scoop
    it up, chin it to the chest and push out on the dribble. The lunge
    drifts up to 4 art pixels forward and comes back by the last frame."""
    windup = (228, 205)
    return [
        # 0-2 the same wind-up and swipe as `steal`
        P((46, -8, 0), (-14, -40, 12), (45, 75), (35, 70), lean=26),
        P((50, -6, 0), (-18, -44, 14), windup, (20, 55), lean=22, arms_behind_head=True),
        P((60, 10, -4), (-30, -56, 22), (100, 96), (5, 40), lean=32, dx=2, smear=[windup, (150, 150)]),
        # 3 poke: the swipe gets a piece of it
        P((62, 14, -4), (-34, -60, 24), (70, 64), (-5, 30), lean=36, dx=3, smear=[(100, 96)],
          ball=("near", 4.0, 2.0, 1)),
        # 4 the ball squirts loose, out in front
        P((60, 12, -4), (-32, -58, 22), (48, 44), (10, 40), lean=34, dx=3, ball=("hip", 17, 11, 0.7)),
        # 5 he dives after it as it bounces
        P((70, 24, -8), (-36, -64, 30), (80, 70), (20, 60), lean=42, dx=4, bob=2, ball=("ground", 19, 0, 0.6)),
        # 6 scoops it up off the bounce
        P((68, 20, -6), (-30, -60, 26), (62, 40), (40, 50), lean=40, dx=4, bob=2, ball=("near", 1.5, 3.5, 1)),
        # 7-8 pulls it in with both hands and chins it: secured
        P((44, -10, 0), (-20, -40, 14), (20, 130), (30, 120), lean=12, dx=3, bob=1, ball=("between", 1.0, 1.5, 0.3)),
        P((40, -12, 0), (-16, -38, 12), (24, 140), (34, 128), lean=6, dx=2, ball=("between", 1.0, 0.5, 0.3)),
        # 9 pushes it out ahead...
        P((34, -10, 0), (-26, -52, 30), (40, 60), (-20, 60), lean=22, dx=1, bob=1, ball=("hip", 13, 8, 1)),
        # 10 ...and is off on the dribble (dribble_run frame 0)
        P(RUN_LEG[0], RUN_LEG[4], (32, 72), RUN_ARM[0], lean=16, ball=("near", 1.5, 4.5, 1)),
    ]


def stripped_frames():
    """The ball handler getting his pocket picked: the ball is knocked out of
    his hand, he reaches after it, then throws his arms out (hey!)."""
    return [
        dict(DRIBBLE_POSE),
        # 1 the poke: ball knocked away, his hand flung up, body jolted
        P((20, -12, 0), (-12, -32, 10), (75, 110), (40, 85), lean=4, bob=1, head_dx=-1, ball=("hip", 23, 1, 0.8)),
        # 2-3 reaches after it, one step, but it's gone
        P((40, 4, -6), (-22, -50, 26), (95, 98), (30, 70), lean=22),
        P((44, 10, -8), (-20, -48, 24), (88, 92), (40, 80), lean=24, bob=1),
        # 4-5 straightens up, arms out: what was that?
        P((14, -6, 0), (-8, -8, 4), (50, 150), (44, 140), lean=-2, shrug=1),
        P((12, -6, 0), (-8, -6, 4), (56, 158), (48, 148), lean=-4, shrug=1, head_dy=-1),
        dict(IDLE_POSE),
    ]


def pass_frames():
    # two-hand chest pass
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("near", 3.0, -1.5)),
        P((34, 8, -4), (-16, -36, 16), (5, 135), (15, 120), lean=14, ball=("near", 3.0, -1.5)),
        P((36, 10, -4), (-18, -40, 18), (60, 100), (55, 95), lean=18, ball=("near", 3.0, 0.0)),
        P((36, 10, -4), (-18, -40, 18), (85, 92), (80, 88), lean=20),
        P((34, 8, -4), (-16, -38, 16), (80, 70), (75, 65), lean=16),
        P((22, -4, 0), (-10, -24, 8), (30, 70), (20, 60), lean=10),
    ]


def steal_frames():
    windup = (228, 205)
    return [
        # 0 ready: low stance, hands out
        P((46, -8, 0), (-14, -40, 12), (45, 75), (35, 70), lean=26),
        # 1 wind-up: near hand cocked up behind the head
        P((50, -6, 0), (-18, -44, 14), windup, (20, 55), lean=22, arms_behind_head=True),
        # 2 lunge forward, swipe comes through at shoulder height
        P((60, 10, -4), (-30, -56, 22), (100, 96), (5, 40), lean=32, dx=2, smear=[windup, (150, 150)]),
        # 3 swipe through the ball, arm fully extended
        P((62, 14, -4), (-34, -60, 24), (62, 58), (-5, 30), lean=36, dx=3, smear=[(100, 96)]),
        # 4 follow-through low
        P((60, 12, -4), (-32, -58, 22), (28, 30), (0, 35), lean=34, dx=3, smear=[(62, 58)]),
        # 5 recover back to the stance
        P((48, -6, 0), (-18, -42, 12), (40, 70), (30, 65), lean=28, dx=1),
    ]


def block_frames():
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((64, -18, 0), (58, -22, 0), (-30, 10), (-36, 6), lean=26),                      # load
        P((6, -2, 45), (-4, -8, 50), (95, 120), (88, 112), lean=6),                        # explode up
        P((14, -10, 35), (2, -18, 40), (158, 162), (196, 194), lean=2, lift=8, **up),      # rising
        P((22, -8, 30), (8, -16, 35), (160, 164), (198, 196), lean=0, lift=11, **up),      # peak
        P((16, -6, 20), (4, -14, 25), (155, 160), (194, 192), lean=2, lift=6, **up),       # coming down
        P((58, -18, 0), (50, -24, 0), (60, 90), (40, 70), lean=22),                        # land
    ]


def rebound_frames():
    up = dict(arms_behind_head=True, reach=1.2, shrug=2)
    return [
        P((62, -20, 0), (56, -24, 0), (-40, 10), (-46, 6), lean=26),                       # crouch
        P((6, -2, 45), (-4, -8, 50), (100, 125), (95, 120), lean=8),                       # take-off
        P((20, -20, 30), (8, -30, 35), (150, 160), (170, 175), lean=4, lift=7, **up),      # reaching
        P((50, -30, 20), (36, -40, 25), (155, 165), (165, 172), lean=2, lift=9,
          ball=("between", 0.0, -3.0), **up),                                              # catch
        P((30, -20, 15), (18, -26, 20), (60, 150), (50, 140), lean=6, lift=5,
          ball=("near", 3.0, -1.5)),                                                        # pull it down
        P((58, -18, 0), (50, -24, 0), (40, 140), (35, 130), lean=22, ball=("near", 3.0, -1.5)),  # land
    ]


def dunk_basic_frames():
    """One-hander off one foot: knee drive, a quarter turn to the camera so the
    slamming arm reads, drifting through to the rim (dunk 4)."""
    up = dict(arms_behind_head=True, reach=1.25, shrug=2)
    return [
        P((34, 12, -6), (-24, -48, 30), (20, 110), (25, 100), lean=16, ball=("near", 2.5, 0.0)),        # 0 gather
        P((-20, -60, 30), (36, 14, -6), (15, 140), (25, 125), lean=10, dx=1, ball=("near", 3.0, -1.5)),  # 1 plant
        P((88, -5, 10), (-16, -40, 40), (110, 165), (60, 100), lean=2, lift=4, dx=2, turn=-15,
          ball=("near", 1.0, -4.5), fx_burst=1),  # 2 knee drive
        P((96, 10, 5), (-10, -50, 35), (178, 188), (50, 80), lean=-4, lift=13, dx=3, turn=-30,
          ball=("near", 0.0, -5.0), **up, fx_burst=1),  # 3 cocked high
        P((74, 0, 5), (-4, -40, 30), (138, 112), (45, 75), lean=8, lift=15, dx=4, turn=-25, head_dx=-1,
          ball=("near", 3.0, -1.0), fx_flash=1),  # 4 flush
        P((40, -10, 10), (0, -30, 25), (168, 160), (40, 70), lean=4, lift=11, dx=4, turn=-15),          # 5 hand on the rim
        P((20, -6, 15), (4, -14, 20), (60, 60), (45, 70), lean=4, lift=4, dx=4, turn=-5),
        P((48, -16, 0), (40, -22, 0), (40, 70), (30, 60), lean=16, dx=4),                               # 7 land
    ]


def dunk_athletic_frames():
    """Superman: takes off from further out and flies forward, body laid out
    with the heels kicked up behind, ball stretched out in both hands (dunk 5)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((64, -18, 0), (58, -22, 0), (-10, 60), (-15, 55), lean=28, ball=("between", 1.5, 1.0)),
        P((10, -20, 45), (-6, -30, 50), (120, 150), (115, 145), lean=14, lift=4, dx=2,
          ball=("between", 2.0, -3.0), fx_burst=1),  # 2 explode forward
        P((10, -90, 30), (-6, -100, 35), (150, 160), (146, 156), lean=30, lift=12, dx=5,
          ball=("between", 4.0, -3.5), **up, fx_burst=1),  # 3 laid out, flying
        P((0, -110, 30), (-14, -118, 35), (140, 150), (136, 146), lean=38, lift=15, dx=7,
          ball=("between", 5.0, -3.0), **up, fx_burst=1),  # 4 fully stretched
        P((30, -80, 25), (16, -90, 30), (120, 100), (116, 96), lean=26, lift=14, dx=8, head_dx=-1,
          ball=("between", 4.0, -1.0), fx_flash=1),  # 5 slam
        P((18, -6, 15), (4, -14, 20), (80, 70), (70, 60), lean=8, lift=6, dx=9),
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=22, dx=9),                                # 7 land
    ]


def dunk_hang_frames():
    """Big-man dunk: powers it down, then hangs on the rim and swings round to
    face the crowd before dropping (dunk 4, hang 5-6)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((30, 8, -4), (-18, -40, 20), (15, 140), (25, 125), lean=12, ball=("near", 3.0, -1.5)),
        P((60, -16, 0), (54, -20, 0), (10, 130), (20, 120), lean=22, ball=("near", 3.0, -1.5)),
        P((8, -4, 40), (-2, -10, 45), (130, 160), (125, 155), lean=6, lift=3, ball=("between", 1.0, -3.0), fx_burst=1),
        P((24, -16, 25), (12, -24, 30), (164, 172), (180, 180), lean=2, lift=10,
          ball=("between", 0.0, -3.5), **up, fx_burst=1),
        P((20, -10, 20), (8, -18, 25), (150, 160), (160, 165), lean=4, lift=12,
          ball=("between", 1.5, -2.0), **up, fx_flash=1),  # 4 slam
        P((70, 40, 10), (60, 30, 15), (172, 180), (186, 184), lean=-10, lift=12, turn=-45, **up),        # 5 legs up, swinging round
        P((40, 10, 10), (-10, -30, 25), (172, 180), (186, 184), lean=-2, lift=12, turn=-80, **up),       # 6 facing the crowd
        P((58, -18, 0), (50, -24, 0), (60, 90), (40, 70), lean=22, turn=-30),                            # 7 drop and land
    ]


# Setting a screen (pick): wide base, knees bent, arms crossed over the chest
SCREEN_ARMS = dict(near_arm=(62, 262), far_arm=(72, 272))
SCREEN_LEGS = dict(near_leg=(34, 2, -4), far_leg=(-30, -14, 8))


def screen_set_frames():
    return [
        P((30, -10, 0), (-20, -44, 25), (-10, 60), (20, 100), lean=12),                 # last step in
        P((30, -8, 0), (-22, -24, 12), (10, 120), (20, 140), lean=10, bob=1),           # plant
        P(**SCREEN_LEGS, near_arm=(50, 200), far_arm=(58, 215), lean=7, bob=1),        # arms come in
        P(**SCREEN_LEGS, **SCREEN_ARMS, lean=5, bob=2),                                 # set
    ]


def screen_hold_frames():
    # braced and still; just a small breath so it doesn't look frozen
    return [P(**SCREEN_LEGS, **SCREEN_ARMS, lean=l, bob=b) for l, b in ((5, 2), (5, 2), (6, 3), (6, 3))]


def screen_contact_frames():
    # the defender runs into him: absorb it, then back to the set stance
    return [
        P(**SCREEN_LEGS, **SCREEN_ARMS, lean=5, bob=2),
        P((30, 0, -4), (-26, -12, 8), near_arm=(56, 256), far_arm=(66, 266), lean=-5, bob=3, dx=-1),  # hit
        P((32, 1, -4), (-28, -13, 8), near_arm=(59, 259), far_arm=(69, 269), lean=0, bob=3),
        P(**SCREEN_LEGS, **SCREEN_ARMS, lean=5, bob=2),
    ]


# ---------------------------------------------------------------- walking
WALK_LEG = [(24, 16, -8), (12, 6, 0), (0, -4, 4), (-12, -14, 10),
            (-20, -30, 20), (-6, -34, 18), (12, -18, 6), (24, 6, -6)]
WALK_ARM = [(-18, -6), (-10, 4), (0, 14), (10, 26), (18, 34), (10, 26), (0, 14), (-10, 4)]


def walk_keys(lean=6):
    return [P(WALK_LEG[i], WALK_LEG[(i + 4) % 8], WALK_ARM[(i + 4) % 8], WALK_ARM[i], lean=lean)
            for i in range(8)]


def walk_frames():
    return resample(walk_keys(), RUN_FRAMES)


def _walk_dribble(far):
    # 3 bounces per 12-frame walk cycle (one every 0.35 s at 11.43 fps)
    legs = resample(walk_keys(lean=12), RUN_FRAMES)
    arm = [(32, 72), (30, 45), (30, 38), (32, 60)] * 3
    ball = [("near", 1.5, 4.5, 1), ("hip", 12, 8, 1), ("ground", 12, 0, 1), ("hip", 12, 8, 1)] * 3
    out = []
    for i, p in enumerate(legs):
        p = dict(p)
        p["near_arm"] = arm[i]
        p["far_arm"] = (35, 80)
        p["ball"] = ball[i]
        out.append(swap_sides(p, legs=False) if far else p)
    return out


def walk_dribble_frames():
    return _walk_dribble(False)


def walk_dribble_far_frames():
    return _walk_dribble(True)


def backpedal_frames():
    # moving backward while still facing forward (defender giving ground)
    keys = [P(WALK_LEG[i], WALK_LEG[(i + 4) % 8], (40, 80), (30, 70), lean=10)
            for i in reversed(range(8))]
    return keys


# ---------------------------------------------------------------- idles
def idle_hips_frames():
    # hands on hips, waiting
    arms = dict(near_arm=(-35, 70), far_arm=(-30, 75))
    return [P((10, -4, 0), (-10, -4, 0), **arms, lean=l, bob=b) for l, b in ((2, 0), (2, 0), (3, 1), (3, 1))]


def idle_knees_frames():
    # bent over, hands on knees, catching his breath
    return [P((34, -6, 0), (22, -14, 0), (0, 10), (4, 12), lean=l, bob=b)
            for l, b in ((38, 1), (40, 2), (40, 2), (38, 1))]


# ---------------------------------------------------------------- defense
D_LEGS_WIDE = dict(near_leg=(32, -10, 0), far_leg=(-28, -30, 10))
D_ARMS = dict(near_arm=(50, 70), far_arm=(162, 176), reach=1.2)   # low hand at the ball, high hand up


def defense_stance_frames():
    return [P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=b) for b in (2, 2, 3, 3)]


def defense_slide_frames():
    # shuffle: feet together, then wide again (two shuffles per loop)
    legs = [((32, -10, 0), (-28, -30, 10)), ((22, -12, 0), (-18, -26, 8)), ((10, -10, 0), (-6, -18, 4)),
            ((22, -12, 0), (-18, -26, 8))] * 2
    return [P(n, f, **D_ARMS, lean=18, bob=(2 if i % 2 == 0 else 3)) for i, (n, f) in enumerate(legs)]


def defense_hands_up_frames():
    up = dict(arms_behind_head=True, reach=1.2, shrug=2)
    return [P(**D_LEGS_WIDE, near_arm=(165, 172), far_arm=(190, 186), lean=6, bob=b, **up) for b in (1, 1, 2, 2)]


# ---------------------------------------------------------------- more finishes
def layup_finger_roll_frames():
    frames = layup_frames()
    frames[3] = P((88, 5, 5), (-4, -24, 35), (100, 120), (70, 100), lean=0, lift=8, ball=("near", 2.0, -2.5))
    frames[4] = P((80, 0, 5), (0, -26, 30), (118, 125), (70, 100), lean=-2, lift=11, head_dx=-1,
                  ball=("near", 2.5, -3.0))                                 # palm up, rolls it off
    frames[5] = P((50, -10, 10), (4, -24, 30), (125, 150), (60, 95), lean=0, lift=9, head_dx=-1)
    return frames


def layup_euro_frames():
    return [
        P((34, 12, -6), (-24, -48, 30), (20, 110), (25, 100), lean=16, ball=("near", 2.5, 0.0, 1)),     # gather
        P((44, 20, -8), (-30, -56, 34), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5, 0.6)),  # step one way
        P((-26, -50, 30), (52, 24, -10), (40, 120), (10, 130), lean=22, bob=1,
          ball=("far", 3.0, -1.0, -0.6)),                                                          # long step back across
        P((80, -5, 10), (-12, -18, 40), (95, 160), (80, 140), lean=4, ball=("near", 1.5, -4.0, 0.3)),  # take-off
        P((88, 5, 5), (-4, -24, 35), (122, 150), (70, 100), lean=0, lift=8, head_dx=-1,
          ball=("near", 1.5, -4.0, 0.5)),
        P((80, 0, 5), (0, -26, 30), (135, 150), (70, 100), lean=-2, lift=11, head_dx=-2,
          ball=("near", 2.0, -4.0, 0.5)),                                                          # release
        P((20, -6, 15), (4, -14, 20), (100, 100), (50, 80), lean=2, lift=4),
        P((48, -16, 0), (40, -22, 0), (50, 80), (30, 60), lean=16),
    ]


def dunk_windmill_frames():
    """Windmill: opens up to the camera so the whole arm circle reads, legs
    split, the ball swung down past the knees, round and over the top (dunk 6)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((64, -18, 0), (58, -22, 0), (10, 60), (-15, 55), lean=26, ball=("near", 2.0, 2.0)),
        P((30, -2, 45), (-20, -40, 50), (60, 20), (120, 140), lean=6, lift=4, dx=1, turn=-20,
          ball=("near", 3.0, 1.0), fx_burst=1),  # 2 up, ball forward and down
        P((70, -10, 20), (-30, -70, 25), (-10, 10), (150, 160), lean=4, lift=11, dx=2, turn=-40,
          ball=("near", 1.0, 3.5)),                                                                       # 3 past the knees
        P((80, -20, 20), (-30, -80, 25), (-70, -50), (150, 160), lean=0, lift=15, dx=3, turn=-45,
          ball=("near", -2.5, 1.0)),                                                                      # 4 round the back
        P((70, -30, 20), (-20, -80, 25), (240, 225), (160, 170), lean=-4, lift=17, dx=4, turn=-40,
          ball=("near", -1.5, -2.5, 0.2), **up),                                                          # 5 over the top
        P((50, -40, 25), (10, -60, 30), (128, 106), (100, 110), lean=10, lift=15, dx=5, turn=-25, head_dx=-1,
          ball=("near", 3.0, -1.0), fx_flash=1),  # 6 slam
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20, dx=5, turn=-10),                      # 7 land
    ]


def dunk_tomahawk_frames():
    """Tomahawk: rises with the ball cocked way back, arched like a bow with
    the knees folded up behind, then lunges forward into the slam (dunk 5)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((64, -18, 0), (58, -22, 0), (10, 130), (20, 120), lean=26, ball=("near", 3.0, -1.5)),
        P((6, -2, 45), (-4, -8, 50), (150, 170), (145, 165), lean=6, lift=3, turn=15,
          ball=("between", 0.0, -3.0), **up, fx_burst=1),
        P((30, -100, 20), (18, -110, 25), (225, 210), (232, 215), lean=-20, lift=13, dx=1, turn=25,
          ball=("between", -3.0, -1.5, 0), **up, fx_burst=1),  # 3 arched, cocked way back
        P((20, -120, 20), (8, -128, 25), (235, 220), (240, 225), lean=-26, lift=17, dx=2, turn=20,
          ball=("between", -3.5, -1.0, 0), **up),                                                         # 4 peak
        P((70, -30, 25), (60, -40, 30), (128, 106), (122, 100), lean=18, lift=15, dx=4, head_dx=-1,
          ball=("between", 2.5, -1.0), fx_flash=1),  # 5 the chop
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=22, dx=4),                                # 6 land
    ]


# ---------------------------------------------------------------- more dribble moves
def behind_back_up_frames():
    """Near hand to far hand around the back: cuts up the screen, like crossover_up."""
    return [
        dict(DRIBBLE_POSE),
        P((26, -12, 0), (-18, -38, 14), (-30, 20), (40, 90), lean=16, bob=1, ball=("hip", -7, 5, 0.3)),   # swing it back
        P((28, -12, 0), (-20, -40, 15), (-40, 0), (20, 60), lean=18, bob=1, ball=("hip", -5, 10, -0.4)),  # behind the back
        P((28, -12, 0), (-20, -40, 15), (-10, 40), (30, 45), lean=18, bob=1, ball=("ground", 5, 0, -0.7)),
        P((24, -14, 0), (-16, -36, 12), (35, 80), (30, 55), lean=16, ball=("far", 1.5, 5.0, -1)),        # far hand has it
        swap_sides(dict(DRIBBLE_POSE)),
    ]


def behind_back_down_frames():
    return [swap_sides(p) for p in behind_back_up_frames()]


def between_legs_up_frames():
    """Near hand to far hand through the legs (wide stance)."""
    wide = dict(near_leg=(32, -6, 0), far_leg=(-26, -28, 10))
    return [
        dict(DRIBBLE_POSE),
        P(**wide, near_arm=(30, 40), far_arm=(40, 85), lean=20, bob=2, ball=("hip", 5, 10, 0.5)),       # push down
        P(**wide, near_arm=(20, 30), far_arm=(25, 50), lean=22, bob=2, ball=("ground", 1, 0, 0)),       # between the feet
        P(**wide, near_arm=(35, 75), far_arm=(15, 40), lean=20, bob=2, ball=("far", 1.0, 4.5, -0.7)),   # far hand catches
        P((24, -14, 0), (-16, -36, 12), (40, 90), (30, 55), lean=16, ball=("far", 1.5, 5.0, -1)),
        swap_sides(dict(DRIBBLE_POSE)),
    ]


def between_legs_down_frames():
    return [swap_sides(p) for p in between_legs_up_frames()]


# ---------------------------------------------------------------- crossover variety
# Every crossover is drawn as the `_up` version (near hand -> far hand, cut up
# the screen); `_down` is its mirror image, the same way as crossover_down.
FAR_DRIBBLE_POSE = swap_sides(DRIBBLE_POSE)


def crossover_quick_up_frames():
    """Snap cross: tight and low, the ball barely leaves the feet, no big
    step. Fast and compact, for small guards in traffic."""
    return [
        dict(DRIBBLE_POSE),
        # 1 snap it down hard, already moving across
        P((28, -18, 0), (-18, -40, 14), (36, 28), (38, 70), lean=20, bob=1, ball=("hip", 7, 10, 0.3)),
        # 2 one short bounce right under the body
        P((28, -18, 0), (-18, -40, 14), (20, 34), (36, 44), lean=21, bob=1, ball=("ground", 6, 0, -0.2)),
        # 3 far hand has it, small push off the near foot
        P((14, -24, 10), (24, -12, -2), (24, 62), (36, 58), lean=19, bob=1, ball=("far", 1.5, 4.5, -0.8)),
        dict(FAR_DRIBBLE_POSE),
    ]


def crossover_quick_down_frames():
    return [swap_sides(p) for p in crossover_quick_up_frames()]


def crossover_wide_up_frames():
    """Killer cross: jab hard to the near side with the ball held out wide,
    then sweep it low and far across the front and lunge the other way."""
    return [
        dict(DRIBBLE_POSE),
        # 1 jab step: near foot out, ball pulled wide on the near side
        P((40, -8, -6), (-20, -40, 15), (52, 82), (40, 90), lean=22, bob=1, ball=("near", 1.5, 4.5, 1)),
        # 2 sweep it down, still wide
        P((40, -14, -4), (-22, -44, 16), (46, 36), (44, 70), lean=26, bob=2, ball=("hip", 14, 10, 0.7)),
        # 3 bounce way out in front, wide base
        P((34, -20, 0), (-24, -46, 16), (26, 30), (50, 46), lean=28, bob=2, ball=("ground", 14, 0, 0)),
        # 4 far hand scoops it, near foot plants to push off
        P((-10, -26, 18), (36, -6, -4), (6, 50), (46, 50), lean=26, bob=1, ball=("far", 1.5, 4.5, -0.8)),
        # 5 explode out of it, long first step
        P((12, -34, 12), (34, -12, -4), (40, 90), (40, 82), lean=22, ball=("far", 1.5, 5.0, -1)),
        dict(FAR_DRIBBLE_POSE),
    ]


def crossover_wide_down_frames():
    return [swap_sides(p) for p in crossover_wide_up_frames()]


def crossover_double_up_frames():
    """Double cross: near -> far -> near, then back to the far hand for real
    and cut. The first two switches stay square to sell them."""
    return [
        dict(DRIBBLE_POSE),
        # 1-2 first cross: push down, bounce in front
        P((28, -18, 0), (-18, -40, 14), (40, 38), (36, 74), lean=20, bob=1, ball=("hip", 10, 9, 0.5)),
        P((28, -18, 0), (-18, -40, 14), (22, 40), (36, 56), lean=21, bob=1, ball=("ground", 9, 0, 0)),
        # 3 far hand catches, stays square
        P((26, -16, 0), (-16, -38, 13), (16, 50), (36, 62), lean=20, bob=1, ball=("far", 1.5, 4.5, -0.7)),
        # 4-5 second cross: far hand pushes it straight back
        P((26, -18, 0), (-18, -40, 14), (24, 54), (40, 38), lean=22, bob=1, ball=("hip", 10, 9, -0.4)),
        P((28, -18, 0), (-18, -40, 14), (34, 48), (22, 40), lean=22, bob=1, ball=("ground", 9, 0, 0)),
        # 6 near hand has it again, for one touch
        P((28, -18, 0), (-18, -40, 14), (36, 50), (30, 56), lean=22, bob=1, ball=("near", 1.5, 4.5, 0.7)),
        # 7 third cross: snap it right back across
        P((30, -20, 0), (-22, -44, 15), (22, 36), (36, 50), lean=24, bob=1, ball=("ground", 9, 0, -0.1)),
        # 8 far hand catches, plant and push off (like crossover_up frame 3)
        P((-5, -24, 18), (34, -4, -4), (0, 60), (35, 50), lean=22, bob=1, ball=("far", 1.5, 4.5, -0.6)),
        P((10, -30, 10), (30, -10, -4), (40, 90), (30, 55), lean=18, ball=("far", 1.5, 5.0, -1)),
        dict(FAR_DRIBBLE_POSE),
    ]


def crossover_double_down_frames():
    return [swap_sides(p) for p in crossover_double_up_frames()]


def crossover_hesi_up_frames():
    """Hesi cross: rise up to sell the stop, then drop and cross."""
    return [
        dict(DRIBBLE_POSE),
        # 1-2 rise up tall and sell it (as in hesitation)
        P((10, -4, 0), (-8, -12, 6), (30, 60), (35, 70), lean=4, ball=("near", 1.5, 3.5, 1)),
        P((8, -4, 0), (-8, -10, 6), (32, 55), (35, 70), lean=2, head_dy=-1, ball=("hip", 12, 7, 1)),
        # 3 drop low, push it across
        P((32, -20, 0), (-22, -46, 16), (42, 38), (35, 75), lean=24, bob=1, ball=("hip", 11, 9, 0.5)),
        # 4 bounce in front
        P((32, -20, 0), (-22, -46, 16), (22, 40), (38, 55), lean=25, bob=1, ball=("ground", 10, 0, 0)),
        # 5 far hand catches, plant and go
        P((-5, -24, 18), (34, -4, -4), (0, 60), (35, 50), lean=23, bob=1, ball=("far", 1.5, 4.5, -0.6)),
        P((10, -30, 10), (30, -10, -4), (40, 90), (30, 55), lean=19, ball=("far", 1.5, 5.0, -1)),
        dict(FAR_DRIBBLE_POSE),
    ]


def crossover_hesi_down_frames():
    return [swap_sides(p) for p in crossover_hesi_up_frames()]


def inside_out_frames():
    """Inside-out: fake the crossover (the hand rolls the ball in toward the
    middle, shoulders dip the other way), then pull it back out and burst
    with the same hand."""
    return [
        dict(DRIBBLE_POSE),
        # 1 shoulders dip, far foot jabs as if crossing
        P((22, -16, 0), (8, -30, 8), (26, 46), (36, 72), lean=22, bob=1, ball=("near", 0.5, 4.0, 0.4)),
        # 2 ball rolled in toward the middle: the fake
        P((24, -18, 0), (10, -32, 8), (36, 40), (38, 64), lean=24, bob=1, ball=("hip", 9, 8, 0.1)),
        # 3 hand wraps back over it and pushes it out
        P((28, -16, 0), (-10, -36, 14), (44, 58), (34, 70), lean=22, bob=1, ball=("hip", 13, 7, 0.9)),
        # 4 burst (as in hesitation)
        P((34, -10, 0), (-26, -52, 30), (30, 40), (-20, 60), lean=26, bob=1, ball=("ground", 13, 0, 1)),
        P(RUN_LEG[0], RUN_LEG[4], (32, 72), RUN_ARM[0], lean=16, ball=("near", 1.5, 4.5, 1)),     # into dribble_run
    ]


def inside_out_far_frames():
    return [swap_sides(p, legs=False) for p in inside_out_frames()]


def hesitation_frames():
    """Hesi: rise up tall to sell the stop, then burst forward (same hand)."""
    return [
        dict(DRIBBLE_POSE),
        P((10, -4, 0), (-8, -12, 6), (30, 60), (35, 70), lean=4, ball=("near", 1.5, 3.5, 1)),            # rise up
        P((8, -4, 0), (-8, -10, 6), (32, 55), (35, 70), lean=2, head_dy=-1, ball=("hip", 12, 7, 1)),     # sell it
        P((34, -10, 0), (-26, -52, 30), (30, 40), (-20, 60), lean=26, bob=1, ball=("ground", 13, 0, 1)),  # burst
        P((40, 4, -6), (-30, -60, 34), (32, 60), (-26, 52), lean=22, ball=("hip", 13, 8, 1)),
        P(RUN_LEG[0], RUN_LEG[4], (32, 72), RUN_ARM[0], lean=16, ball=("near", 1.5, 4.5, 1)),         # into dribble_run
    ]


def hesitation_far_frames():
    return [swap_sides(p, legs=False) for p in hesitation_frames()]


def shoot_pullup_frames(base=None):
    """Jumper off the move toward the basket: brake from a run, rise, drift forward."""
    base = base or shoot_frames()
    frames = [
        P(RUN_LEG[7], RUN_LEG[3], (20, 140), (30, 120), lean=14, ball=("near", 3.0, -1.5)),   # gather on the run
        P((50, -16, 0), (40, -22, 0), (10, 130), (22, 115), lean=2, bob=1, dx=1,
          ball=("near", 3.2, -1.5)),                                                        # hop-stop, braking
    ]
    frames[0]["near_arm"], frames[0]["far_arm"] = base[0]["near_arm"], base[0]["far_arm"]
    frames[0]["ball"] = base[0].get("ball")
    frames[1]["near_arm"], frames[1]["far_arm"] = base[1]["near_arm"], base[1]["far_arm"]
    frames[1]["ball"] = base[1].get("ball")
    for i, p in enumerate(base[2:]):
        p = dict(p)
        p["dx"] = 2 + min(i, 3)                                                              # momentum carries forward
        p["lean"] = p.get("lean", 8) + 3
        frames.append(p)
    return frames


def shoot_fade_frames(base=None):
    """Fadeaway: rise leaning back, drifting away from the basket."""
    base = base or shoot_frames()
    frames = [dict(base[0]), dict(base[1])]
    for i, (p, lean, dx) in enumerate(zip(base[2:], (-6, -12, -16, -14, -8, -2), (-1, -2, -3, -4, -5, -5))):
        p = dict(p)
        p["lean"] = lean
        p["dx"] = dx
        if i == 4:                                   # legs reach forward to land going backward
            p["near_leg"], p["far_leg"] = (24, 10, 10), (14, 2, 15)
        frames.append(p)
    return frames


# ---------------------------------------------------------------- run styles
def _run_style(lean, stride, shin_bias, knee_drive, arm_swing, arm_bend, bob):
    """A run cycle in the same 12-frame rhythm as `run`, so styles can swap
    without breaking the stride."""
    keys = []
    for i in range(8):
        def leg(k):
            th, sh, fr = RUN_LEG[k]
            th = th * stride + (knee_drive if k in (6, 7) else 0)
            return (th, sh * stride + shin_bias, fr)

        def arm(k):
            up, fo = RUN_ARM[k]
            return (up * arm_swing, up * arm_swing + arm_bend)
        keys.append(P(leg(i), leg((i + 4) % 8), arm((i + 4) % 8), arm(i), lean=lean, bob=bob[i]))
    return resample(keys, RUN_FRAMES)


def run_upright_frames():
    # tall, smooth, long strides
    return _run_style(lean=4, stride=1.2, shin_bias=6, knee_drive=0, arm_swing=1.35, arm_bend=60,
                      bob=[0, 0, 0, -1, -1, 0, 0, -1])


def run_power_frames():
    # heavy, forward-leaning, short choppy strides (big men)
    return _run_style(lean=23, stride=0.75, shin_bias=-14, knee_drive=0, arm_swing=0.8, arm_bend=100,
                      bob=[0, 2, 1, 0, 0, 2, 1, 0])


def run_bounce_frames():
    # springy guard run with a high knee drive
    return _run_style(lean=10, stride=1.0, shin_bias=-6, knee_drive=26, arm_swing=1.2, arm_bend=85,
                      bob=[0, 1, -1, -2, -1, 1, -1, -3])


# ---------------------------------------------------------------- guarding
def guard_on_ball_frames():
    """Pressure defense on the ball handler: low, active hands, chopping feet."""
    near = [(50, 70), (62, 84), (44, 58), (60, 80), (48, 66), (58, 78)]
    far = [(162, 176), (156, 170), (164, 178), (158, 172), (162, 176), (156, 170)]
    legs = [((32, -10, 0), (-28, -30, 10)), ((32, -10, 6), (-28, -30, 10)), ((32, -10, 0), (-28, -30, 16))] * 2
    return [P(legs[i][0], legs[i][1], near[i], far[i], lean=20, reach=1.2, bob=(2 if i % 2 else 3))
            for i in range(6)]


# ---------------------------------------------------------------- extras
def celebrate_frames():
    # fist pumps after a big play
    return [
        dict(IDLE_POSE),
        P((20, -8, 0), (-10, -16, 5), (30, 60), (10, 40), lean=10, bob=1),
        P((6, -2, 20), (-4, -6, 25), (120, 165), (20, 50), lean=0, lift=3),        # pump up
        P((20, -8, 0), (-10, -16, 5), (40, 100), (20, 45), lean=8, bob=1),         # pull down
        P((6, -2, 20), (-4, -6, 25), (122, 168), (25, 55), lean=-2, lift=3),
        P((20, -8, 0), (-10, -16, 5), (40, 100), (20, 45), lean=8, bob=1),
        P((10, -4, 0), (-6, -4, 0), (30, 70), (-10, 25), lean=4),
        dict(IDLE_POSE),
    ]


def point_up_frames():
    # points up and out toward the crowd / sky, arm in front of the face
    return [
        dict(IDLE_POSE),
        P((8, -4, 0), (-6, -2, 0), (100, 140), (-10, 20), lean=0),
        P((8, -4, 0), (-6, -2, 0), (148, 162), (-12, 18), lean=-4, head_dy=-1),
        P((8, -4, 0), (-6, -2, 0), (150, 164), (-12, 18), lean=-5, head_dy=-1),
        P((8, -4, 0), (-6, -2, 0), (100, 140), (-10, 20), lean=-1),
        dict(IDLE_POSE),
    ]


def frustrated_frames():
    # hands on top of the head
    return [
        dict(IDLE_POSE),
        P((8, -4, 0), (-6, -2, 0), (140, 225), (150, 230), lean=-2),
        P((8, -4, 0), (-6, -2, 0), (145, 238), (155, 242), lean=-4, head_dx=-1),
        P((8, -4, 0), (-6, -2, 0), (145, 238), (155, 242), lean=-4),
        P((8, -4, 0), (-6, -2, 0), (140, 225), (150, 230), lean=-2),
        dict(IDLE_POSE),
    ]



# ---------------------------------------------------------------- post moves
# Post-ups are drawn with the player's back to the basket: the art faces
# right and the basket is behind him (to the left). Play them facing away
# from the basket. Moves with events.flipAt turn him around to face it.
POST_LEGS = dict(near_leg=(30, -8, 0), far_leg=(-24, -34, 12))
POST_BAR = (-58, -40)             # far arm: arm bar back into the defender
CHIN = dict(near_arm=(38, 150), far_arm=(48, 140))   # ball chinned at the chest


def post_up_frames():
    """Backing down: low and wide, pounding a low dribble on the near side,
    arm bar back, and a bump step into the defender every other bounce."""
    arm = [(22, 40), (18, 22), (20, 20), (22, 34), (22, 40), (18, 22), (20, 20), (22, 34)]
    ball = [("near", 1.0, 4.5, 1), ("hip", 9, 9, 1), ("ground", 8, 0, 1), ("hip", 9, 9, 1)] * 2
    legs = [((30, -8, 0), (-24, -34, 12)), ((30, -8, 0), (-30, -44, 18)),     # far foot slides back
            ((26, -10, 0), (-32, -40, 14)), ((26, -10, 0), (-28, -36, 12)),   # bump
            ((30, -8, 0), (-24, -34, 12)), ((18, -26, 8), (-24, -34, 12)),    # near foot gathers
            ((22, -14, 0), (-24, -34, 12)), ((28, -8, 0), (-24, -34, 12))]
    bar = [POST_BAR, POST_BAR, (-66, -50), (-62, -46)] * 2
    dx = [0, 0, -1, -1, 0, 0, 0, 0]
    bob = [2, 2, 3, 3, 2, 2, 2, 2]
    return [P(legs[i][0], legs[i][1], arm[i], bar[i], lean=14 + (2 if dx[i] else 0), bob=bob[i], dx=dx[i],
              ball=ball[i]) for i in range(8)]


def post_hook_frames():
    """Hook shot over the shoulder: step back toward the basket with the far
    foot, drive the near knee, sweep the near arm up and over the head."""
    return [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 gather
        P((34, -4, 0), (-36, -40, 10), (40, 130), (-20, 20), lean=2, bob=1, dx=-2,
          ball=("near", 2.5, -2.0)),                                                             # 1 step back
        P((70, -10, 10), (-12, -22, 35), (120, 170), (-50, -30), lean=-6, dx=-3, lift=3,
          ball=("near", 1.0, -4.0)),                                                             # 2 take-off
        P((84, 0, 10), (-6, -24, 35), (172, 190), (-70, -50), lean=-12, dx=-4, lift=8,
          ball=("near", 0.0, -4.5), arms_behind_head=True),                                                             # 3 rising, arm up
        P((80, -4, 10), (-4, -24, 35), (204, 214), (-72, -52), lean=-16, dx=-4, lift=10,
          ball=("near", -2.0, -4.0)),                                                            # 4 release over the head
        P((60, -12, 10), (-4, -20, 30), (214, 236), (-60, -40), lean=-14, dx=-4, lift=9),       # 5 wrist flick
        P((30, -10, 15), (0, -14, 20), (176, 200), (-30, -10), lean=-6, dx=-4, lift=4,
          arms_behind_head=True),         # 6 dropping
        P((34, -10, 0), (-20, -26, 8), (40, 80), (10, 40), lean=8, dx=-4),                       # 7 land
    ]


def post_fadeaway_frames():
    """Turnaround fadeaway ("the fader"): chin the ball, pivot to face the
    basket (flipAt), then rise leaning well back and drifting away."""
    square = dict(near_leg=(6, -6, 0), far_leg=(2, -8, 0), near_arm=(44, 132), far_arm=(40, 128))
    base = shoot_frames()
    frames = [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 chin it
        P((24, -10, 0), (-14, -28, 10), (40, 145), (46, 136), lean=8, bob=2, dx=-1,
          ball=("near", 2.5, -1.5)),                                                             # 1 start the pivot
        P(**square, lean=-1, bob=2, dx=-1, ball=("between", 0.0, -1.5, 0)),                     # 2 square (back to basket)
        P(**square, lean=1, bob=2, dx=1, ball=("between", 0.0, -1.5, 0)),                       # 3 square (facing it)
        dict(base[1], dx=0),                                                                     # 4 dip
    ]
    for i, (lean, dx) in enumerate(zip((-10, -18, -24, -20, -10, -2), (-1, -2, -3, -4, -5, -5))):
        p = dict(base[2 + i], lean=lean, dx=dx)
        if i in (2, 3):                              # near leg kicks out for balance
            p["near_leg"] = (46, 26, 0)
        if i == 4:
            p["near_leg"], p["far_leg"] = (26, 10, 10), (14, 2, 15)
        frames.append(p)
    return frames                                    # rise 5, release 7


def post_fade_one_leg_frames():
    """One-legged fadeaway: face up, hop onto the far foot, near knee up
    toward the defender, rise and fall back on the one leg."""
    return [
        P((24, -10, 0), (-14, -26, 10), (20, 140), (30, 120), lean=6, bob=2,
          ball=("near", 3.0, -1.5)),                                                             # 0 gather
        P((52, 10, 0), (-6, -20, 10), (14, 132), (24, 116), lean=-6, bob=2,
          ball=("near", 3.2, -1.5)),                                                             # 1 near knee lifts
        P((82, 10, 10), (-2, -6, 38), (75, 165), (60, 150), lean=-12, head_dx=-2, dx=-1,
          ball=("near", 1.0, -4.5)),                                                             # 2 rise off the far foot
        P((88, 20, 10), (0, -6, 35), (90, 180), (80, 170), lean=-18, lift=6, head_dx=-2, dx=-2,
          ball=("near", 0.5, -4.5)),                                                             # 3 set point
        P((80, 34, 10), (2, -8, 35), (118, 148), (95, 150), lean=-22, lift=8, head_dx=-1, dx=-3,
          ball=("near", 2.0, -4.0)),                                                             # 4 release
        P((74, 30, 10), (2, -8, 35), (122, 140), (100, 130), lean=-20, lift=7, head_dx=-2, dx=-4),  # 5 follow-through
        P((66, 20, 10), (4, -6, 25), (108, 112), (80, 100), lean=-14, lift=3, dx=-5),           # 6 falling back
        P((50, 6, 10), (6, -14, 5), (60, 80), (30, 60), lean=-6, bob=1, dx=-5),                 # 7 land on the far foot
        P((30, -12, 0), (8, -18, 5), (40, 70), (20, 50), lean=2, dx=-5),                        # 8 settle
    ]


def spin_move_frames():
    """Spin out of the post: plant, spin toward the basket (flipAt) and
    come out of it on a dribble going to the rim, ending on dribble_run."""
    square = dict(near_leg=(12, -12, 0), far_leg=(0, -18, 0))
    return [
        post_up_frames()[0],                                                                     # 0 backing down
        P((34, -6, 0), (-20, -36, 12), (26, 40), (-30, 10), lean=20, bob=2, dx=-1,
          ball=("hip", 8, 6, 1)),                                                                # 1 plant, drop the shoulder
        P((18, -22, 6), (-30, -44, 16), (40, 90), (70, 110), lean=10, bob=2, dx=-3,
          ball=("near", 1.5, 3.0, 0.6), smear=[(26, 40)]),                                       # 2 spinning
        P(**square, near_arm=(40, 100), far_arm=(60, 120), lean=2, bob=1, dx=-4,
          ball=("hip", 9, 4, 0.2), smear=[(40, 90)]),                                            # 3 square (back to basket)
        P(**square, near_arm=(40, 100), far_arm=(60, 120), lean=6, bob=1, dx=4,
          ball=("hip", 9, 4, 0.2), smear=[(60, 120)]),                                           # 4 square (facing it)
        P((44, 10, -8), (-30, -60, 30), (30, 40), (-20, 60), lean=22, bob=1, dx=5,
          ball=("ground", 13, 0, 1)),                                                            # 5 long step through, bounce
        P((30, -2, -4), (-26, -70, 34), (30, 50), (-24, 56), lean=20, dx=5,
          ball=("hip", 13, 8, 1)),                                                               # 6
        P(RUN_LEG[0], RUN_LEG[4], (32, 72), RUN_ARM[0], lean=16, dx=5,
          ball=("near", 1.5, 4.5, 1)),                                                           # 7 = dribble_run
    ]


# ---------------------------------------------------------------- inbounds
# Inbounding after the ball goes out: these turn with the player (8 facings),
# so from the near sideline you see his back as he faces the court, from the
# far sideline his front, and from the baseline his side.
IB_FEET = dict(near_leg=(16, -6, 0), far_leg=(-10, -6, 0))          # staggered, standing on the line
IB_UP = dict(near_arm=(174, 180), far_arm=(170, 178))              # ball held overhead with both hands, arms straight


def inbound_hold_frames():
    """Ball overhead, scanning the court, with a pass fake each way (loops)."""
    up = ("between", 0.0, -6.0, 0)
    return [
        P(**IB_FEET, **IB_UP, lean=0, ball=up),
        P(**IB_FEET, **IB_UP, lean=-2, head_dx=-1, ball=up),                                   # look one way
        P(**IB_FEET, near_arm=(140, 160), far_arm=(136, 156), lean=8, bob=1, ball=("between", 1.5, -5.0, 0)),  # fake
        P(**IB_FEET, **IB_UP, lean=2, ball=up),
        P(**IB_FEET, **IB_UP, lean=0, head_dx=1, ball=up),                                     # look the other way
        P(**IB_FEET, near_arm=(176, 186), far_arm=(172, 182), lean=-4, ball=("between", -1.0, -6.5, 0)),  # pump high
        P(**IB_FEET, **IB_UP, lean=-1, ball=up),
        P(**IB_FEET, **IB_UP, lean=0, bob=1, ball=up),
    ]


def inbound_slap_frames():
    """Slap the ball to start the play, then up into the overhead hold."""
    return [
        P(**IB_FEET, near_arm=(40, 140), far_arm=(48, 140), lean=4, ball=("between", 1.0, -0.5, 0)),   # ball at the chest
        P(**IB_FEET, near_arm=(150, 200), far_arm=(40, 120), lean=0, ball=("far", 1.5, -1.0, -0.2)),    # hand up to slap
        P(**IB_FEET, near_arm=(70, 80), far_arm=(40, 120), lean=8, bob=1, ball=("far", 1.5, -1.0, -0.2),
          smear=[(150, 200), (110, 140)]),                                                              # SLAP
        P(**IB_FEET, near_arm=(50, 110), far_arm=(42, 124), lean=6, ball=("between", 1.0, -0.5, 0)),
        P(**IB_FEET, near_arm=(120, 165), far_arm=(116, 160), lean=2, ball=("between", 0.5, -1.5, 0)),
        P(**IB_FEET, **IB_UP, lean=0, ball=("between", 0.0, -6.0, 0)),                                  # = inbound_hold 0
    ]


def inbound_pass_chest_frames():
    """Step in and snap a two-hand chest pass."""
    return [
        P(**IB_FEET, near_arm=(40, 140), far_arm=(48, 140), lean=4, ball=("between", 1.0, -0.5, 0)),
        P((40, -6, 0), (-16, -20, 6), (30, 150), (36, 150), lean=8, bob=1, ball=("between", 0.5, -0.5, 0)),  # step, ball in
        P((46, -4, 0), (-20, -24, 8), (84, 96), (80, 92), lean=14, ball=("between", 3.0, 0.0, 0)),  # push: release
        P((46, -4, 0), (-20, -24, 8), (92, 84), (88, 80), lean=16),                                 # thumbs down, follow-through
        P((34, -8, 0), (-14, -18, 6), (60, 70), (56, 66), lean=10),
        P(**IB_FEET, near_arm=(22, 50), far_arm=(-14, 20), lean=4),
    ]


def inbound_pass_bounce_frames():
    """Step in low and bounce it in past the defender's feet."""
    return [
        P(**IB_FEET, near_arm=(40, 140), far_arm=(48, 140), lean=4, ball=("between", 1.0, -0.5, 0)),
        P((48, -14, 0), (-20, -30, 10), (30, 120), (36, 120), lean=18, bob=2, ball=("between", 1.0, 0.5, 0)),  # crouch
        P((52, -10, 0), (-24, -34, 12), (60, 55), (56, 50), lean=26, bob=2, ball=("between", 3.0, 2.0, 0)),  # push down: release
        P((52, -10, 0), (-24, -34, 12), (56, 40), (52, 36), lean=28, bob=2),
        P((36, -10, 0), (-16, -24, 8), (40, 50), (36, 46), lean=16, bob=1),
        P(**IB_FEET, near_arm=(22, 50), far_arm=(-14, 20), lean=4),
    ]


def inbound_pass_overhead_frames():
    """From the overhead hold: cock it behind the head, step and fire it in."""
    return [
        P(**IB_FEET, **IB_UP, lean=0, ball=("between", 0.0, -6.0, 0)),                        # = inbound_hold 0
        P(**IB_FEET, near_arm=(196, 214), far_arm=(192, 210), lean=-8, ball=("between", -2.0, -2.0, 0)),   # cock it back
        P((36, -6, 0), (-18, -22, 8), (186, 204), (182, 200), lean=-2, ball=("between", -1.0, -2.5, 0)),   # step
        P((44, -4, 0), (-22, -26, 8), (136, 140), (132, 136), lean=12, ball=("between", 3.0, -2.5, 0)),    # fire: release
        P((44, -4, 0), (-22, -26, 8), (104, 96), (100, 92), lean=18),                                      # follow-through
        P((32, -8, 0), (-14, -18, 6), (60, 70), (56, 66), lean=10),
        P(**IB_FEET, near_arm=(22, 50), far_arm=(-14, 20), lean=4),
    ]


def inbound_lob_frames():
    """Dip and loft a high lob over the defense."""
    return [
        P(**IB_FEET, **IB_UP, lean=0, ball=("between", 0.0, -6.0, 0)),                        # = inbound_hold 0
        P((26, -20, 0), (-10, -22, 8), (110, 150), (106, 146), lean=4, bob=2, ball=("between", 1.0, -0.5, 0)),  # dip
        P((14, -6, 0), (-8, -8, 4), (150, 165), (146, 160), lean=-6, ball=("between", 1.5, -2.5, 0)),         # rise: release
        P((12, -4, 0), (-6, -6, 4), (172, 178), (168, 174), lean=-8, head_dx=-1),                              # arms high, watching it
        P((12, -4, 0), (-6, -6, 4), (176, 182), (172, 178), lean=-6, head_dx=-1),
        P(**IB_FEET, near_arm=(60, 90), far_arm=(40, 70), lean=0),
        P(**IB_FEET, near_arm=(22, 50), far_arm=(-14, 20), lean=4),
    ]


INBOUND_ANIMS = ("inbound_hold", "inbound_slap", "inbound_pass_chest", "inbound_pass_bounce", "inbound_pass_overhead",
                 "inbound_lob")


# ---------------------------------------------------------------- free throws
# At the line, facing the basket (side-on, like the jumpers).
FT_FEET = dict(near_leg=(12, -8, 0), far_leg=(4, -10, 0))           # feet set, knees soft


def ft_set_frames():
    """At the line, ball at the waist, breathing before the shot (loops)."""
    return [P(**FT_FEET, near_arm=(30 - b, 120 + b * 4), far_arm=(36 - b, 116 + b * 4), lean=2, shrug=b // 2,
              bob=0 if b < 2 else -0, ball=("between", 1.5, 1.0 - b * 0.3, 0)) for b in (0, 1, 2, 2, 1, 0)]


def ft_dribble_frames():
    """The routine: three low bounces (bounce, bounce2, bounce3)."""
    arm = [(28, 62), (30, 42), (32, 38), (30, 52)]
    ball = [("near", 1.0, 4.0, 0.6), ("hip", 9, 9, 0.6), ("ground", 8, 0, 0.6), ("hip", 9, 9, 0.6)]
    out = []
    for k in range(12):
        j = k % 4
        out.append(P((20, -14, 0), (8, -18, 0), arm[j], (36, 70), lean=16, bob=1 if j in (1, 2) else 0, ball=ball[j]))
    return out


def ft_toss_frames():
    """A little toss-and-catch in the hands, spinning it to find the seams."""
    return [
        P(**FT_FEET, near_arm=(36, 130), far_arm=(42, 126), lean=4, ball=("between", 1.5, -0.5, 0)),
        P(**FT_FEET, near_arm=(50, 150), far_arm=(54, 146), lean=2, ball=("between", 1.5, -4.0, 0)),   # up it goes
        P(**FT_FEET, near_arm=(40, 136), far_arm=(44, 132), lean=2, head_dy=-1, ball=("between", 1.5, -8.0, 0)),  # top of the toss
        P(**FT_FEET, near_arm=(50, 150), far_arm=(54, 146), lean=2, ball=("between", 1.5, -2.0, 0)),   # caught
        P(**FT_FEET, near_arm=(36, 130), far_arm=(42, 126), lean=4, ball=("between", 1.5, -0.5, 0)),
        P(**FT_FEET, near_arm=(30, 120), far_arm=(36, 116), lean=2, ball=("between", 1.5, 1.0, 0)),    # = ft_set 0
    ]


def ft_shot_frames():
    """The free throw: set, dip, rise onto the toes, release, and hold the
    follow-through (hold frames) while it's in the air. Never leaves the floor."""
    base = shoot_frames()
    hold = P((10, -4, 30), (0, -10, 34), (124, 138), (100, 126), lean=0, head_dx=-1)       # gooseneck held
    return [
        P(**FT_FEET, near_arm=(20, 140), far_arm=(30, 120), lean=-6, ball=("near", 3.0, -1.5)),    # 0 set at the chest
        P((40, -14, 0), (32, -18, 0), (14, 134), (24, 116), lean=-12, bob=2, ball=("near", 3.2, -1.5)),  # 1 dip
        P((20, -8, 20), (10, -12, 24), (70, 160), (58, 148), lean=-4, head_dx=-2, ball=("near", 1.0, -4.5)),  # 2 rise
        P((10, -4, 30), (0, -10, 34), (88, 178), (80, 168), lean=0, head_dx=-2, ball=("near", 0.5, -4.5)),  # 3 set point
        P((10, -4, 30), (0, -10, 34), base[4]["near_arm"], (96, 150), lean=0, head_dx=-1, ball=("near", 2.0, -4.0)),  # 4 release
        dict(hold), dict(hold), dict(hold),                                                       # 5-7 hold it
        P((14, -6, 10), (4, -10, 12), (90, 100), (60, 80), lean=0),                              # 8 arm comes down
        P(**FT_FEET, near_arm=(30, 60), far_arm=(20, 50), lean=2),                               # 9 back on the heels
    ]


def ft_underhand_frames():
    """The underhand (granny) free throw: swing it up from between the knees."""
    low = dict(near_leg=(36, -24, 0), far_leg=(30, -26, 0))
    return [
        P(**FT_FEET, near_arm=(30, 120), far_arm=(36, 116), lean=2, ball=("between", 1.5, 1.0, 0)),
        P(**low, near_arm=(4, 10), far_arm=(0, 6), lean=26, bob=3, ball=("between", 0.0, 2.0, 0)),     # ball between the knees
        P(**low, near_arm=(-10, -4), far_arm=(-14, -8), lean=28, bob=3, ball=("between", -1.0, 2.0, 0)),  # swing back
        P((20, -10, 10), (14, -12, 12), (60, 70), (56, 66), lean=10, bob=1, ball=("between", 2.0, 0.5, 0)),  # swing through
        P((10, -4, 26), (2, -8, 30), (130, 140), (126, 136), lean=-4, ball=("between", 2.5, -2.5, 0)),  # release
        P((10, -4, 26), (2, -8, 30), (150, 156), (146, 152), lean=-6, head_dx=-1),                    # follow-through
        P((10, -4, 26), (2, -8, 30), (150, 156), (146, 152), lean=-6, head_dx=-1),
        P(**FT_FEET, near_arm=(30, 60), far_arm=(20, 50), lean=2),
    ]


def ft_lane_wait_frames():
    """Lined up on the lane: crouched, hands on the knees, ready (loops)."""
    return [P((40, -24, 0), (-6, -40, 14), (30 + b, 10 + b), (26 + b, 6 + b), lean=30, bob=2 + b % 2)
            for b in (0, 1, 2, 1)]


def ft_lane_crash_frames():
    """On the release: step into the lane, arm bar out, box out (go: 1)."""
    return [
        P((40, -24, 0), (-6, -40, 14), (30, 10), (26, 6), lean=30, bob=2),
        P((52, -8, 0), (-30, -50, 22), (50, 80), (-40, -10), lean=26, bob=2, dx=2),               # go: first step
        P((-20, -40, 20), (50, -12, 0), (80, 110), (-60, -40), lean=20, bob=2, dx=4),              # cross over, arm bar
        P((30, -10, 0), (-20, -30, 10), (90, 120), (100, 130), lean=16, bob=3, dx=5),              # wide, arms up for the board
        P((28, -12, 0), (-22, -32, 10), (100, 140), (104, 146), lean=12, bob=3, dx=5),
    ]


FREE_THROW_ANIMS = ("ft_set", "ft_dribble", "ft_toss", "ft_shot", "ft_underhand", "ft_lane_wait", "ft_lane_crash")


# ---------------------------------------------------------------- flashy post moves
# Five post moves with the dribble-button moves' effects (move_fx: the ball's
# colored slash, after-images and speed lines on take-off, the swirl round a
# spin), each in its own color. Turnarounds pivot in 3D with `turn` and flip
# the sprite at flipAt, so there's no pop; the dunks fire the dunk splash
# (their `dunk` event) and every jump lands with a dust puff.

def post_shimmy_fade_frames():
    """Shoulder shimmy, shimmy, then a 3D pivot to face the basket (flipAt)
    and a fadeaway drifting back, trail streaming out in front (purple)."""
    square = dict(near_leg=(6, -6, 0), far_leg=(2, -8, 0), near_arm=(44, 132), far_arm=(40, 128))
    base = shoot_frames()
    frames = [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 chin it
        P(**POST_LEGS, near_arm=(50, 140), far_arm=(46, 132), lean=8, bob=1, head_dx=1, turn=28,
          ball=("near", 2.5, -1.5)),                                                             # 1 shimmy one way
        P(**POST_LEGS, near_arm=(48, 138), far_arm=(44, 130), lean=8, bob=2, head_dx=-1, turn=-28,
          ball=("near", 2.5, -1.5)),                                                             # 2 and the other
        P(**POST_LEGS, near_arm=(50, 140), far_arm=(46, 132), lean=8, bob=1, head_dx=1, turn=22,
          ball=("near", 2.5, -1.5)),                                                             # 3 one more
        P((24, -10, 0), (-14, -28, 10), (40, 145), (46, 136), lean=6, bob=2, dx=-1, turn=-80,
          ball=("between", 0.0, -1.5, 0)),                                                       # 4 pivoting round
        P(**square, lean=2, bob=2, dx=1, turn=60, ball=("between", 0.0, -1.5, 0)),             # 5 flipAt: facing the rim
        dict(base[1], dx=0),                                                                     # 6 dip
    ]
    for i, (lean, dx) in enumerate(zip((-12, -20, -26, -22, -12, -2), (-1, -2, -4, -5, -6, -6))):
        p = dict(base[2 + i], lean=lean, dx=dx)
        if i in (0, 1):
            p["fx_burst"] = -1                       # fading back: the trail streams out in front
        if i in (2, 3):
            p["near_leg"] = (46, 26, 0)
        if i == 4:
            p["near_leg"], p["far_leg"] = (26, 10, 10), (14, 2, 15)
        frames.append(p)
    return frames                                    # rise 7, release 9


def post_jump_hook_frames():
    """Jump hook: a big step across toward the rim, knee drive, the ball
    sweeping up over the head in a blue slash, flicked over the shoulder."""
    return [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 gather
        P((40, -4, 0), (-44, -46, 12), (30, 120), (-20, 20), lean=4, bob=1, dx=-3, turn=-30,
          ball=("near", 2.0, -2.0)),                                                             # 1 step across
        P((70, -10, 10), (-14, -24, 30), (110, 170), (-50, -30), lean=-6, dx=-4, lift=4, turn=-40,
          ball=("near", 1.0, -4.0), fx_burst=-1),                                                # 2 plant, knee up
        P((86, 0, 10), (-6, -24, 35), (170, 190), (-70, -50), lean=-12, dx=-5, lift=10, turn=-40,
          ball=("near", 0.0, -4.5), arms_behind_head=True, fx_burst=-1),                         # 3 take-off, arm up
        P((82, -4, 10), (-4, -24, 35), (200, 212), (-72, -52), lean=-16, dx=-5, lift=12, turn=-30,
          ball=("near", -2.0, -4.0)),                                                            # 4 over the top
        P((62, -12, 10), (-4, -20, 30), (216, 238), (-60, -40), lean=-14, dx=-5, lift=10, turn=-15),  # 5 release
        P((30, -10, 15), (0, -14, 20), (176, 200), (-30, -10), lean=-6, dx=-5, lift=4,
          arms_behind_head=True),                                                                # 6 dropping
        P((34, -10, 0), (-20, -26, 8), (40, 80), (10, 40), lean=8, dx=-5),                       # 7 land
    ]


def post_standing_dunk_frames():
    """Drop step, pivot to the rim (flipAt), crouch on two feet and explode
    into a two-hand power dunk, then hang on it (red)."""
    square = dict(near_leg=(10, -10, 0), far_leg=(4, -12, 0))
    return [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 chin it
        P((40, -6, 0), (-30, -40, 14), (40, 145), (46, 136), lean=10, bob=2, dx=-2, turn=-55,
          ball=("between", 0.0, -1.5, 0)),                                                       # 1 drop step
        P(**square, near_arm=(40, 140), far_arm=(46, 134), lean=4, bob=2, dx=-2, turn=-125,
          ball=("between", 0.0, -1.5, 0)),                                                       # 2 pivoting
        P(**square, near_arm=(40, 140), far_arm=(46, 134), lean=8, bob=3, dx=2, turn=45,
          ball=("between", 0.0, -1.0, 0)),                                                       # 3 flipAt: facing the rim
        P((60, -30, 0), (54, -34, 0), (20, 120), (26, 118), lean=18, bob=4, dx=2,
          ball=("between", 0.0, 0.5, 0.3)),                                                      # 4 two-foot crouch
        P((10, -4, 35), (0, -10, 40), (150, 170), (145, 165), lean=6, lift=8, dx=3,
          ball=("between", 0.0, -3.0, 0), fx_burst=1),                                           # 5 explode up
        P((20, -12, 25), (8, -20, 30), (190, 200), (196, 204), lean=-4, lift=16, dx=4,
          ball=("between", -1.0, -2.5, 0), fx_burst=1),                                          # 6 cocked at the peak
        P((40, -30, 20), (28, -40, 25), (132, 112), (126, 106), lean=12, lift=15, dx=5,
          ball=("between", 2.0, -1.0)),                                                          # 7 dunk
        P((50, -40, 25), (38, -50, 30), (160, 150), (156, 146), lean=10, lift=13, dx=5),        # 8 hanging on
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20, dx=5),                        # 9 land
    ]


def post_reverse_layup_frames():
    """Up-and-under: pump fake high, duck under the defender, step through
    under the rim and flip a reverse layup back over the head (green)."""
    return [
        P(**POST_LEGS, **CHIN, lean=14, bob=2, ball=("near", 2.5, -1.5)),                        # 0 chin it
        P((10, -4, 0), (-6, -8, 4), (150, 170), (146, 166), lean=-2, turn=-40,
          ball=("between", 0.0, -3.0, 0)),                                                       # 1 pump fake
        P((50, -10, 0), (-30, -50, 20), (30, 130), (36, 126), lean=24, bob=3, dx=-2, turn=-80,
          ball=("between", 0.0, -1.0, 0)),                                                       # 2 duck under
        P((60, -6, 0), (-40, -60, 24), (40, 120), (30, 110), lean=20, bob=2, dx=-4, turn=-40,
          ball=("near", 2.0, -1.5), fx_burst=-1),                                                # 3 step through
        P((84, 0, 10), (-6, -24, 35), (172, 196), (-50, -30), lean=-10, dx=-5, lift=8,
          ball=("near", 0.0, -4.5), arms_behind_head=True, fx_burst=-1),                         # 4 take-off, back to the rim
        P((80, -4, 10), (-4, -24, 35), (206, 220), (-60, -40), lean=-14, dx=-6, lift=11,
          ball=("near", -2.5, -3.5)),                                                            # 5 up and back over the head
        P((60, -12, 10), (-4, -20, 30), (222, 240), (-50, -30), lean=-12, dx=-6, lift=9),       # 6 release off the glass
        P((30, -10, 15), (0, -14, 20), (170, 190), (-20, 0), lean=-4, dx=-6, lift=3),           # 7 dropping
        P((34, -10, 0), (-20, -26, 8), (40, 80), (10, 40), lean=8, dx=-6),                       # 8 land
    ]


def post_spin_reverse_dunk_frames():
    """Baseline spin (a full 360 in 3D, the swirl round him), then up with
    his back to the rim and a reverse dunk hammered back over his head."""
    tuck = dict(near_arm=(30, 110), far_arm=(40, 120))
    return [
        post_up_frames()[0],                                                                     # 0 backing down
        P((34, -6, 0), (-20, -36, 12), (26, 40), (-30, 10), lean=20, bob=2, dx=-1,
          ball=("hip", 8, 6, 1), fx_swirl=1),                                                    # 1 plant
        P((20, -14, 0), (-10, -22, 6), **tuck, lean=6, bob=2, dx=-2, ball=("hip", 5, 5, 1), turn=-90, fx_swirl=2),
        P((20, -16, 0), (-14, -26, 8), (60, 100), (-20, 20), lean=10, bob=2, dx=-3, ball=("hip", 7, 6, 1),
          turn=-180, fx_swirl=3),
        P((14, -12, 0), (-8, -18, 4), **tuck, lean=6, bob=2, dx=-4, ball=("hip", 5, 5, 1), turn=-270, fx_swirl=4),
        P((60, -30, 0), (54, -34, 0), (20, 120), (26, 118), lean=18, bob=4, dx=-5,
          ball=("between", 0.0, 0.5, 0.3), turn=-345, fx_swirl=5),                               # 5 gather, two feet
        P((10, -4, 35), (0, -10, 40), (150, 170), (145, 165), lean=-6, lift=8, dx=-6,
          ball=("between", 0.0, -3.0, 0), fx_burst=-1),                                          # 6 up, back to the rim
        P((60, -40, 20), (48, -50, 25), (215, 200), (222, 205), lean=-14, lift=16, dx=-7,
          ball=("between", -2.0, -2.0, 0), fx_burst=-1),                                         # 7 arched, ball behind the head
        P((50, -40, 25), (38, -50, 30), (238, 228), (234, 224), lean=-12, lift=15, dx=-8,
          ball=("between", -3.0, -1.0, 0)),                                                      # 8 reverse slam
        P((50, -40, 25), (38, -50, 30), (220, 210), (216, 206), lean=-8, lift=12, dx=-8),       # 9 hanging
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=10, dx=-8),                       # 10 land
    ]


POST_FLASH = {"post_shimmy_fade": "purple", "post_jump_hook": "blue", "post_standing_dunk": "red",
              "post_reverse_layup": "green", "post_spin_reverse_dunk": "yellow"}


# ---------------------------------------------------------------- signature styles
# Selectable per player (see animStyles.ts). Every style keeps the frame
# count and event frames of its classic version, so the game logic is the
# same whichever style a player picks.

def run_glide_frames():
    # long, low, gliding strides
    return _run_style(lean=18, stride=1.3, shin_bias=0, knee_drive=6, arm_swing=1.0, arm_bend=70,
                      bob=[1, 2, 1, 0, 1, 2, 1, 0])


def run_loose_frames():
    # relaxed lope, arms hanging low
    return _run_style(lean=8, stride=1.0, shin_bias=4, knee_drive=-6, arm_swing=0.5, arm_bend=20,
                      bob=[0, 0, -1, -1, 0, 0, -1, -1])


# Standing dribble styles: (legs per frame or one pair, lean, near arm per
# frame, far arm, ball per frame, bob per frame). The bounce is on frame 3.
def _stand_dribble(legs, lean, arm, far, ball, bob):
    if not isinstance(legs[0][0], tuple):
        legs = [legs] * 6
    return [P(legs[i][0], legs[i][1], arm[i], far if isinstance(far[0], (int, float)) else far[i],
              lean=lean, bob=bob[i], ball=ball[i]) for i in range(6)]


def _bounce_at(hx, hy, gx, top=(1.5, 4.5)):
    return [("near", top[0], top[1], 1), ("near", top[0], top[1] + 0.5, 1), ("hip", hx, hy, 1),
            ("ground", gx, 0, 1), ("hip", hx, hy, 1), ("near", top[0], top[1] + 0.3, 1)]


def dribble_low_frames():
    # crouched, quick hard pounds below the knee, off arm out in front
    return _stand_dribble(((34, -20, 0), (-26, -46, 14)), 24,
                          [(20, 40), (18, 26), (18, 20), (20, 24), (20, 34), (20, 40)], (60, 100),
                          _bounce_at(9, 11, 9, (1.0, 4.5)), [2, 3, 3, 3, 2, 2])


def dribble_high_frames():
    # tall and casual, a high, lazy dribble out to the side
    return _stand_dribble(((12, -6, 0), (-8, -16, 8)), 6,
                          [(40, 90), (34, 62), (34, 56), (36, 64), (38, 80), (40, 90)], (-10, 16),
                          _bounce_at(14, 4, 14), [0, 0, 0, 0, 0, 0])


def dribble_rhythm_frames():
    # bouncy, rocking with the dribble, feet never still
    legs = [((22, -14, 0), (-14, -34, 12)), ((26, -10, 0), (-10, -30, 14)), ((18, -20, 4), (-16, -38, 10)),
            ((22, -14, 0), (-20, -40, 14)), ((28, -6, 0), (-12, -32, 10)), ((22, -14, 0), (-14, -34, 12))]
    far = [(30, 70), (36, 78), (40, 84), (36, 78), (30, 70), (26, 64)]
    return _stand_dribble(legs, 14, [(30, 72), (28, 46), (30, 40), (32, 50), (32, 62), (30, 72)], far,
                          _bounce_at(12, 7, 11), [0, 1, 2, 1, 0, -1])


def dribble_protect_frames():
    # wide stance, ball kept back on the hip, off arm up as a shield
    return _stand_dribble(((36, -10, 0), (-30, -40, 14)), 20,
                          [(14, 40), (10, 22), (12, 18), (12, 26), (14, 34), (14, 40)], (82, 116),
                          _bounce_at(6, 10, 6, (1.0, 4.5)), [2, 2, 3, 3, 2, 2])


def _run_dribble(lean, stride, knee_drive, arm, ball, far, bob, far_hand=False):
    """12-frame dribble_run variant (bounces on frames 3 and 9, same leg
    phase as `run`, so the stride clock carries over)."""
    def leg(k):
        th, sh, fr = RUN_LEG[k]
        return (th * stride + (knee_drive if k in (6, 7) else 0), sh * stride, fr)
    keys = []
    for i in range(8):
        f = RUN_ARM[i] if far is None else far
        keys.append(P(leg(i), leg((i + 4) % 8), arm[i % 4], f, lean=lean, bob=bob[i], ball=ball[i % 4]))
    if far_hand:
        keys = [swap_sides(k, legs=False) for k in keys]
    return resample(keys, RUN_FRAMES)


def _run_ball(hx, hy, gx):
    return [("near", 1.5, 4.5, 1), ("hip", hx, hy, 1), ("ground", gx, 0, 1), ("hip", hx, hy, 1)]


RUN_DRIBBLES = {
    # style: kwargs for _run_dribble
    "low": dict(lean=22, stride=0.85, knee_drive=0, arm=[(24, 40), (22, 26), (22, 22), (24, 34)],
                ball=_run_ball(11, 10, 11), far=(50, 90), bob=[1, 2, 1, 0, 1, 2, 1, 0]),
    "high": dict(lean=12, stride=1.15, knee_drive=0, arm=[(50, 82), (48, 62), (46, 58), (50, 70)],
                 ball=_run_ball(17, 6, 18), far=None, bob=RUN_BOB),
    "rhythm": dict(lean=16, stride=1.0, knee_drive=20, arm=[(32, 72), (30, 45), (30, 38), (32, 60)],
                   ball=_run_ball(13, 8, 13), far=None, bob=[0, 1, -1, -2, -1, 1, -1, -2]),
    "protect": dict(lean=18, stride=0.95, knee_drive=0, arm=[(18, 44), (14, 26), (14, 22), (16, 34)],
                    ball=_run_ball(9, 9, 9), far=(80, 114), bob=RUN_BOB),
}


# Jump-shot styles: 8 frames each, gather 0 / rise 2 / release 4 like `shoot`.
def shoot_quick_frames():
    # one-motion, low set point, barely leaves the floor
    return [
        P((40, -12, 0), (30, -18, 0), (20, 140), (30, 120), lean=-12, ball=("near", 3.0, -1.5)),
        P((48, -14, 0), (40, -18, 0), (30, 150), (34, 128), lean=-14, ball=("near", 2.6, -2.5)),
        P((14, -6, 30), (4, -12, 35), (96, 162), (70, 150), lean=-4, head_dx=-1, ball=("near", 1.5, -4.2)),
        P((18, -10, 25), (6, -16, 30), (110, 156), (84, 150), lean=0, lift=3, head_dx=-1,
          ball=("near", 1.8, -4.2)),
        P((18, -10, 25), (6, -16, 30), (122, 146), (92, 146), lean=0, lift=4, ball=("near", 2.2, -4.0)),
        P((18, -10, 25), (6, -16, 30), (126, 138), (96, 128), lean=0, lift=4),
        P((12, -6, 20), (4, -12, 25), (110, 112), (80, 100), lean=-2, lift=2),
        P((40, -14, 0), (32, -20, 0), (60, 80), (30, 60), lean=-12),
    ]


def shoot_high_frames():
    # high release: ball set well above the forehead, big straight-up jump, high arc
    return [
        P((40, -12, 0), (30, -18, 0), (20, 140), (30, 120), lean=-12, ball=("near", 3.0, -1.5)),
        P((60, -20, 0), (52, -24, 0), (10, 130), (22, 115), lean=-20, ball=("near", 3.2, -1.5)),
        P((6, -2, 40), (-4, -8, 45), (120, 176), (104, 166), lean=-2, head_dx=-2, ball=("near", 1.0, -4.5)),
        P((16, -10, 30), (4, -18, 35), (140, 182), (124, 176), lean=2, lift=10, head_dx=-2,
          ball=("near", 0.5, -4.5)),
        P((18, -12, 30), (6, -20, 35), (148, 166), (130, 168), lean=0, lift=12, head_dx=-1,
          ball=("near", 1.5, -4.5)),
        P((18, -12, 30), (6, -20, 35), (148, 150), (128, 150), lean=0, lift=11, head_dx=-1),
        P((12, -6, 20), (4, -14, 25), (116, 116), (90, 100), lean=-2, lift=5),
        P((50, -16, 0), (42, -22, 0), (60, 80), (30, 60), lean=-16),
    ]


def shoot_kick_frames():
    # legs kick out forward on the release
    base = shoot_frames()
    base[4] = dict(base[4], near_leg=(64, 44, 0), far_leg=(-6, -30, 30), lean=-4)
    base[5] = dict(base[5], near_leg=(70, 50, 0), far_leg=(-10, -36, 30), lean=-6)
    base[6] = dict(base[6], near_leg=(44, 20, 5), far_leg=(0, -20, 25), lean=-4)
    return base


def shoot_push_frames():
    # old-school push: ball at the chin in both hands, pushed out on a low arc
    return [
        P((40, -12, 0), (30, -18, 0), (30, 140), (38, 132), lean=-10, ball=("between", 1.0, -2.0, 0.3)),
        P((52, -18, 0), (44, -22, 0), (36, 150), (42, 142), lean=-16, ball=("between", 1.0, -2.5, 0.3)),
        P((14, -6, 30), (4, -12, 35), (58, 158), (62, 152), lean=-6, head_dx=-1,
          ball=("between", 1.5, -3.0, 0.3)),
        P((18, -10, 25), (6, -16, 30), (80, 150), (82, 146), lean=-2, lift=4,
          ball=("between", 2.0, -3.0, 0.3)),
        P((18, -10, 25), (6, -16, 30), (104, 124), (100, 122), lean=0, lift=5,
          ball=("between", 2.5, -2.0, 0.3)),
        P((18, -10, 25), (6, -16, 30), (112, 112), (108, 110), lean=0, lift=5),
        P((12, -6, 20), (4, -12, 25), (96, 100), (84, 90), lean=-2, lift=2),
        P((44, -14, 0), (36, -20, 0), (50, 80), (30, 60), lean=-12),
    ]


# Layups: 8 frames, gather 0 / take-off 2 / release as noted.
def layup_reverse_frames():
    # carries under the rim and flips it back over the head (release 4)
    up = dict(arms_behind_head=True)
    base = layup_frames()
    return base[:3] + [
        P((88, 5, 5), (-4, -24, 35), (160, 196), (70, 100), lean=2, lift=9, dx=1, head_dx=-1,
          ball=("near", 0.0, -4.5), **up),
        P((70, 0, 5), (0, -26, 30), (196, 222), (60, 90), lean=-4, lift=11, dx=2, head_dx=-2,
          ball=("near", -2.0, -3.5), **up),
        P((50, -10, 10), (4, -24, 30), (206, 236), (60, 90), lean=-4, lift=9, dx=3, **up),
        P((20, -6, 15), (4, -14, 20), (100, 100), (50, 80), lean=2, lift=4, dx=3),
        P((48, -16, 0), (40, -22, 0), (50, 80), (30, 60), lean=12, dx=3),
    ]


def layup_scoop_frames():
    # underhand scoop from down low, palm up (release 4)
    base = layup_frames()
    return base[:2] + [
        P((80, -5, 10), (-12, -18, 40), (20, 60), (60, 110), lean=10, ball=("near", 2.0, 0.5)),
        P((88, 5, 5), (-4, -24, 35), (60, 80), (70, 110), lean=4, lift=8, ball=("near", 2.5, -1.0)),
        P((80, 0, 5), (0, -26, 30), (104, 120), (70, 100), lean=0, lift=11, head_dx=-1,
          ball=("near", 2.5, -3.0)),
        P((50, -10, 10), (4, -24, 30), (130, 150), (60, 95), lean=0, lift=9, head_dx=-1),
        base[6], base[7],
    ]


def layup_floater_frames():
    # teardrop: early, soft, high release off one foot (release 3)
    return [
        P((34, 12, -6), (-24, -48, 30), (20, 110), (25, 100), lean=16, ball=("near", 2.5, 0.0)),
        P((-10, -40, 20), (30, 8, -4), (20, 140), (30, 125), lean=6, ball=("near", 3.0, -1.5)),
        P((50, 0, 10), (-8, -14, 40), (110, 166), (80, 140), lean=0, ball=("near", 1.0, -4.5)),
        P((56, 6, 5), (-2, -18, 35), (140, 172), (70, 110), lean=-2, lift=6, head_dx=-1,
          ball=("near", 1.0, -4.5)),
        P((50, 4, 5), (0, -18, 30), (150, 150), (60, 100), lean=-2, lift=7, head_dx=-1),
        P((40, -2, 10), (2, -16, 25), (140, 140), (55, 90), lean=0, lift=5),
        P((20, -6, 15), (4, -14, 20), (100, 100), (50, 80), lean=2, lift=2),
        P((40, -14, 0), (32, -20, 0), (50, 80), (30, 60), lean=10),
    ]


def dunk_reverse_frames():
    """Baseline reverse: turns to run along the baseline (facing the bottom of
    the screen), carries past the rim and throws it down backward over his
    head with both hands, the rim behind him (dunk 5). Move him along the
    baseline, past the rim, as it plays."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((50, -10, 0), (-20, -50, 20), (10, 130), (20, 120), lean=18, turn=-50, ball=("near", 3.0, -1.5)),  # 1 turns down the baseline
        P((60, -10, 40), (-20, -40, 45), (130, 160), (125, 155), lean=4, lift=4, turn=-90,
          ball=("between", 1.0, -3.0), fx_burst=1, fx_dir=-90),  # 2 take-off along the baseline
        P((60, -20, 25), (10, -40, 30), (182, 190), (188, 194), lean=-6, lift=13, turn=-90,
          ball=("between", 0.0, -3.5), **up, fx_burst=1, fx_dir=-90),  # 3 under the rim, ball up
        P((50, -30, 20), (20, -50, 25), (212, 222), (216, 226), lean=-16, lift=16, turn=-90,
          ball=("between", -2.0, -3.0, 0), **up),                                                         # 4 past it, arching back
        P((40, -20, 15), (28, -40, 20), (230, 252), (234, 256), lean=-20, lift=15, turn=-90,
          ball=("between", -3.5, -1.0, 0), **up, fx_flash=1),  # 5 thrown down behind him
        P((20, -6, 15), (4, -14, 20), (170, 190), (175, 195), lean=-6, lift=6, turn=-80, **up),
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=14, turn=-45),                            # 7 land, turning back
    ]


def dunk_two_hand_frames():
    """Power two-hander: a big two-foot gather, straight up with the knees
    tucked high and the elbows wide, hammered down (dunk 4)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((76, -26, 0), (70, -30, 0), (10, 110), (20, 100), lean=34, bob=2, ball=("between", 2.0, 0.0)),  # 1 deep load
        P((6, -2, 45), (-4, -8, 50), (140, 170), (135, 165), lean=4, lift=3, ball=("between", 0.5, -3.0), **up, fx_burst=1),
        P((84, -40, 10), (78, -46, 15), (192, 210), (198, 214), lean=-6, lift=15,
          ball=("between", -1.0, -3.5, 0), **up, fx_burst=1),  # 3 knees tucked, cocked back
        P((60, -50, 20), (54, -56, 25), (132, 108), (126, 104), lean=12, lift=16, head_dx=-1,
          ball=("between", 2.0, -1.0), fx_flash=1),  # 4 hammer
        P((30, -20, 20), (22, -28, 25), (160, 150), (156, 146), lean=6, lift=12),                        # 5 hanging on
        P((18, -6, 15), (4, -14, 20), (70, 60), (60, 55), lean=6, lift=5),
        P((66, -22, 0), (60, -28, 0), (40, 70), (30, 60), lean=26, bob=2),                               # 7 land, deep
    ]


def dunk_cradle_frames():
    """Rock the cradle: the ball rocked down by the knees with a twist of the
    body, swung back up past the hip and over the top, then slammed (dunk 6)."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((64, -18, 0), (58, -22, 0), (20, 70), (-15, 55), lean=26, ball=("near", 2.0, 2.0)),
        P((40, -2, 45), (-4, -8, 50), (-10, 10), (100, 130), lean=6, lift=4, turn=-15, ball=("near", 1.0, 3.0), fx_burst=1),
        P((90, -20, 20), (80, -30, 25), (-30, -10), (120, 140), lean=12, lift=11, turn=-35,
          ball=("near", 0.5, 4.0)),                                                                       # 3 knees up, ball rocked down
        P((80, -30, 20), (60, -40, 25), (40, 90), (150, 160), lean=4, lift=15, turn=-25,
          ball=("near", 3.0, 0.5)),                                                                       # 4 rocked back up
        P((50, -40, 20), (30, -50, 25), (180, 190), (150, 160), lean=-4, lift=17, turn=-10,
          ball=("near", 0.0, -4.5), **up),                                                                # 5 over the top
        P((50, -40, 25), (38, -50, 30), (132, 112), (100, 110), lean=8, lift=15, head_dx=-1,
          ball=("near", 3.0, -1.0), fx_flash=1),  # 6 slam
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20),
    ]


def dunk_360_windmill_frames():
    """360 windmill: up off two feet, a full spin in the air (3D, the swirl)
    while the arm windmills round, slammed as he comes back to the rim
    (spin 3, dunk 8). Flashy: the orange slash and after-images."""
    up = dict(arms_behind_head=True, reach=1.3, shrug=3)
    return [
        P((34, 12, -6), (-24, -48, 30), (15, 140), (25, 125), lean=14, ball=("near", 3.0, -1.5)),
        P((64, -18, 0), (58, -22, 0), (10, 60), (-15, 55), lean=26, bob=2, ball=("near", 2.0, 2.0)),
        P((6, -2, 45), (-4, -8, 50), (60, 20), (120, 140), lean=6, lift=5, ball=("near", 3.0, 1.0), fx_burst=1),
        P((50, -40, 20), (40, -50, 25), (-10, 10), (150, 160), lean=2, lift=11, turn=-90,
          ball=("near", 1.0, 3.5), fx_swirl=1),                                                           # 3 spinning, ball low
        P((50, -40, 20), (40, -50, 25), (-70, -50), (150, 160), lean=0, lift=15, turn=-180,
          ball=("near", -2.5, 1.0), fx_swirl=2),                                                          # 4 back to the rim
        P((50, -40, 20), (40, -50, 25), (240, 225), (160, 170), lean=-4, lift=17, turn=-270,
          ball=("near", -1.5, -2.5, 0.2), fx_swirl=3, **up),                                              # 5 over the top
        P((50, -40, 20), (40, -50, 25), (200, 210), (160, 170), lean=-4, lift=17, turn=-330,
          ball=("near", 0.0, -4.5), fx_swirl=4, **up),                                                    # 6 round again
        P((60, -40, 20), (40, -50, 25), (186, 196), (160, 170), lean=0, lift=17,
          ball=("near", 0.5, -4.5), **up),                                                                # 7 facing the rim, cocked
        P((50, -40, 25), (38, -50, 30), (128, 106), (100, 110), lean=10, lift=15, head_dx=-1,
          ball=("near", 3.0, -1.0), fx_flash=1),                                                          # 8 slam
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20),                                       # 9 land
    ]



# ---------------------------------------------------------------- celebrations (park mode)
# Dances loop; victory poses play once and end on the pose (events.hold is
# the frame to freeze on).
STAND_L = ((8, -4, 0), (-6, -2, 0))


def dance_two_step_frames():
    # side-to-side two-step with the arms swinging along
    keys = [
        P((6, -4, 0), (-4, -6, 4), (24, 100), (-14, 40), lean=4, bob=1),
        P((26, 2, -6), (-8, -12, 8), (48, 120), (-26, 30), lean=0, dx=1, head_dx=1),
        P((6, -4, 0), (-4, -6, 4), (24, 100), (-14, 40), lean=4, bob=1),
        P((-8, -12, 8), (26, 2, -6), (-26, 30), (48, 120), lean=0, dx=-1, head_dx=-1),
    ]
    return resample(keys, 8)


def dance_shimmy_frames():
    # fists at the chest, shoulders shimmying, knees bouncing
    keys = [
        P((14, -6, 0), (-6, -10, 4), (40, 150), (54, 140), lean=6, bob=1, shrug=1, dx=1),
        P((10, -8, 0), (-4, -12, 4), (48, 138), (44, 152), lean=2, bob=2, shrug=-1),
        P((14, -6, 0), (-6, -10, 4), (40, 150), (54, 140), lean=6, bob=1, shrug=1, dx=-1),
        P((10, -8, 0), (-4, -12, 4), (48, 138), (44, 152), lean=2, bob=2, shrug=-1),
    ]
    return resample(keys, 8)


def dance_robot_frames():
    # stiff, snapping arm positions, two frames each
    legs = dict(near_leg=(4, 0, 0), far_leg=(-4, 0, 0))
    poses = [
        P(**dict(legs, near_arm=(90, 90), far_arm=(-10, -10)), lean=0, head_dx=1),
        P(**dict(legs, near_arm=(0, 90), far_arm=(90, 90)), lean=0, head_dx=-1),
        P(**dict(legs, near_arm=(90, 0), far_arm=(0, 90)), lean=0, dx=1),
        P(**dict(legs, near_arm=(40, 130), far_arm=(90, 0)), lean=0, dx=-1, bob=1),
    ]
    return [dict(p) for p in poses for _ in range(2)]


def victory_flex_frames():
    # double-biceps flex
    return [
        dict(IDLE_POSE),
        P(*STAND_L, (40, 90), (60, 120), lean=0),
        P((14, -2, 0), (-12, -4, 0), (56, 108), (92, 178), lean=-4, shrug=1),
        P((16, -2, 0), (-14, -4, 0), (60, 116), (94, 184), lean=-6, shrug=2, bob=1),
        P((16, -2, 0), (-14, -4, 0), (60, 114), (94, 182), lean=-6, shrug=2),
    ]


def victory_arms_up_frames():
    # both arms raised in a V, chest out
    up = dict(arms_behind_head=True, reach=1.3, shrug=2)
    return [
        dict(IDLE_POSE),
        P(*STAND_L, (100, 150), (110, 160), lean=0),
        P((12, -2, 0), (-10, -4, 0), (146, 160), (190, 196), lean=-6, head_dy=-1, **up),
        P((12, -2, 0), (-10, -4, 0), (150, 164), (196, 202), lean=-8, head_dy=-1, **up),
        P((12, -2, 0), (-10, -4, 0), (148, 162), (194, 200), lean=-8, head_dy=-1, **up),
    ]


def victory_bow_frames():
    # a slow bow to the crowd, one arm across the waist, one behind the back
    return [
        dict(IDLE_POSE),
        P(*STAND_L, (30, 90), (-20, -30), lean=10),
        P((10, -6, 0), (-6, -4, 0), (40, 110), (-40, -70), lean=26),
        P((12, -8, 0), (-6, -6, 0), (50, 120), (-50, -80), lean=42),
        P((12, -8, 0), (-6, -6, 0), (50, 120), (-50, -80), lean=44),
    ]


def victory_cool_frames():
    # arms folded, leaning back, chin up
    return [
        dict(IDLE_POSE),
        P(*STAND_L, (40, 180), (50, 190), lean=0),
        P((10, -2, 0), (-12, -6, 0), (62, 262), (72, 272), lean=-4, head_dy=-1),
        P((10, -2, 0), (-12, -6, 0), (62, 262), (72, 272), lean=-6, head_dy=-1),
    ]


def victory_roar_frames():
    # wide stance, fists flexed down, head forward in a roar
    return [
        dict(IDLE_POSE),
        P((22, -8, 0), (-18, -24, 8), (30, 90), (40, 100), lean=8, bob=1),
        P((32, -12, 0), (-28, -40, 12), (40, 10), (50, 20), lean=14, bob=3, shrug=2, head_dx=1),
        P((34, -12, 0), (-30, -42, 12), (46, 6), (56, 16), lean=16, bob=3, shrug=3, head_dx=1),
        P((34, -12, 0), (-30, -42, 12), (44, 8), (54, 18), lean=16, bob=3, shrug=2, head_dx=1),
    ]


def air_guitar_frames():
    """Rock out: leaning back, far hand on the neck, near hand strumming,
    then a big windmill strum and a head-bang."""
    legs = [((30, -6, 0), (-26, -36, 12)), ((32, -10, 0), (-28, -40, 12))]
    fret = [(84, 104), (84, 104), (88, 110), (88, 110), (82, 100), (80, 98), (88, 110), (84, 104)]
    strum = [(30, 120), (40, 70), (30, 124), (40, 66), (96, 140), (128, 156), (70, 84), (36, 72)]
    lean = [-16, -18, -16, -20, -18, -22, -10, -16]
    bob = [1, 2, 1, 2, 1, 0, 3, 2]
    head = [0, 1, 0, 1, 0, -1, 1, 1]
    return [P(*legs[i % 2], strum[i], fret[i], lean=lean[i], bob=bob[i], head_dy=head[i], reach=1.1)
            for i in range(8)]


CELEBRATIONS = ["air_guitar", "dance_two_step", "dance_shimmy", "dance_robot", "victory_flex", "victory_arms_up",
                "victory_bow", "victory_cool", "victory_roar"]

DRIBBLE_STYLES = ["low", "high", "rhythm", "protect"]
SHOT_STYLES = ["quick", "high", "kick", "push"]
SIGNATURE_ANIMS = [
    ("run_glide", run_glide_frames, 17, True, {}),
    ("run_loose", run_loose_frames, 17, True, {}),
]
for _s in DRIBBLE_STYLES:
    _stand = globals()["dribble_%s_frames" % _s]
    _fps = {"low": 24, "high": 13.33}.get(_s, round(6 / 0.35, 2))
    SIGNATURE_ANIMS += [
        ("dribble_%s" % _s, _stand, _fps, True, {"bounce": 3}),
        ("dribble_%s_far" % _s, (lambda f: lambda: [swap_sides(p) for p in f()])(_stand), _fps, True,
         {"bounce": 3}),
        ("dribble_run_%s" % _s, (lambda k: lambda: _run_dribble(**k))(RUN_DRIBBLES[_s]),
         round(RUN_FRAMES / 0.70, 2), True, {"bounce": 3, "bounce2": 9}),
        ("dribble_run_%s_far" % _s, (lambda k: lambda: _run_dribble(far_hand=True, **k))(RUN_DRIBBLES[_s]),
         round(RUN_FRAMES / 0.70, 2), True, {"bounce": 3, "bounce2": 9}),
    ]
for _s in SHOT_STYLES:
    _base = globals()["shoot_%s_frames" % _s]
    _fps = 15 if _s == "quick" else 12
    _ev = {"gather": 0, "rise": 2, "release": 4}
    SIGNATURE_ANIMS += [
        ("shoot_%s" % _s, _base, _fps, False, _ev),
        ("shoot_%s_pullup" % _s, (lambda b: lambda: shoot_pullup_frames(b()))(_base), _fps, False, _ev),
        ("shoot_%s_fade" % _s, (lambda b: lambda: shoot_fade_frames(b()))(_base), _fps, False, _ev),
    ]
SIGNATURE_ANIMS += [
    ("dance_two_step", dance_two_step_frames, 8, True, {}),
    ("air_guitar", air_guitar_frames, 10, True, {}),
    ("dance_shimmy", dance_shimmy_frames, 10, True, {}),
    ("dance_robot", dance_robot_frames, 8, True, {}),
    ("victory_flex", victory_flex_frames, 8, False, {"hold": 4}),
    ("victory_arms_up", victory_arms_up_frames, 8, False, {"hold": 4}),
    ("victory_bow", victory_bow_frames, 6, False, {"hold": 4}),
    ("victory_cool", victory_cool_frames, 7, False, {"hold": 3}),
    ("victory_roar", victory_roar_frames, 8, False, {"hold": 4}),
    ("layup_reverse", layup_reverse_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("layup_scoop", layup_scoop_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("layup_floater", layup_floater_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 3}),
    ("dunk_reverse", dunk_reverse_frames, 11, False, {"gather": 0, "takeoff": 2, "dunk": 5}),
    ("dunk_two_hand", dunk_two_hand_frames, 12, False, {"gather": 0, "takeoff": 2, "dunk": 4}),
    ("dunk_cradle", dunk_cradle_frames, 11, False, {"gather": 0, "takeoff": 2, "dunk": 6}),
    ("dunk_360_windmill", dunk_360_windmill_frames, 13, False, {"gather": 0, "takeoff": 2, "spin": 3, "dunk": 8}),
]

# ---------------------------------------------------------------- dribble-button moves
# Over-the-top dribble moves for the dribble button: wide, low ball whips the
# camera can't miss, then an explosive take-off. A pose's "fx_burst" (+1 =
# taking off forward, -1 = backward) turns on the take-off effects; the ball
# slash is drawn wherever the ball whips between frames (see move_fx).

def _run_far0():
    return P(RUN_LEG[0], RUN_LEG[4], RUN_ARM[4], (32, 72), lean=16, ball=("far", 1.5, 4.5, -1))


def _run_near0():
    return P(RUN_LEG[0], RUN_LEG[4], (32, 72), RUN_ARM[4], lean=16, ball=("near", 1.5, 4.5, 1))


def move_cross_up_frames():
    """Big crossover, near hand to far hand: a wide, low whip across the front
    and an explosive first step. Cuts up the screen like crossover_up."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        # wind up: ball yanked back by the near hip, long stance
        P((42, -8, 0), (-26, -52, 20), (-34, 4), (40, 80), lean=22, bob=2, ball=("near", -0.5, 2.5, 1)),
        # the whip: ball slung low across the front, way out past the toes
        P((46, -6, 0), (-28, -56, 22), (66, 50), (52, 60), lean=30, bob=2, ball=("hip", 19, 9, 0.3)),
        # it hits the floor way out front
        P((46, -6, 0), (-28, -56, 22), (52, 30), (60, 50), lean=32, bob=2, ball=("ground", 18, 0, -0.3)),
        # far hand snatches it and rips it back to his hip; near arm flies forward for balance
        P((30, -14, 0), (-6, -40, 18), (54, 80), (-22, 8), lean=30, bob=2, ball=("far", -0.5, 3.0, -0.8)),
        # BURST: near leg drives off the floor, far knee up, body flat out
        P((-40, -62, 42), (72, -8, 0), (68, 104), (12, 40), lean=38, bob=1, dx=1,
          ball=("far", 1.5, 5.0, -1), fx_burst=1),
        # second stride, still exploding
        P((64, -18, 0), (-34, -60, 38), (-32, 8), (30, 46), lean=32, dx=1,
          ball=("hip", 14, 9, -1), fx_burst=1),
        _run_far0(),
    ]


def move_cross_down_frames():
    """Big crossover back from the far hand to the near hand (cuts down the screen)."""
    return [swap_sides(p) for p in move_cross_up_frames()]


def move_double_cross_frames():
    """Double crossover: near to far and straight back to near (the defender
    bites on the first one), then the take-off. Keeps the near hand."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        P((44, -6, 0), (-26, -54, 20), (66, 50), (52, 60), lean=28, bob=2, ball=("hip", 19, 9, 0.3)),
        P((44, -6, 0), (-26, -54, 20), (52, 30), (56, 52), lean=30, bob=2, ball=("ground", 18, 0, -0.3)),
        # far hand rips it back to his hip and sells the cut up the screen
        P((20, -20, 0), (10, -34, 10), (50, 76), (-22, 8), lean=26, bob=2, ball=("far", -0.5, 3.0, -0.8)),
        # ...and whips it straight back out across the front
        P((44, -6, 0), (-26, -54, 20), (54, 56), (66, 50), lean=30, bob=2, ball=("hip", 19, 9, -0.2)),
        P((44, -6, 0), (-26, -54, 20), (52, 30), (52, 30), lean=32, bob=2, ball=("ground", 18, 0, 0.3)),
        P((6, -40, 18), (30, -14, 0), (-22, 8), (50, 76), lean=30, bob=2, ball=("near", -0.5, 3.0, 0.8)),
        P((72, -8, 0), (-40, -62, 42), (12, 40), (68, 104), lean=38, bob=1, dx=1,
          ball=("near", 1.5, 5.0, 1), fx_burst=1),
        P((-34, -60, 38), (64, -18, 0), (30, 46), (-32, 8), lean=32, dx=1,
          ball=("hip", 14, 9, 1), fx_burst=1),
        _run_near0(),
    ]


def move_double_cross_far_frames():
    return [swap_sides(p) for p in move_double_cross_frames()]


def move_hesi_burst_frames():
    """Hesitation and go: stand up tall like he's pulling up, freeze, then
    drop the shoulder and explode past. Keeps the near hand."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        # rise up, ball held high on the hip, eyes up at the rim
        P((10, -6, 0), (-8, -10, 4), (24, 96), (40, 110), lean=0, ball=("near", 1.0, 2.0, 1)),
        P((10, -6, 0), (-8, -10, 4), (26, 100), (44, 116), lean=-2, ball=("near", 1.0, 2.0, 1)),
        # drop the shoulder: ball pushed way out ahead
        P((46, -8, 0), (-30, -58, 24), (64, 40), (20, 50), lean=32, bob=2, ball=("hip", 17, 9, 1)),
        P((-40, -62, 42), (72, -8, 0), (60, 30), (60, 100), lean=38, bob=1, dx=1,
          ball=("ground", 17, 0, 1), fx_burst=1),
        P((64, -18, 0), (-34, -60, 38), (40, 50), (-30, 10), lean=32, dx=1,
          ball=("hip", 15, 8, 1), fx_burst=1),
        _run_near0(),
    ]


def move_hesi_burst_far_frames():
    return [swap_sides(p) for p in move_hesi_burst_frames()]


def move_stepback_frames():
    """Jab forward, then a big hop backward to create space: the take-off
    effects stream out in front, because he's flying back."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        # hard jab step forward, ball low
        P((58, -12, 0), (-20, -40, 14), (40, 50), (40, 80), lean=28, bob=2, ball=("hip", 13, 9, 1)),
        # push back off the jab foot, ball snatched into the hip
        P((36, -30, 0), (-4, -22, 6), (10, 70), (30, 90), lean=-6, bob=-2, dx=-1,
          ball=("near", 1.0, 3.0, 1), fx_burst=-1),
        P((24, -24, 0), (6, -16, 4), (14, 80), (34, 96), lean=-4, bob=-1, dx=-2,
          ball=("near", 1.0, 3.0, 1), fx_burst=-1),
        # land wide and balanced, ball ready
        P((22, -16, 0), (-14, -30, 10), (20, 90), (36, 104), lean=4, bob=1, dx=-2, ball=("near", 1.0, 2.5, 1)),
        P((14, -8, 0), (-10, -16, 6), (22, 96), (38, 110), lean=2, dx=-2, ball=("near", 1.0, 2.0, 1)),
    ]


def move_stepback_far_frames():
    return [swap_sides(p) for p in move_stepback_frames()]


# ---- the colored combo moves
def move_hesi_cross_up_frames():
    """Hesitation into the big crossover and the drive (blue). Near hand to far hand."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        P((10, -6, 0), (-8, -10, 4), (24, 96), (40, 110), lean=0, ball=("near", 1.0, 2.0, 1)),
        P((10, -6, 0), (-8, -10, 4), (26, 100), (44, 116), lean=-2, ball=("near", 1.0, 2.0, 1)),
        P((46, -6, 0), (-28, -56, 22), (66, 50), (52, 60), lean=30, bob=2, ball=("hip", 19, 9, 0.3)),
        P((46, -6, 0), (-28, -56, 22), (52, 30), (60, 50), lean=32, bob=2, ball=("ground", 18, 0, -0.3)),
        P((30, -14, 0), (-6, -40, 18), (54, 80), (-22, 8), lean=30, bob=2, ball=("far", -0.5, 3.0, -0.8)),
        P((-40, -62, 42), (72, -8, 0), (68, 104), (12, 40), lean=38, bob=1, dx=1,
          ball=("far", 1.5, 5.0, -1), fx_burst=1),
        P((64, -18, 0), (-34, -60, 38), (-32, 8), (30, 46), lean=32, dx=1, ball=("hip", 14, 9, -1), fx_burst=1),
        _run_far0(),
    ]


def move_hesi_cross_down_frames():
    return [swap_sides(p) for p in move_hesi_cross_up_frames()]


def move_legs_triple_up_frames():
    """Through the legs three times (near, far, near), then the take-off (red).
    Ends in the far hand."""
    wide = dict(near_leg=(36, -6, 0), far_leg=(-28, -30, 10))

    def through(from_far):
        a = [P(**wide, near_arm=(30, 40), far_arm=(40, 85), lean=22, bob=2, ball=("hip", 5, 10, 0.5)),
             P(**wide, near_arm=(20, 30), far_arm=(25, 50), lean=24, bob=2, ball=("ground", 1, 0, 0), fx_pop=1),
             P(**wide, near_arm=(35, 75), far_arm=(15, 40), lean=22, bob=2, ball=("far", 1.0, 4.5, -0.7))]
        return [swap_sides(p, legs=False) for p in a] if from_far else a
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        *through(False), *through(True), *through(False),
        P((-40, -62, 42), (72, -8, 0), (68, 104), (12, 40), lean=38, bob=1, dx=1,
          ball=("far", 1.5, 5.0, -1), fx_burst=1),
        P((64, -18, 0), (-34, -60, 38), (-32, 8), (30, 46), lean=32, dx=1, ball=("hip", 14, 9, -1), fx_burst=1),
        _run_far0(),
    ]


def move_legs_triple_down_frames():
    return [swap_sides(p) for p in move_legs_triple_up_frames()]


def move_behind_back_up_frames():
    """Big behind-the-back, near hand to far hand, then dribble away (purple)."""
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        # swing it way back
        P((30, -12, 0), (-20, -40, 15), (-50, 10), (40, 90), lean=18, bob=1, ball=("hip", -10, 5, 0.3)),
        # wrapped round behind the back
        P((32, -12, 0), (-22, -42, 16), (-50, -10), (20, 60), lean=20, bob=2,
          ball=("hip", -6, 10, -0.5), fx_behind=1),
        # pops out on the far side, bouncing out front
        P((34, -10, 0), (-24, -44, 16), (-10, 40), (40, 50), lean=22, bob=2, ball=("ground", 9, 0, -0.7), fx_behind=1),
        P((24, -14, 0), (-16, -36, 12), (35, 80), (34, 60), lean=20, ball=("far", 1.5, 5.0, -1)),
        P((-40, -62, 42), (72, -8, 0), (68, 104), (12, 40), lean=36, bob=1, dx=1,
          ball=("far", 1.5, 5.0, -1), fx_burst=1),
        P((64, -18, 0), (-34, -60, 38), (-32, 8), (30, 46), lean=30, dx=1, ball=("hip", 14, 9, -1), fx_burst=1),
        _run_far0(),
    ]


def move_behind_back_down_frames():
    return [swap_sides(p) for p in move_behind_back_up_frames()]


def move_spin_frames():
    """Spin move (green): a full 360 in 3D. He plants, turns to the camera,
    shows his back on the way round and explodes out the way he was going.
    `turn` rotates the body within the frame (degrees, added to the facing),
    so the spin works at every facing and needs no sprite flip."""
    tuck = dict(near_arm=(30, 110), far_arm=(40, 120))
    return [
        P((26, -12, 0), (-16, -36, 12), (30, 70), (40, 90), lean=18, bob=1, ball=("near", 1.5, 4.5, 1)),
        # plant hard on the lead foot, ball pulled into the hip
        P((40, -4, 0), (-24, -40, 14), (20, 50), (-30, 10), lean=12, bob=2, ball=("hip", 6, 6, 1), fx_swirl=1),
        # turning toward the camera
        P((20, -14, 0), (-10, -22, 6), **tuck, lean=6, bob=2, ball=("hip", 5, 5, 1), turn=-70, fx_swirl=2),
        # facing back the way he came
        P((20, -16, 0), (-14, -26, 8), (60, 100), (-20, 20), lean=10, bob=2, ball=("hip", 7, 6, 1),
          turn=-160, fx_swirl=3),
        # back to the camera
        P((14, -12, 0), (-8, -18, 4), **tuck, lean=6, bob=2, ball=("hip", 5, 5, 1), turn=-250, fx_swirl=4),
        # whipping back round to face the way he's going
        P((14, -12, 0), (-10, -20, 6), (40, 80), (30, 100), lean=10, bob=2, ball=("hip", 7, 5, 1),
          turn=-320, fx_swirl=5),
        # out of it: long step through, ball shoved out front
        P((44, 10, -8), (-30, -60, 30), (60, 40), (-20, 60), lean=28, bob=1, dx=2,
          ball=("ground", 15, 0, 1), fx_burst=1),
        P((-34, -60, 38), (64, -18, 0), (30, 50), (-24, 56), lean=32, dx=2, ball=("hip", 14, 8, 1), fx_burst=1),
        _run_near0(),
    ]


def move_spin_far_frames():
    return [swap_sides(p) for p in move_spin_frames()]


# ---------------------------------------------------------------- flashy shots, layups and passes
# More moves with the dribble-button effects (a colored ball slash, after-
# images, speed lines), each in its own color (SHOT_FLASH), plus a starburst
# where the ball leaves his hand (fx_flash). fx_dir turns the take-off trail
# (degrees off the facing) for steps toward or away from the camera.

def _shot_tail(base, leans, dxs, flash_at=2, burst=(0, 1), kick=None):
    """The jumper from rise to landing (shoot_frames 2..7) with new leans and drift."""
    out = []
    for i, (lean, dx) in enumerate(zip(leans, dxs)):
        p = dict(base[2 + i], lean=lean, dx=dx)
        if i in burst:
            p["fx_burst"] = -1 if dx < 0 else 1
        if i == flash_at:
            p["fx_flash"] = 1
        if kick and i in kick:
            p["near_leg"] = kick[i]
        out.append(p)
    return out


def shot_mid_fade_frames():
    """Mid-range fadeaway: hard jab, gather, and rise leaning way back,
    drifting away from the basket with the trail streaming out in front."""
    base = shoot_frames()
    return [
        dict(DRIBBLE_POSE),
        P((58, -12, 0), (-20, -40, 14), (40, 50), (40, 80), lean=28, bob=2, ball=("hip", 13, 9, 1)),   # 1 jab
        dict(base[0], dx=-1),                                                                     # 2 gather
        dict(base[1], dx=-1),                                                                     # 3 dip
    ] + _shot_tail(base, (-10, -18, -24, -20, -12, -4), (-2, -3, -5, -6, -7, -7),
                   kick={4: (26, 10, 10)})                                                        # rise 4, release 6


def shot_kick_fade_frames():
    """Leg-kick fade: up off both feet, fading back, the near leg kicking
    out at the defender as the ball goes."""
    base = shoot_frames()
    return [
        dict(DRIBBLE_POSE),
        dict(base[0]),                                                                            # 1 gather
        dict(base[1]),                                                                            # 2 dip
    ] + _shot_tail(base, (-8, -14, -20, -16, -10, -4), (-1, -2, -3, -4, -5, -5),
                   kick={1: (70, -20, 10), 2: (88, -4, 5), 3: (84, -6, 5)})                       # rise 3, release 5


def shot_turnaround_fade_frames():
    """Back to the basket on the dribble, a 3D turnaround through the front
    (spinning to face the rim) and a fadeaway out of it."""
    base = shoot_frames()
    return [
        P((22, -14, 0), (-14, -34, 12), (30, 70), (40, 90), lean=12, turn=180,
          ball=("near", 1.5, 4.5, 1)),                                                            # 0 backing in
        dict(base[0], turn=230, lean=-4),                                                         # 1 gather, pivot
        dict(base[0], turn=280, lean=-8, fx_swirl=2),                                             # 2 round through the front
        dict(base[1], turn=330, dx=-1, fx_swirl=4),                                               # 3 squared up, dip
    ] + _shot_tail(base, (-10, -16, -22, -18, -10, -4), (-2, -3, -4, -5, -6, -6))                # rise 4, release 6


def shot_stepback_three_frames():
    """Step-back three: jab, a big hop back behind the line, gather and a
    deep jumper. Drifts about 5 art px back (move him there in the sim)."""
    base = shoot_frames()
    return [
        dict(DRIBBLE_POSE),
        P((58, -12, 0), (-20, -40, 14), (40, 50), (40, 80), lean=28, bob=2, ball=("hip", 13, 9, 1)),   # 1 jab
        P((36, -30, 0), (-4, -22, 6), (20, 120), (30, 110), lean=-6, bob=-2, dx=-2,
          ball=("near", 2.5, 0.0), fx_burst=-1),                                                  # 2 hop back
        P((24, -24, 0), (6, -16, 4), (20, 135), (28, 120), lean=-4, bob=-3, dx=-4,
          ball=("near", 3.0, -1.0), fx_burst=-1),                                                 # 3 flying back
        dict(base[0], dx=-5),                                                                     # 4 land, gather
        dict(base[1], dx=-5),                                                                     # 5 dip
    ] + _shot_tail(base, (-4, 0, 0, 0, -2, -12), (-5, -5, -5, -5, -5, -5), burst=())             # rise 6, release 8


def shot_sidestep_three_frames():
    """Side-step three: jab, a big hop sideways (toward the camera, 3D) to
    get off the defender, then the jumper."""
    base = shoot_frames()
    return [
        dict(DRIBBLE_POSE),
        P((58, -12, 0), (-20, -40, 14), (40, 50), (40, 80), lean=26, bob=2, turn=20,
          ball=("hip", 13, 9, 1)),                                                                # 1 jab
        P((30, -40, 10), (-30, -40, 10), (20, 120), (30, 110), lean=2, bob=-3, turn=-60,
          ball=("near", 2.5, 0.0), fx_burst=1, fx_dir=-90),                                       # 2 hop sideways
        P((20, -30, 6), (-22, -34, 8), (20, 135), (28, 120), lean=0, bob=-2, turn=-40,
          ball=("near", 3.0, -1.0), fx_burst=1, fx_dir=-90),                                      # 3 landing wide
        dict(base[0], turn=-15),                                                                  # 4 gather, square up
        dict(base[1]),                                                                            # 5 dip
    ] + _shot_tail(base, (-4, 0, 0, 0, -2, -12), (0, 0, 0, 0, 0, 0), burst=())                   # rise 6, release 8


def layup_euro_flash_frames():
    """Big euro step: one long step toward the camera, then back across
    the other way (3D), and up for the layup."""
    lay = layup_frames()
    return [
        dict(lay[0]),                                                                             # 0 gather
        P((50, 20, -8), (-30, -56, 34), (15, 140), (25, 125), lean=12, turn=-45, dx=1,
          ball=("near", 3.0, -1.5, 0.6), fx_burst=1, fx_dir=-90),                                 # 1 step one way
        P((-26, -50, 30), (56, 24, -10), (40, 120), (10, 130), lean=20, bob=1, turn=40, dx=2,
          ball=("far", 3.0, -1.0, -0.6), fx_burst=1, fx_dir=90),                                  # 2 back across
        dict(lay[2], dx=3, fx_burst=1),                                                           # 3 take-off
        dict(lay[3], dx=4),
        dict(lay[4], dx=4, fx_flash=1),                                                           # 5 release
        dict(lay[6], dx=4),
        dict(lay[7], dx=4),
    ]


def layup_spin_frames():
    """Spin layup: plants, a full 360 in 3D with the swirl, and up."""
    lay = layup_frames()
    tuck = dict(near_arm=(30, 120), far_arm=(40, 125))
    return [
        dict(lay[0]),                                                                             # 0 gather
        P((40, -10, 0), (-20, -40, 14), **tuck, lean=10, bob=2, dx=1, ball=("near", 3.0, -1.0), fx_swirl=1),  # 1 plant
        P((20, -14, 0), (-10, -22, 6), **tuck, lean=6, bob=2, dx=2, turn=-90, ball=("near", 3.0, -1.0), fx_swirl=2),
        P((20, -16, 0), (-14, -26, 8), **tuck, lean=6, bob=2, dx=3, turn=-180, ball=("near", 3.0, -1.0), fx_swirl=3),
        P((14, -12, 0), (-8, -18, 4), **tuck, lean=6, bob=2, dx=3, turn=-270, ball=("near", 3.0, -1.0), fx_swirl=4),
        dict(lay[2], dx=4, fx_swirl=5),                                                           # 5 take-off
        dict(lay[3], dx=5),
        dict(lay[4], dx=5, fx_flash=1),                                                           # 7 release
        dict(lay[6], dx=5),
        dict(lay[7], dx=5),
    ]


def layup_double_clutch_frames():
    """Double clutch: up with the ball high, pulls it down in the air as
    the shot blocker flies by, switches to the far hand and lays it in."""
    lay = layup_frames()
    return [
        dict(lay[0]), dict(lay[1]),                                                               # 0 gather, 1 step
        dict(lay[2], fx_burst=1),                                                                 # 2 take-off
        P((88, 5, 5), (-4, -24, 35), (150, 175), (100, 150), lean=-2, lift=9, dx=1,
          ball=("near", 1.0, -5.0), fx_burst=1),                                                  # 3 ball up high (fake)
        P((84, 0, 10), (-6, -26, 30), (30, 140), (40, 130), lean=8, lift=12, dx=2,
          ball=("between", 1.5, -0.5, 0)),                                                        # 4 clutch: pulled down
        P((80, 0, 10), (-4, -26, 30), (40, 110), (90, 150), lean=4, lift=12, dx=2,
          ball=("far", 2.0, -2.0, -0.8)),                                                         # 5 switch hands
        P((70, -6, 10), (-4, -24, 30), (60, 90), (130, 155), lean=0, lift=10, dx=3,
          ball=("far", 2.0, -4.0, -0.8), fx_flash=1),                                             # 6 release, far hand
        P((40, -8, 15), (4, -16, 20), (50, 80), (110, 120), lean=2, lift=5, dx=3),
        dict(lay[7], dx=3),
    ]


def layup_reverse_flash_frames():
    """Reverse layup: under the rim in 3D and flipped back up over the head
    off the glass. Ends facing the other way (flipAt: the turn finishes
    mirrored)."""
    lay = layup_frames()
    return [
        dict(lay[0]), dict(lay[1]),                                                               # 0 gather, 1 step
        dict(lay[2], dx=2, turn=-30, fx_burst=1),                                                 # 2 take-off
        P((86, 0, 10), (-6, -24, 35), (172, 196), (-50, -30), lean=-8, dx=4, lift=9, turn=-70,
          ball=("near", 0.0, -4.5), arms_behind_head=True, fx_burst=1),                           # 3 floating under
        P((80, -4, 10), (-4, -24, 35), (206, 220), (-60, -40), lean=-12, dx=5, lift=11, turn=-110,
          ball=("near", -2.5, -3.5)),                                                             # 4 up and back over the head
        # 5 on: drawn facing the new way (flipAt)
        P((60, -12, 10), (-4, -20, 30), (222, 240), (-50, -30), lean=-10, dx=-5, lift=10, turn=-30,
          ball=("near", -3.0, -4.0), fx_flash=1, fx_reset=1),                                     # 5 release off the glass
        P((30, -10, 15), (0, -14, 20), (170, 190), (-20, 0), lean=-4, dx=-5, lift=4, turn=-10),
        P((34, -10, 0), (-20, -26, 8), (40, 80), (10, 40), lean=8, dx=-5),                        # 7 land
    ]


def layup_teardrop_frames():
    """Teardrop floater: early one-foot take-off and a soft, sky-high
    push off the fingertips."""
    lay = layup_frames()
    return [
        dict(lay[0]), dict(lay[1]),                                                               # 0 gather, 1 step
        P((60, -10, 10), (-12, -20, 30), (90, 150), (80, 140), lean=2, lift=3, ball=("near", 1.5, -3.5),
          fx_burst=1),                                                                            # 2 take-off, early
        P((70, -6, 10), (-8, -22, 30), (150, 172), (110, 150), lean=-2, lift=7, dx=1,
          ball=("near", 0.5, -5.0)),                                                              # 3 ball up soft
        P((70, -6, 10), (-8, -22, 30), (165, 178), (110, 150), lean=-4, lift=8, dx=1,
          ball=("near", 0.5, -6.0), fx_flash=1),                                                  # 4 release, fingertips
        P((50, -10, 10), (0, -20, 25), (160, 150), (90, 120), lean=-2, lift=6, dx=2),             # 5 wrist flicked
        dict(lay[6], dx=2),
        dict(lay[7], dx=2),
    ]


def pass_behind_back_frames():
    """Behind-the-back pass: wraps the ball round his back and whips it out
    the far side, ahead of him."""
    return [
        P((22, -6, 0), (-12, -26, 8), (20, 100), (30, 110), lean=12, ball=("near", 2.5, 0.5)),   # 0 ball at the hip
        P((30, -10, 0), (-18, -36, 12), (-50, 10), (30, 80), lean=14, bob=1,
          ball=("hip", -10, 5, 0.3)),                                                             # 1 swing it back
        P((34, -10, 0), (-22, -40, 14), (-50, -20), (20, 60), lean=16, bob=1,
          ball=("hip", -6, 9, -0.6), fx_behind=1),                                                # 2 round the back
        P((36, -8, 0), (-22, -42, 16), (-30, -60), (30, 60), lean=18, bob=1,
          ball=("hip", 10, 6, -1), fx_behind=1, fx_flash=1),                                      # 3 whipped out: release
        P((30, -8, 0), (-18, -36, 12), (-20, -70), (40, 70), lean=16),                            # 4 hand wrapped round
        P((22, -6, 0), (-12, -26, 8), (10, 60), (20, 60), lean=10),
        dict(IDLE_POSE),
    ]


def pass_no_look_frames():
    """No-look: he stares and turns one way, sells it with his head and
    shoulders, and slings it back the other way across his body. The ball
    goes opposite to his facing (behind him)."""
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("near", 3.0, -1.5)),  # 0 hold
        P((34, 8, -4), (-16, -36, 16), (60, 120), (50, 110), lean=16, turn=25, head_dx=2,
          ball=("near", 3.5, -1.5)),                                                              # 1 the look: all in one way
        P((34, 8, -4), (-16, -36, 16), (30, 100), (40, 100), lean=14, turn=20, head_dx=2,
          ball=("near", 1.0, 0.0)),                                                               # 2 ball dropping to the hip
        P((30, 6, -4), (-14, -34, 14), (-50, -20), (40, 90), lean=12, turn=15, head_dx=2,
          ball=("hip", -12, 3, 0.4), fx_flash=1),                                                 # 3 slung back: release
        P((28, 4, -4), (-12, -30, 12), (-60, -40), (40, 90), lean=12, turn=10, head_dx=2),        # 4 follow-through, still looking away
        P((22, -4, 0), (-10, -24, 8), (10, 50), (20, 60), lean=8, head_dx=1),
        dict(IDLE_POSE),
    ]


def pass_alley_oop_frames():
    """Alley-oop lob: dips with two hands and floats it high toward the rim."""
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("between", 1.5, -1.0, 0)),  # 0 hold
        P((44, -16, 0), (36, -22, 0), (20, 60), (26, 60), lean=16, bob=2, ball=("between", 1.0, 1.5, 0)),  # 1 dip
        P((14, -6, 0), (6, -10, 0), (110, 150), (104, 146), lean=0, ball=("between", 1.5, -4.0, 0)),  # 2 lift
        P((8, -4, 0), (4, -6, 0), (150, 170), (146, 166), lean=-4, ball=("between", 2.5, -6.0, 0),
          fx_flash=1),                                                                            # 3 release, high
        P((8, -4, 0), (4, -6, 0), (150, 160), (146, 156), lean=-4),                               # 4 follow-through
        P((14, -6, 0), (6, -10, 0), (60, 90), (56, 86), lean=0, head_dy=-1),                       # 5 watching it
        dict(IDLE_POSE),
    ]


def pass_whip_frames():
    """One-hand whip: winds it back by the hip and fires a bullet."""
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("near", 3.0, -1.5)),  # 0 hold
        P((22, -8, 0), (-12, -26, 8), (-40, 30), (40, 110), lean=6, ball=("hip", -9, 2, 1)),     # 1 wind it back
        P((46, -4, 0), (-20, -40, 16), (50, 80), (30, 60), lean=18, dx=1,
          ball=("near", 4.0, -0.5), fx_burst=1),                                                  # 2 step and fire
        P((48, -2, 0), (-22, -44, 18), (88, 92), (20, 40), lean=22, dx=1,
          ball=("near", 6.0, -1.0), fx_flash=1, fx_burst=1),                                      # 3 release
        P((48, -2, 0), (-22, -44, 18), (96, 80), (10, 30), lean=24, dx=1),                        # 4 follow-through
        P((30, -6, 0), (-14, -30, 10), (40, 60), (20, 50), lean=12),
        dict(IDLE_POSE),
    ]


SHOT_FLASH = {"shot_mid_fade": "purple", "shot_kick_fade": "pink", "shot_turnaround_fade": "cyan",
              "shot_stepback_three": "yellow", "shot_sidestep_three": "orange",
              "layup_euro_flash": "green", "layup_spin": "purple", "layup_double_clutch": "blue",
              "layup_reverse_flash": "red", "layup_teardrop": "cyan",
              "pass_behind_back": "purple", "pass_no_look": "blue", "pass_alley_oop": "yellow",
              "pass_whip": "red"}
FANCY_PASSES = ("pass_behind_back", "pass_no_look", "pass_alley_oop", "pass_whip")


# ---- alley-oops: a lob pass and a finish caught in the air. The finisher
# runs in without the ball, catches it at `catch` (a flash on the ball) and
# throws it down at `dunk` (the app's dunk splash). Time the lob to land in
# his hands on the catch frame.
OOP_UP = dict(arms_behind_head=True, reach=1.3, shrug=3)


def _oop_rise(burst_color_frames=True):
    """Run in, plant on two feet and explode up with both arms reaching (no ball yet)."""
    return [
        P(RUN_LEG[0], RUN_LEG[4], RUN_ARM[0], RUN_ARM[4], lean=16),                               # 0 running in
        P((64, -18, 0), (58, -22, 0), (-30, 10), (-36, 6), lean=26, bob=1, dx=1),                  # 1 plant, arms back
        P((6, -2, 45), (-4, -8, 50), (140, 165), (136, 160), lean=6, lift=4, dx=2, fx_burst=1),   # 2 explode up, reaching
    ]


def oop_dunk_one_hand_frames():
    """Catches it one-handed way above the rim, cocks it back and flushes it."""
    return _oop_rise() + [
        P((30, -20, 25), (18, -28, 30), (176, 182), (130, 150), lean=-2, lift=13, dx=3,
          ball=("near", 0.5, -5.0), fx_flash=1, fx_burst=1, **OOP_UP),                            # 3 catch
        P((50, -40, 20), (38, -50, 25), (215, 200), (120, 140), lean=-8, lift=16, dx=4,
          ball=("near", -2.0, -2.5, 0.3), **OOP_UP),                                              # 4 cocked back
        P((50, -40, 25), (38, -50, 30), (130, 110), (100, 110), lean=8, lift=15, dx=5, head_dx=-1,
          ball=("near", 3.0, -1.0)),                                                              # 5 flush
        P((50, -40, 25), (38, -50, 30), (160, 150), (100, 110), lean=6, lift=13, dx=5),            # 6 hanging
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20, dx=5),                          # 7 land
    ]


def oop_dunk_two_hand_frames():
    """Two hands on the catch, brought back behind the head and hammered down."""
    return _oop_rise() + [
        P((30, -20, 25), (18, -28, 30), (172, 186), (178, 190), lean=-2, lift=13, dx=3,
          ball=("between", 0.0, -4.5, 0), fx_flash=1, fx_burst=1, **OOP_UP),                      # 3 catch
        P((60, -50, 20), (48, -60, 25), (215, 200), (222, 205), lean=-10, lift=16, dx=4,
          ball=("between", -2.0, -2.5, 0), **OOP_UP),                                             # 4 cocked behind the head
        P((50, -40, 25), (38, -50, 30), (132, 112), (126, 106), lean=10, lift=15, dx=5, head_dx=-1,
          ball=("between", 2.0, -1.0)),                                                           # 5 hammer
        P((50, -40, 25), (38, -50, 30), (160, 150), (156, 146), lean=8, lift=13, dx=5),            # 6 hanging on
        P((62, -20, 0), (56, -26, 0), (40, 70), (30, 60), lean=22, dx=5),                          # 7 land
    ]


def oop_dunk_windmill_frames():
    """Catches it high, brings it down and round in a full windmill, slams it."""
    return _oop_rise() + [
        P((30, -20, 25), (18, -28, 30), (176, 182), (130, 150), lean=-2, lift=13, dx=3,
          ball=("near", 0.5, -5.0), fx_flash=1, fx_burst=1, **OOP_UP),                            # 3 catch
        P((40, -30, 20), (28, -40, 25), (90, 95), (130, 150), lean=2, lift=15, dx=3,
          ball=("near", 3.5, -0.5)),                                                              # 4 down in front
        P((50, -30, 20), (36, -40, 25), (-50, -30), (130, 150), lean=2, lift=16, dx=4,
          ball=("near", -1.0, 2.0)),                                                              # 5 round the bottom
        P((50, -30, 20), (36, -40, 25), (235, 225), (150, 160), lean=0, lift=16, dx=4,
          ball=("near", -1.5, -2.0, 0.2), **OOP_UP),                                              # 6 over the top
        P((50, -40, 25), (38, -50, 30), (130, 110), (100, 110), lean=6, lift=15, dx=5, head_dx=-1,
          ball=("near", 3.0, -1.0)),                                                              # 7 slam
        P((58, -18, 0), (50, -24, 0), (40, 70), (30, 60), lean=20, dx=5),                          # 8 land
    ]


def oop_dunk_360_frames():
    """Catches it with two hands, spins a full 360 in the air (3D, the swirl)
    and throws it down."""
    spin = dict(near_arm=(150, 170), far_arm=(146, 166), lift=15, **OOP_UP)
    return _oop_rise() + [
        P((30, -20, 25), (18, -28, 30), (172, 186), (178, 190), lean=-2, lift=13, dx=3,
          ball=("between", 0.0, -4.5, 0), fx_flash=1, fx_burst=1, **OOP_UP),                      # 3 catch
        P((40, -30, 20), (28, -40, 25), lean=0, dx=3, turn=-90, ball=("between", 0.0, -4.0, 0), fx_swirl=1, **spin),
        P((40, -30, 20), (28, -40, 25), lean=0, dx=4, turn=-180, ball=("between", 0.0, -4.0, 0), fx_swirl=3, **spin),
        P((40, -30, 20), (28, -40, 25), lean=0, dx=4, turn=-270, ball=("between", 0.0, -4.0, 0), fx_swirl=5, **spin),
        P((50, -40, 25), (38, -50, 30), (132, 112), (126, 106), lean=10, lift=15, dx=5, head_dx=-1,
          ball=("between", 2.0, -1.0)),                                                           # 7 slam, all the way round
        P((50, -40, 25), (38, -50, 30), (160, 150), (156, 146), lean=8, lift=13, dx=5),            # 8 hanging on
        P((62, -20, 0), (56, -26, 0), (40, 70), (30, 60), lean=22, dx=5),                          # 9 land
    ]


def pass_oop_flip_frames():
    """One-hand flip lob on the move: scooped up off the hip and floated."""
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("near", 3.0, -1.5)),  # 0 hold
        P((40, -6, 0), (-20, -40, 14), (10, 40), (30, 90), lean=16, bob=1, ball=("near", 2.0, 3.0)),  # 1 down to the hip
        P((36, -6, 0), (-18, -36, 12), (90, 130), (30, 80), lean=10, ball=("near", 2.5, -2.0)),  # 2 scoop up
        P((30, -6, 0), (-16, -32, 10), (150, 168), (30, 70), lean=4, ball=("near", 1.5, -5.0),
          fx_flash=1),                                                                            # 3 release, floated
        P((26, -6, 0), (-14, -28, 8), (160, 176), (30, 60), lean=2),                              # 4 follow-through
        P((22, -6, 0), (-12, -26, 8), (60, 80), (20, 60), lean=6, head_dy=-1),
        dict(IDLE_POSE),
    ]


def pass_oop_glass_frames():
    """Off the glass: a hard two-hand throw over the top, aimed at the backboard."""
    return [
        P((20, -5, 0), (-10, -22, 8), (15, 140), (25, 125), lean=10, ball=("between", 1.5, -1.0, 0)),  # 0 hold
        P((20, -10, 0), (-6, -12, 4), (176, 200), (172, 196), lean=-8, ball=("between", -1.0, -5.0, 0)),  # 1 cocked overhead
        P((44, -6, 0), (-22, -40, 16), (160, 170), (156, 166), lean=6, dx=1,
          ball=("between", 1.5, -5.5, 0), fx_burst=1),                                            # 2 step into it
        P((48, -4, 0), (-22, -44, 18), (130, 140), (126, 136), lean=16, dx=1,
          ball=("between", 3.5, -4.5, 0), fx_flash=1, fx_burst=1),                                # 3 release, hard
        P((48, -4, 0), (-22, -44, 18), (100, 100), (96, 96), lean=20, dx=1),                       # 4 follow-through
        P((30, -6, 0), (-14, -30, 10), (40, 60), (30, 50), lean=10),
        dict(IDLE_POSE),
    ]


DUNK_FLASH = {"dunk_basic": "white", "dunk_two_hand": "red", "dunk_athletic": "blue", "dunk_hang": "green",
              "dunk_windmill": "purple", "dunk_tomahawk": "orange", "dunk_reverse": "pink", "dunk_cradle": "yellow"}
OOP_FLASH = {"dunk_360_windmill": "cyan", "oop_dunk_one_hand": "yellow", "oop_dunk_two_hand": "red", "oop_dunk_windmill": "purple",
             "oop_dunk_360": "green", "pass_oop_flip": "orange", "pass_oop_glass": "cyan"}
SHOT_FLASH.update(OOP_FLASH)
SHOT_FLASH.update(DUNK_FLASH)


MOVE_ANIMS = ("move_cross_up", "move_cross_down", "move_double_cross", "move_double_cross_far",
              "move_hesi_burst", "move_hesi_burst_far", "move_stepback", "move_stepback_far",
              "move_hesi_cross_up", "move_hesi_cross_down", "move_legs_triple_up", "move_legs_triple_down",
              "move_behind_back_up", "move_behind_back_down", "move_spin", "move_spin_far",
              "post_shimmy_fade", "post_jump_hook", "post_standing_dunk", "post_reverse_layup",
              "post_spin_reverse_dunk") + tuple(SHOT_FLASH)
FX_SPILL = 40                    # art px the take-off trail may reach past the frame edge
SLASH = {"core": (255, 252, 214), "hot": (255, 226, 70), "mid": (255, 196, 30), "edge": (255, 132, 20)}
# each move's effect color: slash ramp (core -> edge), after-images, speed lines
FX_PALETTES = {
    "yellow": dict(SLASH, ghost=((255, 220, 60), (255, 180, 40)), line=((255, 255, 236), (255, 224, 90))),
    "blue": dict(core=(236, 250, 255), hot=(120, 214, 255), mid=(40, 150, 255), edge=(30, 70, 220),
                 ghost=((90, 190, 255), (50, 110, 240)), line=((236, 250, 255), (110, 200, 255))),
    "red": dict(core=(255, 238, 228), hot=(255, 110, 90), mid=(236, 40, 40), edge=(150, 16, 30),
                ghost=((255, 80, 70), (200, 30, 40)), line=((255, 240, 232), (255, 90, 80))),
    "purple": dict(core=(250, 236, 255), hot=(214, 130, 255), mid=(156, 70, 240), edge=(90, 30, 170),
                   ghost=((200, 110, 255), (130, 60, 220)), line=((250, 240, 255), (200, 130, 255))),
    "green": dict(core=(236, 255, 236), hot=(120, 255, 140), mid=(40, 210, 90), edge=(16, 130, 60),
                  ghost=((100, 240, 130), (40, 180, 80)), line=((236, 255, 236), (110, 240, 140))),
    "white": dict(core=(255, 255, 255), hot=(236, 244, 255), mid=(196, 214, 240), edge=(120, 140, 180),
                  ghost=((236, 242, 255), (180, 196, 230)), line=((255, 255, 255), (220, 232, 255))),
    "pink": dict(core=(255, 236, 248), hot=(255, 140, 210), mid=(250, 70, 170), edge=(170, 20, 110),
                 ghost=((255, 120, 200), (220, 60, 150)), line=((255, 240, 250), (255, 140, 210))),
    "cyan": dict(core=(232, 255, 255), hot=(110, 250, 240), mid=(20, 210, 210), edge=(10, 120, 140),
                 ghost=((90, 240, 230), (30, 180, 190)), line=((232, 255, 255), (110, 240, 235))),
    "orange": dict(core=(255, 244, 228), hot=(255, 180, 80), mid=(255, 120, 20), edge=(190, 60, 10),
                   ghost=((255, 160, 60), (230, 100, 20)), line=((255, 246, 232), (255, 170, 80))),
}
MOVE_COLORS = {"move_hesi_cross_up": "blue", "move_hesi_cross_down": "blue",
               "move_legs_triple_up": "red", "move_legs_triple_down": "red",
               "move_behind_back_up": "purple", "move_behind_back_down": "purple",
               "move_spin": "green", "move_spin_far": "green", **POST_FLASH, **SHOT_FLASH}


def _ball_screen(info):
    """Where the app draws the ball: nudged down the screen by its depth."""
    b = info["ball"]
    return None if not b else (b[0], b[1] + (info["ball_depth"] or 0) * 4)


def move_fx(history, palette="yellow", yaw=0):
    """Effects for the latest frame of a dribble-button move. history is a
    list of (grid, info, pose) for this move so far. Returns (back, front):
    back is drawn behind the player (after-images, speed lines, dust), front
    over him (the ball slash)."""
    grid, info, pose = history[-1]
    back, front = {}, {}
    pal = FX_PALETTES[palette]
    # ---- the slash along the ball's path over the last few frames (since
    # the last fx_reset: a spin flips the sprite, so older points are mirrored)
    since = max([i for i, h in enumerate(history) if h[2].get("fx_reset")] + [0])
    pts = [_ball_screen(h[1]) for h in history[since:][-4:]]
    # behind the back: the slash goes behind the body while the ball is
    behind = (info["ball_depth"] or 0) < -0.2 and (pose.get("fx_behind") or False)
    slash = back if behind else front
    pts = [p_ for p_ in pts if p_]
    if info["ball"] and len(pts) >= 2 and math.dist(pts[-2], pts[-1]) > 3:
        # smooth the path (Catmull-Rom through the ball positions) and sample it
        ctrl = [pts[0]] + pts + [pts[-1]]
        path = []
        for i in range(1, len(ctrl) - 2):
            p0, p1, p2, p3 = ctrl[i - 1], ctrl[i], ctrl[i + 1], ctrl[i + 2]
            for k in range(24):
                u = k / 24
                path.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u * u
                                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u ** 3) for j in (0, 1)))
        path.append(pts[-1])
        c = pts[-1]
        for k, (x, y) in enumerate(path):
            t = k / (len(path) - 1)
            r = 0.6 + 4.0 * t ** 1.5                           # thin tail, fat head
            for yy in range(int(y - r) - 1, int(y + r) + 2):
                for xx in range(int(x - r) - 1, int(x + r) + 2):
                    d = math.hypot(xx + 0.5 - x, yy + 0.5 - y)
                    if d > r:
                        continue
                    k_ = d / r
                    col = pal["core"] if k_ < 0.35 else pal["hot"] if k_ < 0.6 else \
                        pal["mid"] if k_ < 0.85 else pal["edge"]
                    alpha = int(255 * min(1.0, 0.3 + 0.9 * t))
                    old = slash.get((xx, yy))
                    if old is None or old[3] < alpha or (old[3] == alpha and k_ < 0.35):
                        slash[(xx, yy)] = col + (alpha,)
        # sparks flying off the head of the slash
        for j in range(5):
            ang = j * 1.3 + c[0] * 0.7
            for k in (3.5, 4.5):
                p_ = (int(c[0] + math.cos(ang) * (k + j % 2)), int(c[1] + math.sin(ang) * (k + j % 2)))
                slash[p_] = pal["hot"] + (255,) if k < 4 else pal["core"] + (200,)
    # ---- take-off: after-images, speed lines and a dust kick, streaming
    # away from the way he's going on screen (sideways from the side, up the
    # screen when he runs at the camera, down it when he runs away)
    d = pose.get("fx_burst")
    if d:
        sil = {p_ for p_, t_ in grid.items() if split_tag(t_)[0] != "smear"}
        yr = math.radians(yaw + pose.get("fx_dir", 0))
        fwd = (math.cos(yr), -math.sin(yr) * 0.55)          # screen direction of travel (side view: +x)
        n_ = math.hypot(*fwd) or 1.0
        bk = (-d * fwd[0] / n_, -d * fwd[1] / n_)          # unit vector pointing behind him
        for n, (off, alpha) in enumerate(((5, 150), (10, 95), (15, 50))):
            col = pal["ghost"][0] if n == 0 else pal["ghost"][1]
            ox_, oy_ = int(round(bk[0] * off)), int(round(bk[1] * off))
            for (x, y) in sil:
                q = (x + ox_, y + oy_)
                if q not in sil and q not in back:
                    back[q] = col + (alpha,)
        # speed lines from the trailing edge of the silhouette
        step = (1 if bk[0] > 0.35 else -1 if bk[0] < -0.35 else 0, 1 if bk[1] > 0.35 else -1 if bk[1] < -0.35 else 0)
        edge = [p_ for p_ in sil if (p_[0] + step[0], p_[1] + step[1]) not in sil]
        for (x, y) in edge:
            if _h(x * 7 + y, 77) < 0.55:
                continue
            length = 8 + int(_h(y, x + 13) * 14)
            start = 2 + int(_h(x, y + 5) * 4)
            for k in range(start, start + length):
                q = (int(round(x + bk[0] * k)), int(round(y + bk[1] * k)))
                if q in sil:
                    continue
                fade = 1 - (k - start) / length
                back[q] = (pal["line"][0] if k < start + 3 else pal["line"][1]) + (int(60 + 170 * fade),)
        # dust kicked up off the push foot
        feet = [p_ for p_, t_ in grid.items() if split_tag(t_)[0] == "sole"]
        if feet:
            fx_, fy = max(feet, key=lambda p_: p_[0] * bk[0] + p_[1] * bk[1])
            for j in range(4):
                cx, cy, rr = fx_ + bk[0] * (2 + j * 2.2), fy - 0.5 - j * 0.9 + bk[1] * j, 1.6 + j * 0.5
                for yy in range(int(cy - rr) - 1, int(cy + rr) + 2):
                    for xx in range(int(cx - rr) - 1, int(cx + rr) + 2):
                        if math.hypot(xx + 0.5 - cx, yy + 0.5 - cy) <= rr and (xx, yy) not in sil:
                            back[(xx, yy)] = (236, 226, 204, 210 - j * 40)
    # ---- a flash where the ball pops off the floor (through the legs)
    if pose.get("fx_pop") and info["ball"]:
        bx, by = _ball_screen(info)
        for j in range(10):
            ang = math.pi + j * math.pi / 9                    # a fan of rays up off the floor
            r0, r1 = 5.0, (13.0 if j % 2 == 0 else 9.5)
            _glow_line(front, (bx + math.cos(ang) * r0, by + math.sin(ang) * r0),
                       (bx + math.cos(ang) * r1, by + math.sin(ang) * r1), 1.2, pal["hot"] if j % 2 else pal["mid"])
        for xx in range(int(bx) - 9, int(bx) + 10):            # a hot streak along the floor
            front[(xx, int(by) + 4)] = (pal["core"] if abs(xx - bx) < 4 else pal["mid"]) + (230,)
    # ---- a starburst where the ball leaves his hand (shots, layups, passes)
    if pose.get("fx_flash") and info["ball"]:
        bx, by = _ball_screen(info)
        for j in range(12):
            ang = j * math.pi / 6 + 0.26
            r0, r1 = 4.5, (12.0 if j % 2 == 0 else 8.5)
            _glow_line(front, (bx + math.cos(ang) * r0, by + math.sin(ang) * r0),
                       (bx + math.cos(ang) * r1, by + math.sin(ang) * r1), 1.1, pal["hot"] if j % 2 else pal["mid"])
        for t in range(40):                                       # a ring round the ball
            ang = t / 40 * 2 * math.pi
            front[(int(bx + math.cos(ang) * 6.5), int(by + math.sin(ang) * 6.5))] = pal["core"] + (230,)
        for (sx, sy) in ((-9, -8), (10, -6), (7, 9)):               # sparkles
            _star(front, bx + sx, by + sy, 2.2, pal["hot"], pal["core"])
    # ---- swirl rings round the body while he spins
    if pose.get("fx_swirl"):
        hip = info["hip"]
        sil = set(grid)
        for k, (h, rx, ry, a0) in enumerate(((2, 13, 4, 0), (-8, 11, 3.5, 1.2), (8, 12, 3, 2.4))):
            for t in range(48):
                ang = a0 + t / 47 * math.pi * 1.6 + pose["fx_swirl"] * 0.9
                p_ = (int(hip[0] + math.cos(ang) * rx), int(hip[1] - h + math.sin(ang) * ry))
                fade = t / 47
                col = pal["core"] if fade > 0.85 else pal["hot"] if fade > 0.5 else pal["mid"]
                m = front if math.sin(ang) > 0 else back       # the near half of the ring in front of him
                if m is back and p_ in sil:
                    continue
                m[p_] = col + (int(60 + 195 * fade),)
                if fade > 0.6:
                    m[(p_[0], p_[1] + 1)] = pal["mid"] + (int(120 * fade),)
    # effects may spill past the frame (the app doesn't clip the sprite)
    keep = lambda m: {p_: c_ for p_, c_ in m.items() if -FX_SPILL <= p_[0] < FRAME_W + FX_SPILL and 0 <= p_[1] < FRAME_H}
    return keep(back), keep(front)


# ---------------------------------------------------------------- defender reactions
# How a defender reacts to the dribble-button moves, played up for the
# camera like the moves themselves. Pose flags drive the yellow effects
# (see defense_fx): fx_shock (spiky shock lines and a "!"), fx_sweat,
# fx_wobble (wobble arcs round the legs), fx_lunge (motion lines behind a
# lunge), fx_impact (hitting the floor), fx_stars (dizzy stars).

def _floor_lift(extra=0.0):
    """lift that puts the hips on the floor (sitting), for this body."""
    return -(B["thigh"] + B["shin"] + 1.2) + 5.5 + extra


def def_bite_frames():
    """Bites on the move: lunges at the ball, overreaches, then spins round
    off balance and scrambles back into his stance."""
    st = dict(**D_LEGS_WIDE, **D_ARMS)
    return [
        P(**st, lean=18, bob=2),
        P((52, -8, 0), (-42, -44, 22), (82, 72), (-30, 0), lean=36, bob=3, reach=1.3, fx_lunge=1),
        P((56, -6, 0), (-46, -48, 24), (88, 80), (-40, -10), lean=42, bob=3, reach=1.3, fx_shock=1),
        P((20, -20, 0), (-10, -30, 10), (150, 120), (-60, -30), lean=10, bob=2, fx_shock=1, fx_sweat=1),
        P((14, -26, 0), (8, -14, 4), (120, 160), (-90, -120), lean=-10, bob=1, fx_wobble=1, fx_sweat=1),
        P((36, -8, 0), (-30, -36, 14), (70, 110), (-50, -20), lean=6, bob=2, fx_wobble=1),
        P(**st, lean=16, bob=2),
        P(**st, lean=18, bob=2),
    ]


def def_freeze_frames():
    """Bites on the hesitation: jumps up to contest a shot that never comes,
    lands flat-footed, then dives back after him."""
    up = dict(arms_behind_head=True, reach=1.2, shrug=2)
    return [
        P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=2),
        P((6, -6, 0), (-4, -8, 4), (165, 172), (190, 186), lean=4, lift=3, fx_shock=1, **up),
        P((0, 0, 8), (4, -4, 10), (168, 176), (192, 188), lean=2, lift=6, fx_shock=1, **up),
        P((10, -10, 0), (-6, -10, 4), (150, 160), (176, 170), lean=4, bob=1, fx_sweat=1, **up),
        P((56, -10, 0), (-40, -48, 22), (70, 60), (40, 50), lean=34, bob=3, fx_lunge=1),
        P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=2),
    ]


def def_stumble_frames():
    """Crossed up: his feet tangle and he windmills his arms to stay up."""
    return [
        P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=2),
        P((40, -6, 0), (-34, -40, 18), (80, 70), (-20, 10), lean=32, bob=3, reach=1.2, fx_lunge=1, fx_shock=1),
        P((-6, -20, 6), (20, -6, 0), (140, 110), (-70, -40), lean=6, bob=2, fx_shock=1, fx_sweat=1),
        P((24, -2, 0), (-2, -30, 10), (-60, -100), (120, 160), lean=-14, bob=1, fx_wobble=1, fx_sweat=1),
        P((-10, -24, 8), (26, -4, 0), (130, 170), (-80, -130), lean=-8, bob=2, fx_wobble=1),
        P((30, -10, 0), (-24, -34, 12), (60, 100), (-40, -10), lean=10, bob=3, fx_wobble=1),
        P(**D_LEGS_WIDE, **D_ARMS, lean=16, bob=2),
    ]


def def_ankle_break_frames():
    """Crossed so badly he falls: lunges the wrong way, his legs go out from
    under him, he lands on the seat of his shorts and sits there dazed."""
    return [
        P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=2),
        P((52, -8, 0), (-42, -44, 22), (82, 72), (-30, 0), lean=38, bob=3, reach=1.3, fx_lunge=1),
        # the legs go: feet slide out, arms fly up
        P((70, 30, 0), (-10, -40, 20), (160, 150), (-70, -110), lean=-6, bob=3, fx_shock=1, fx_sweat=1),
        # going down
        P((80, 70, -10), (60, 40, -10), (-60, -20), (-80, -40), lean=-28, fx_shock=1, fx_sweat=1),
        # BAM: on the floor, legs out, hands back
        P((88, 92, -20), (76, 84, -20), (-40, -14), (-50, -20), lean=-38, lift=_floor_lift(),
          fx_impact=1),
        # bounces back, feet in the air
        P((110, 80, -20), (96, 70, -20), (-30, 0), (-46, -10), lean=-52, lift=_floor_lift(1),
          fx_impact=2, fx_stars=0),
        # sits up dazed, stars going round
        P((86, 94, -20), (74, 86, -20), (-36, -10), (-46, -18), lean=-26, lift=_floor_lift(), fx_stars=1),
        P((86, 94, -20), (74, 86, -20), (-34, -8), (-44, -16), lean=-24, lift=_floor_lift(), fx_stars=2),
        P((86, 94, -20), (74, 86, -20), (-36, -10), (-46, -18), lean=-26, lift=_floor_lift(), fx_stars=3),
    ]


def def_get_up_frames():
    """Back up off the floor after an ankle-breaker, into his stance."""
    return [
        P((86, 94, -20), (74, 86, -20), (-36, -10), (-46, -18), lean=-26, lift=_floor_lift()),
        # rolls forward onto a knee, hands down
        P((60, -70, 20), (100, 10, 0), (60, 40), (70, 50), lean=30, lift=_floor_lift(5)),
        P((50, -60, 10), (80, 0, 0), (40, 30), (50, 40), lean=26, lift=_floor_lift(9)),
        # pushes up
        P((30, -30, 0), (-10, -40, 14), (30, 60), (40, 70), lean=24, bob=3),
        P(**D_LEGS_WIDE, **D_ARMS, lean=18, bob=2),
    ]


DEF_ANIMS = ("def_bite", "def_freeze", "def_stumble", "def_ankle_break", "def_get_up")
FX_YELLOW = (255, 220, 50)
FX_HOT = (255, 248, 196)
FX_EDGE = (214, 120, 16)
BANG = ["11", "11", "11", "11", "00", "11"]        # the "!" above his head (2 px wide)


def _glow_line(m, a, b, w, col, alpha=255):
    for k in range(int(math.dist(a, b) * 2) + 1):
        t = k / max(1, int(math.dist(a, b) * 2))
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        r = w * (1 - 0.6 * t)
        for yy in range(int(y - r) - 1, int(y + r) + 2):
            for xx in range(int(x - r) - 1, int(x + r) + 2):
                if math.hypot(xx + 0.5 - x, yy + 0.5 - y) <= r:
                    m[(xx, yy)] = col + (alpha,)


def _star(m, cx, cy, r, col, core):
    """A chunky 4-point (plus diagonals) star."""
    for yy in range(int(cy - r) - 1, int(cy + r) + 2):
        for xx in range(int(cx - r) - 1, int(cx + r) + 2):
            dx, dy = abs(xx + 0.5 - cx), abs(yy + 0.5 - cy)
            if dx * dy * 3 + max(dx, dy) * 0.2 <= r and (dx <= r and dy <= r):
                m[(xx, yy)] = (core if dx + dy < r * 0.5 else col) + (255,)


def defense_fx(history):
    """Effects for the latest frame of a defender reaction (back, front)."""
    grid, info, pose = history[-1]
    back, front = {}, {}
    hx, hy = info["head_origin"]
    head = (hx + 8, hy + 9)                        # middle of the head
    top = hy + SKULL_OFF[1]
    sil = {p_ for p_ in grid}
    if pose.get("fx_shock"):
        # spiky shock lines round the head and a big "!" above it
        for j, ang in enumerate((-150, -115, -70, -35, 0)):
            a = math.radians(ang)
            r0, r1 = 8 + (j % 2), 12 + (j % 2) * 2
            _glow_line(front, (head[0] + math.cos(a) * r0, head[1] + math.sin(a) * r0),
                       (head[0] + math.cos(a) * r1, head[1] + math.sin(a) * r1), 0.9, FX_YELLOW)
        bx, by = head[0] - 1, top - 10
        for r, row in enumerate(BANG):
            for c, ch in enumerate(row):
                if ch == "1":
                    front[(bx + c, by + r)] = (FX_HOT if c == 0 else FX_YELLOW) + (255,)
        for (x, y) in list(front):
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n not in front and by - 1 <= n[1] <= by + 6 and bx - 1 <= n[0] <= bx + 2:
                    front[n] = (60, 30, 10, 255)               # outline the "!" so it reads anywhere
    if pose.get("fx_sweat"):
        for j, (dx, dy) in enumerate(((-9, -4), (-11, 1), (8, -7))):
            cx, cy = head[0] + dx, head[1] + dy
            for (xx, yy) in ((0, 0), (0, 1), (-1, 1), (0, 2), (-1, 2)):
                front[(cx + xx, cy + yy)] = ((220, 240, 255) if yy < 2 else (120, 190, 255)) + (230,)
    if pose.get("fx_wobble"):
        # yellow wobble arcs round the legs and hips
        hip = info["hip"]
        for k, (r, a0, a1) in enumerate(((11, 200, 330), (15, 210, 320), (9, 20, 160))):
            for t in range(24):
                ang = math.radians(a0 + (a1 - a0) * t / 23)
                p_ = (int(hip[0] + math.cos(ang) * r), int(hip[1] + 6 + math.sin(ang) * r * 0.5))
                if p_ not in sil:
                    back[p_] = (FX_YELLOW if k < 2 else FX_HOT) + (int(120 + 135 * math.sin(math.pi * t / 23)),)
    if pose.get("fx_lunge"):
        # motion lines streaming back off the lunge
        rows = sorted({y for _, y in sil})
        for y in rows[::3]:
            xs = [x for x, yy in sil if yy == y]
            if xs and _h(y, 31) > 0.3:
                edge = min(xs)
                for k in range(2, 10 + int(_h(y, 3) * 8)):
                    back[(edge - k, y)] = FX_YELLOW + (int(220 - k * 12) if k < 18 else 20,)
    if pose.get("fx_impact"):
        # a big impact star where he lands, and dust both ways
        hip = info["hip"]
        big = pose["fx_impact"] == 1
        cx, cy = hip[0] - 4, GROUND - 4
        if big:
            _star(back, cx, cy, 14, FX_YELLOW, FX_HOT)         # behind his seat, poking out all round
            for ang in range(-180, 1, 30):                      # rays bursting out of the floor
                a = math.radians(ang)
                p0 = (cx + math.cos(a) * 15, cy + math.sin(a) * 12)
                p1 = (cx + math.cos(a) * 24, cy + math.sin(a) * 19)
                ray = {}
                _glow_line(ray, p0, p1, 1.3, FX_YELLOW)
                for q, c_ in ray.items():
                    if q not in sil:
                        front[q] = c_
        for side in (-1, 1):
            for j in range(4):
                dcx = cx + side * (10 + j * 5 + (0 if big else 4))
                dcy, rr = GROUND - 1 - j * 1.2, 2.6 + j * 0.8
                for yy in range(int(dcy - rr) - 1, int(dcy + rr) + 2):
                    for xx in range(int(dcx - rr) - 1, int(dcx + rr) + 2):
                        if math.hypot(xx + 0.5 - dcx, yy + 0.5 - dcy) <= rr and (xx, yy) not in sil:
                            back[(xx, yy)] = (236, 226, 204, 230 - j * 45)
    if "fx_stars" in pose:
        # dizzy stars going round over his head
        ph = pose["fx_stars"] * 0.9
        for j in range(3):
            ang = ph + j * 2 * math.pi / 3
            sx, sy = head[0] + math.cos(ang) * 9, top - 3 + math.sin(ang) * 2.5
            m = front if math.sin(ang) > 0 else back
            _star(m, sx, sy, 2.6, FX_YELLOW, FX_HOT)
    keep = lambda m: {p_: c_ for p_, c_ in m.items() if -FX_SPILL <= p_[0] < FRAME_W + FX_SPILL and 0 <= p_[1] < FRAME_H}
    return keep(back), keep(front)


# Which atlas page group each animation lives in. The app only decodes the
# pages of groups that are actually drawn, so rarely used animations don't
# cost memory until they play.
ANIM_GROUP = {
    "run_upright": "run_upright", "run_power": "run_power", "run_bounce": "run_bounce",
    "celebrate": "extras", "point_up": "extras", "frustrated": "extras",
    "post_up": "post", "post_hook": "post", "post_fadeaway": "post", "post_fade_one_leg": "post",
    "spin_move": "post",
    **{n: "inbounds" for n in INBOUND_ANIMS}, **{n: "free_throws" for n in FREE_THROW_ANIMS},
}
for _n in ("crossover_up", "crossover_down", "crossover_quick_up", "crossover_quick_down", "crossover_wide_up",
           "crossover_wide_down", "crossover_double_up", "crossover_double_down", "crossover_hesi_up",
           "crossover_hesi_down", "inside_out", "inside_out_far", "behind_back_up", "behind_back_down", "between_legs_up",
           "between_legs_down", "hesitation", "hesitation_far", "screen_set", "screen_hold",
           "screen_contact", "pass", "steal", "steal_success", "stripped"):
    ANIM_GROUP[_n] = "moves"
ANIM_GROUP.update({n: "dribble_moves" for n in MOVE_ANIMS})
ANIM_GROUP.update({n: "flash_moves" for n in SHOT_FLASH})   # shots, layups and passes: their own pages
ANIM_GROUP.update({n: "defense_reactions" for n in DEF_ANIMS})
for _n in ("shoot", "shoot_pullup", "shoot_fade", "block", "rebound"):
    ANIM_GROUP[_n] = "finish"
for _n in ("layup", "layup_finger_roll", "layup_euro", "layup_reverse", "layup_scoop", "layup_floater"):
    ANIM_GROUP[_n] = "layups"
for _n in ("dunk_basic", "dunk_athletic", "dunk_hang", "dunk_windmill", "dunk_tomahawk", "dunk_reverse",
           "dunk_two_hand", "dunk_cradle"):
    ANIM_GROUP[_n] = "dunks"
ANIM_GROUP.update({"run_glide": "run_glide", "run_loose": "run_loose"})
ANIM_GROUP.update({n: "celebrations" for n in CELEBRATIONS})
for _s in DRIBBLE_STYLES:
    for _n in ("dribble_%s", "dribble_%s_far", "dribble_run_%s", "dribble_run_%s_far"):
        ANIM_GROUP[_n % _s] = "dribble_" + _s
for _s in SHOT_STYLES:
    for _n in ("shoot_%s", "shoot_%s_pullup", "shoot_%s_fade"):
        ANIM_GROUP[_n % _s] = "shot_" + _s


# Load units: one family of animations at one facing ("shots@SE"), each a
# small set of pages (about 0.5-2 MB decoded per body), so the game decodes
# only the families and facings on screen. CLASSIC_GROUP maps a family to the
# classic pack's group of the same anims.
FAMILY = {}
for _fam, _names in {
    "idle": ("idle", "idle_hips", "idle_knees"),
    "walk_run": ("walk", "run", "run_start", "run_stop"),
    "turns": ("turn", "turn_run", "turn_dribble"),
    "dribble": ("dribble", "dribble_far"),
    "dribble_run": ("dribble_run", "dribble_run_far"),
    "walk_dribble": ("walk_dribble", "walk_dribble_far"),
    "defense": ("defense_stance", "defense_slide", "defense_hands_up", "guard_on_ball", "backpedal"),
    "shots": ("shoot", "shoot_fade", "shoot_pullup"),
    "plays": ("block", "rebound", "steal"),
    "pass": ("pass",),
    "screens": ("screen_set", "screen_hold", "screen_contact"),
    "layups": ("layup", "layup_finger_roll", "layup_floater"),
    "layups_2": ("layup_euro", "layup_reverse", "layup_scoop"),
    "dunks": ("dunk_basic", "dunk_two_hand", "dunk_athletic", "dunk_hang"),
    "dunks_2": ("dunk_windmill", "dunk_tomahawk", "dunk_reverse", "dunk_cradle", "dunk_360_windmill"),
    "post": ("post_up", "post_hook", "post_fadeaway", "post_fade_one_leg", "spin_move"),
    "post_moves": tuple(POST_FLASH),
    "moves": ("crossover_up", "crossover_down", "behind_back_up", "behind_back_down", "between_legs_up",
              "between_legs_down", "hesitation", "hesitation_far"),
    "moves_double": ("crossover_double_up", "crossover_double_down"),
    "moves_hesi": ("crossover_hesi_up", "crossover_hesi_down"),
    "moves_inout": ("inside_out", "inside_out_far"),
    "moves_quick": ("crossover_quick_up", "crossover_quick_down"),
    "moves_wide": ("crossover_wide_up", "crossover_wide_down"),
    "moves_steal": ("steal_success", "stripped"),
    "defense_reactions": DEF_ANIMS,
    "extras": ("celebrate", "point_up", "frustrated"),
    "celebrations": tuple(CELEBRATIONS),
    "inbounds": INBOUND_ANIMS,
    "free_throws": FREE_THROW_ANIMS,
    "flash_shots": tuple(n for n in SHOT_FLASH if n.startswith("shot_")),
    "flash_layups": tuple(n for n in SHOT_FLASH if n.startswith("layup_")),
    "flash_passes": tuple(n for n in SHOT_FLASH if n.startswith("pass_")),
    "oops": tuple(n for n in SHOT_FLASH if n.startswith("oop_")),
}.items():
    for _n in _names:
        FAMILY[_n] = _fam
for _s in ("upright", "power", "bounce", "glide", "loose"):
    FAMILY["run_" + _s] = "run_" + _s
for _s in DRIBBLE_STYLES:
    for _n in ("dribble_%s", "dribble_%s_far", "dribble_run_%s", "dribble_run_%s_far"):
        FAMILY[_n % _s] = "dribble_" + _s
for _s in SHOT_STYLES:
    for _n in ("shoot_%s", "shoot_%s_pullup", "shoot_%s_fade"):
        FAMILY[_n % _s] = "shot_" + _s
for _n in MOVE_ANIMS:                                # the dribble-button moves: one family per move
    if _n.startswith("move_"):
        FAMILY[_n] = _n[:-4] if _n.endswith("_far") else _n.rsplit("_", 1)[0] if _n.endswith(("_up", "_down")) \
            else _n
CLASSIC_GROUP = {
    "idle": "core", "walk_run": "core", "turns": "core", "dribble": "core", "dribble_run": "core",
    "walk_dribble": "core", "defense": "core", "shots": "finish", "plays": "finish", "pass": "moves",
    "screens": "moves", "layups": "layups", "layups_2": "layups", "dunks": "dunks", "dunks_2": "dunks",
    "post": "post", "moves": "moves", "extras": "extras", "celebrations": "celebrations",
    **{g: g for g in ("moves_double", "moves_hesi", "moves_inout", "moves_quick", "moves_wide", "moves_steal")},
    **{"run_" + _s: "run_" + _s for _s in ("upright", "power", "bounce", "glide", "loose")},
    **{"dribble_" + _s: "dribble_" + _s for _s in DRIBBLE_STYLES},
    **{"shot_" + _s: "shot_" + _s for _s in SHOT_STYLES},
}
_CLASSIC_STEAL = {"steal": "moves"}                  # steal is in "moves" in the classic pack, "plays" here


def anim_family(name):
    base = name.partition("@")[0]
    if base not in FAMILY:
        raise KeyError("no load family for %s" % base)
    return FAMILY[base]


def anim_facing(name):
    return name.partition("@")[2] or "E"


def anim_group(name):
    """The anim's load unit: "<family>@<facing>"."""
    return "%s@%s" % (anim_family(name), anim_facing(name))


def classic_group(name):
    base = name.partition("@")[0]
    return _CLASSIC_STEAL.get(base) or CLASSIC_GROUP.get(FAMILY.get(base))


ANIMS = [
    # name, frames-fn, fps, loop, events (name -> frame index)
    ("idle", idle_frames, 6, True, {}),
    ("run", run_frames, 18, True, {}),
    ("run_start", run_start_frames, 14, False, {}),
    ("run_stop", run_stop_frames, 14, False, {}),
    ("turn", turn_frames, 16, False, {"flipAt": 3}),
    ("turn_run", turn_run_frames, 16, False, {"flipAt": 3}),
    ("turn_dribble", turn_dribble_frames, 16, False, {"flipAt": 3, "bounce": 2}),
    ("dribble", dribble_frames, round(6 / 0.35, 2), True, {"bounce": 3}),
    ("dribble_run", dribble_run_frames, round(RUN_FRAMES / 0.70, 2), True, {"bounce": 3, "bounce2": 9}),
    ("dribble_far", dribble_far_frames, round(6 / 0.35, 2), True, {"bounce": 3}),
    ("dribble_run_far", dribble_run_far_frames, round(RUN_FRAMES / 0.70, 2), True, {"bounce": 3, "bounce2": 9}),
    ("crossover_up", crossover_up_frames, 14, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("move_cross_up", move_cross_up_frames, 15, False, {"cross": 2, "catch": 4, "cutStart": 5, "burstStart": 5}),
    ("move_cross_down", move_cross_down_frames, 15, False, {"cross": 2, "catch": 4, "cutStart": 5, "burstStart": 5}),
    ("move_double_cross", move_double_cross_frames, 16, False,
     {"cross": 1, "catch": 3, "cross2": 4, "catch2": 6, "cutStart": 7, "burstStart": 7}),
    ("move_double_cross_far", move_double_cross_far_frames, 16, False,
     {"cross": 1, "catch": 3, "cross2": 4, "catch2": 6, "cutStart": 7, "burstStart": 7}),
    ("move_hesi_burst", move_hesi_burst_frames, 13, False, {"hesitate": 1, "cutStart": 4, "burstStart": 4}),
    ("move_hesi_burst_far", move_hesi_burst_far_frames, 13, False, {"hesitate": 1, "cutStart": 4, "burstStart": 4}),
    ("move_stepback", move_stepback_frames, 14, False, {"jab": 1, "burstStart": 2, "land": 4}),
    ("move_stepback_far", move_stepback_far_frames, 14, False, {"jab": 1, "burstStart": 2, "land": 4}),
    ("move_hesi_cross_up", move_hesi_cross_up_frames, 14, False,
     {"hesitate": 1, "cross": 3, "catch": 5, "cutStart": 6, "burstStart": 6}),
    ("move_hesi_cross_down", move_hesi_cross_down_frames, 14, False,
     {"hesitate": 1, "cross": 3, "catch": 5, "cutStart": 6, "burstStart": 6}),
    ("move_legs_triple_up", move_legs_triple_up_frames, 16, False,
     {"cross": 2, "cross2": 5, "cross3": 8, "catch": 9, "cutStart": 10, "burstStart": 10}),
    ("move_legs_triple_down", move_legs_triple_down_frames, 16, False,
     {"cross": 2, "cross2": 5, "cross3": 8, "catch": 9, "cutStart": 10, "burstStart": 10}),
    ("move_behind_back_up", move_behind_back_up_frames, 14, False,
     {"cross": 2, "catch": 4, "cutStart": 5, "burstStart": 5}),
    ("move_behind_back_down", move_behind_back_down_frames, 14, False,
     {"cross": 2, "catch": 4, "cutStart": 5, "burstStart": 5}),
    ("move_spin", move_spin_frames, 16, False, {"plant": 1, "spin": 2, "cutStart": 6, "burstStart": 6}),
    ("move_spin_far", move_spin_far_frames, 16, False, {"plant": 1, "spin": 2, "cutStart": 6, "burstStart": 6}),
    ("def_bite", def_bite_frames, 13, False, {"lunge": 1, "beaten": 2, "recovered": 6}),
    ("def_freeze", def_freeze_frames, 13, False, {"jump": 1, "beaten": 3, "recovered": 5}),
    ("def_stumble", def_stumble_frames, 13, False, {"lunge": 1, "beaten": 2, "recovered": 6}),
    ("def_ankle_break", def_ankle_break_frames, 11, False, {"lunge": 1, "beaten": 2, "floor": 4, "dazed": 6}),
    ("def_get_up", def_get_up_frames, 10, False, {"recovered": 4}),
    ("crossover_down", crossover_down_frames, 14, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("shoot", shoot_frames, 12, False, {"gather": 0, "rise": 2, "release": 4}),
    ("layup", layup_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("pass", pass_frames, 14, False, {"release": 3}),
    ("steal", steal_frames, 14, False, {"activeStart": 2, "activeEnd": 4}),
    ("steal_success", steal_success_frames, 14, False,
     {"activeStart": 2, "poke": 3, "loose": 4, "catch": 6, "secure": 8, "burst": 9}),
    ("stripped", stripped_frames, 12, False, {"lose": 1}),
    ("block", block_frames, 10, False, {"takeoff": 1, "activeStart": 2, "activeEnd": 4}),
    ("rebound", rebound_frames, 10, False, {"takeoff": 1, "catch": 3}),
    ("dunk_basic", dunk_basic_frames, 12, False, {"gather": 0, "takeoff": 2, "dunk": 4}),
    ("dunk_athletic", dunk_athletic_frames, 11, False, {"gather": 0, "takeoff": 2, "dunk": 5}),
    ("screen_set", screen_set_frames, 12, False, {"set": 3}),
    ("screen_hold", screen_hold_frames, 5, True, {}),
    ("screen_contact", screen_contact_frames, 14, False, {"contact": 1}),
    ("run_upright", run_upright_frames, 17, True, {}),
    ("run_power", run_power_frames, 19, True, {}),
    ("run_bounce", run_bounce_frames, 18, True, {}),
    ("guard_on_ball", guard_on_ball_frames, 10, True, {}),
    ("celebrate", celebrate_frames, 12, False, {}),
    ("point_up", point_up_frames, 8, False, {"hold": 3}),
    ("frustrated", frustrated_frames, 6, False, {}),
    ("post_up", post_up_frames, 9, True, {"bounce": 2, "bounce2": 6}),
    ("post_hook", post_hook_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("post_fadeaway", post_fadeaway_frames, 12, False, {"flipAt": 3, "rise": 5, "release": 7}),
    ("post_fade_one_leg", post_fade_one_leg_frames, 12, False, {"gather": 0, "rise": 2, "release": 4}),
    ("spin_move", spin_move_frames, 14, False, {"flipAt": 4, "bounce": 5}),
    ("inbound_hold", inbound_hold_frames, 6, True, {"fake": 2}),
    ("inbound_slap", inbound_slap_frames, 12, False, {"slap": 2}),
    ("inbound_pass_chest", inbound_pass_chest_frames, 14, False, {"step": 1, "release": 2}),
    ("inbound_pass_bounce", inbound_pass_bounce_frames, 14, False, {"step": 1, "release": 2}),
    ("inbound_pass_overhead", inbound_pass_overhead_frames, 13, False, {"step": 2, "release": 3}),
    ("inbound_lob", inbound_lob_frames, 12, False, {"dip": 1, "release": 2}),
    ("ft_set", ft_set_frames, 5, True, {}),
    ("ft_dribble", ft_dribble_frames, round(4 / 0.35, 2), True, {"bounce": 2, "bounce2": 6, "bounce3": 10}),
    ("ft_toss", ft_toss_frames, 10, False, {"toss": 1, "catch": 3}),
    ("ft_shot", ft_shot_frames, 12, False, {"gather": 0, "rise": 2, "release": 4, "holdStart": 5, "holdEnd": 7}),
    ("ft_underhand", ft_underhand_frames, 12, False, {"gather": 1, "release": 4, "holdStart": 5, "holdEnd": 6}),
    ("ft_lane_wait", ft_lane_wait_frames, 5, True, {}),
    ("ft_lane_crash", ft_lane_crash_frames, 12, False, {"go": 1}),
    ("shot_mid_fade", shot_mid_fade_frames, 12, False, {"jab": 1, "gather": 2, "rise": 4, "release": 6}),
    ("shot_kick_fade", shot_kick_fade_frames, 12, False, {"gather": 1, "rise": 3, "release": 5}),
    ("shot_turnaround_fade", shot_turnaround_fade_frames, 12, False, {"gather": 1, "rise": 4, "release": 6}),
    ("shot_stepback_three", shot_stepback_three_frames, 13, False,
     {"jab": 1, "burst": 2, "gather": 4, "rise": 6, "release": 8}),
    ("shot_sidestep_three", shot_sidestep_three_frames, 13, False,
     {"jab": 1, "burst": 2, "gather": 4, "rise": 6, "release": 8}),
    ("layup_euro_flash", layup_euro_flash_frames, 12, False, {"gather": 0, "step": 1, "step2": 2, "takeoff": 3, "release": 5}),
    ("layup_spin", layup_spin_frames, 13, False, {"gather": 0, "spin": 1, "takeoff": 5, "release": 7}),
    ("layup_double_clutch", layup_double_clutch_frames, 12, False,
     {"gather": 0, "takeoff": 2, "clutch": 4, "release": 6}),
    ("layup_reverse_flash", layup_reverse_flash_frames, 12, False, {"gather": 0, "takeoff": 2, "flipAt": 5, "release": 5}),
    ("layup_teardrop", layup_teardrop_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("pass_behind_back", pass_behind_back_frames, 14, False, {"release": 3}),
    ("pass_no_look", pass_no_look_frames, 13, False, {"look": 1, "release": 3}),
    ("pass_alley_oop", pass_alley_oop_frames, 12, False, {"dip": 1, "release": 3}),
    ("pass_whip", pass_whip_frames, 14, False, {"release": 3}),
    ("pass_oop_flip", pass_oop_flip_frames, 13, False, {"release": 3}),
    ("pass_oop_glass", pass_oop_glass_frames, 14, False, {"step": 2, "release": 3}),
    ("oop_dunk_one_hand", oop_dunk_one_hand_frames, 12, False,
     {"plant": 1, "takeoff": 2, "catch": 3, "dunk": 5, "hangStart": 6, "hangEnd": 6}),
    ("oop_dunk_two_hand", oop_dunk_two_hand_frames, 12, False,
     {"plant": 1, "takeoff": 2, "catch": 3, "dunk": 5, "hangStart": 6, "hangEnd": 6}),
    ("oop_dunk_windmill", oop_dunk_windmill_frames, 13, False, {"plant": 1, "takeoff": 2, "catch": 3, "dunk": 7}),
    ("oop_dunk_360", oop_dunk_360_frames, 13, False,
     {"plant": 1, "takeoff": 2, "catch": 3, "spin": 4, "dunk": 7, "hangStart": 8, "hangEnd": 8}),
    ("post_shimmy_fade", post_shimmy_fade_frames, 12, False, {"fake": 1, "flipAt": 5, "rise": 7, "release": 9}),
    ("post_jump_hook", post_jump_hook_frames, 12, False, {"gather": 0, "takeoff": 3, "release": 5}),
    ("post_standing_dunk", post_standing_dunk_frames, 12, False,
     {"flipAt": 3, "gather": 4, "takeoff": 5, "dunk": 7, "hangStart": 8, "hangEnd": 8}),
    ("post_reverse_layup", post_reverse_layup_frames, 12, False, {"fake": 1, "takeoff": 4, "release": 6}),
    ("post_spin_reverse_dunk", post_spin_reverse_dunk_frames, 14, False,
     {"plant": 1, "spin": 2, "takeoff": 6, "dunk": 8, "hangStart": 9, "hangEnd": 9}),
    ("walk", walk_frames, 12, True, {}),
    ("walk_dribble", walk_dribble_frames, round(RUN_FRAMES / 1.05, 2), True, {"bounce": 2, "bounce2": 6, "bounce3": 10}),
    ("walk_dribble_far", walk_dribble_far_frames, round(RUN_FRAMES / 1.05, 2), True,
     {"bounce": 2, "bounce2": 6, "bounce3": 10}),
    ("backpedal", backpedal_frames, 10, True, {}),
    ("idle_hips", idle_hips_frames, 4, True, {}),
    ("idle_knees", idle_knees_frames, 4, True, {}),
    ("defense_stance", defense_stance_frames, 6, True, {}),
    ("defense_slide", defense_slide_frames, 12, True, {}),
    ("defense_hands_up", defense_hands_up_frames, 6, True, {}),
    ("shoot_pullup", shoot_pullup_frames, 12, False, {"gather": 0, "rise": 2, "release": 4}),
    ("shoot_fade", shoot_fade_frames, 12, False, {"gather": 0, "rise": 2, "release": 4}),
    ("layup_finger_roll", layup_finger_roll_frames, 12, False, {"gather": 0, "takeoff": 2, "release": 4}),
    ("layup_euro", layup_euro_frames, 12, False, {"gather": 0, "takeoff": 3, "release": 5}),
    ("dunk_windmill", dunk_windmill_frames, 12, False, {"gather": 0, "takeoff": 2, "dunk": 6}),
    ("dunk_tomahawk", dunk_tomahawk_frames, 11, False, {"gather": 0, "takeoff": 2, "dunk": 5}),
    ("behind_back_up", behind_back_up_frames, 14, False, {"cross": 3, "catch": 4, "cutStart": 4}),
    ("behind_back_down", behind_back_down_frames, 14, False, {"cross": 3, "catch": 4, "cutStart": 4}),
    ("between_legs_up", between_legs_up_frames, 14, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("between_legs_down", between_legs_down_frames, 14, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("hesitation", hesitation_frames, 12, False, {"burst": 3}),
    ("hesitation_far", hesitation_far_frames, 12, False, {"burst": 3}),
    ("crossover_quick_up", crossover_quick_up_frames, 18, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("crossover_quick_down", crossover_quick_down_frames, 18, False, {"cross": 2, "catch": 3, "cutStart": 3}),
    ("crossover_wide_up", crossover_wide_up_frames, 14, False, {"jab": 1, "cross": 3, "catch": 4, "cutStart": 4}),
    ("crossover_wide_down", crossover_wide_down_frames, 14, False, {"jab": 1, "cross": 3, "catch": 4, "cutStart": 4}),
    ("crossover_double_up", crossover_double_up_frames, 17, False,
     {"cross": 2, "cross2": 5, "cross3": 7, "catch": 8, "cutStart": 8}),
    ("crossover_double_down", crossover_double_down_frames, 17, False,
     {"cross": 2, "cross2": 5, "cross3": 7, "catch": 8, "cutStart": 8}),
    ("crossover_hesi_up", crossover_hesi_up_frames, 14, False, {"hesi": 2, "cross": 4, "catch": 5, "cutStart": 5}),
    ("crossover_hesi_down", crossover_hesi_down_frames, 14, False, {"hesi": 2, "cross": 4, "catch": 5, "cutStart": 5}),
    ("inside_out", inside_out_frames, 14, False, {"fake": 2, "burst": 4}),
    ("inside_out_far", inside_out_far_frames, 14, False, {"fake": 2, "burst": 4}),
    ("dunk_hang", dunk_hang_frames, 10, False,
     {"gather": 0, "takeoff": 2, "dunk": 4, "hangStart": 5, "hangEnd": 6}),
] + SIGNATURE_ANIMS


# ---------------------------------------------------------------- layer split
def to_mask_res(mask, covered):
    """Upsample a 1x mask to MASK_RES texels and grow it one texel (half an
    art pixel) into pixels that later layers cover. The mask is shown with
    smooth scaling, so its soft edge then sits under the covering layer
    (usually the crisp outline) instead of showing a seam or a halo."""
    r = MASK_RES
    tex = {}
    for (x, y), c in mask.items():
        for i in range(r):
            for j in range(r):
                tex[(x * r + i, y * r + j)] = c
    grow = {}
    for (tx, ty), c in tex.items():
        for n in ((tx + 1, ty), (tx - 1, ty), (tx, ty + 1), (tx, ty - 1)):
            if n not in tex and (n[0] // r, n[1] // r) in covered:
                grow[n] = c
    tex.update(grow)
    return tex


def body_layers(grid):
    masks = {s: {} for s in BODY_SLOTS}
    regions = {r: {} for r in WEAR_REGIONS}
    detail = {}
    for p, tag in grid.items():
        tag, regs = split_tag(tag)
        for r in regs:
            regions[r][p] = WHITE
        if tag in TINTED:
            slot, over, alpha = TINTED[tag]
            masks[slot][p] = (255, 255, 255, alpha)
            if over:
                detail[p] = over
        else:
            detail[p] = FIXED[tag]
    opaque = {p for p, c in detail.items() if c[3] == 255}
    out = {}
    for i, slot in enumerate(BODY_SLOTS):
        covered = set(opaque)
        for later in BODY_SLOTS[i + 1:]:
            covered |= set(masks[later])
        out[slot] = to_mask_res(masks[slot], covered)
    for r in WEAR_REGIONS:
        out[r] = to_mask_res(regions[r], opaque)
    return out, detail


def static_overlay(kind, head):
    """Headwear drawn the same in every frame (no occlusion by the arms), so
    one piece serves every pose and body. Used for the goat head, which
    would otherwise need a separate piece for almost every frame."""
    layer = Layer()
    hx, hy = head
    for (c, r), tag in HEADWEAR[kind].items():
        layer.px[(hx + c, hy + r)] = tag
    mask, detail = {}, {}
    for src in (layer.outline(), layer.px):
        for p, tag in src.items():
            if not (0 <= p[0] < FRAME_W and 0 <= p[1] < FRAME_H):
                continue
            if tag in TINTED:
                _, over, alpha = TINTED[tag]
                mask[p] = (255, 255, 255, alpha)
                detail.pop(p, None)
                if over:
                    detail[p] = over
            else:
                detail[p] = FIXED[tag]
                mask.pop(p, None)
    return to_mask_res(mask, {p for p, c in detail.items() if c[3] == 255}), detail


def overlay_layers(bald, styled, slot, where):
    """Hair / facial-hair overlay = every pixel that differs from the plain
    render, so it already has holes wherever an arm passes in front."""
    mask, detail = {}, {}
    for p, tag in styled.items():
        if bald.get(p) == tag:
            continue
        tag = split_tag(tag)[0]
        if tag in TINTED and TINTED[tag][0] == slot:
            _, over, alpha = TINTED[tag]
            mask[p] = (255, 255, 255, alpha)
            if over:
                detail[p] = over
        elif tag in FIXED:
            detail[p] = FIXED[tag]
        else:
            raise ValueError("%s: hair overlay would contain %s" % (where, tag))
    missing = [p for p in bald if p not in styled]
    if missing:
        raise ValueError("%s: hair render lost %d pixels" % (where, len(missing)))
    mask = to_mask_res(mask, {p for p, c in detail.items() if c[3] == 255})
    return mask, detail



def boot_layers(bald, booted, where):
    """Cowboy boots = every pixel the booted render changes. Returns a mask
    per BOOT_SLOTS entry plus a detail layer (shading and outline)."""
    masks = {sl: {} for sl in BOOT_SLOTS}
    detail = {}
    for p, tag in booted.items():
        if bald.get(p) == tag:
            continue
        tag = split_tag(tag)[0]
        if tag in TINTED and TINTED[tag][0] in masks:
            _, over, alpha = TINTED[tag]
            masks[TINTED[tag][0]][p] = (255, 255, 255, alpha)
            if over:
                detail[p] = over
        elif tag in FIXED:
            detail[p] = FIXED[tag]
        else:
            raise ValueError("%s: boot overlay would contain %s" % (where, tag))
    missing = [p for p in bald if p not in booted]
    if missing:
        raise ValueError("%s: boots don't cover %d pixels" % (where, len(missing)))
    opaque = {p for p, c in detail.items() if c[3] == 255}
    return [to_mask_res(masks[sl], opaque) for sl in BOOT_SLOTS], detail


# ---------------------------------------------------------------- atlas
def cut_piece(pixels, kind):
    """Trim a layer to its bounding box. Returns (key, size, x0, y0, zbytes)
    or None. Runs in the worker processes; zbytes keeps the transfer small."""
    if not pixels:
        return None
    xs = [x for x, _ in pixels]
    ys = [y for _, y in pixels]
    x0, y0 = min(xs), min(ys)
    img = Image.new("RGBA", (max(xs) - x0 + 1, max(ys) - y0 + 1), (0, 0, 0, 0))
    pix = img.load()
    for (x, y), c in pixels.items():
        pix[x - x0, y - y0] = c
    raw = img.tobytes()
    key = hashlib.sha1(kind.encode() + raw + bytes(str(img.size), "ascii")).hexdigest()
    return key, img.size, x0, y0, zlib.compress(raw, 1)


def _skyline_spot(sky, w, h, limit):
    """Bottom-left skyline packing: the (x, y) where a w x h box sits lowest
    (then leftmost) on the skyline [(x, width, y)...], or None if it won't fit."""
    best = None
    for i, (sx, _, _) in enumerate(sky):
        if sx + w > limit:
            break
        top, cov, j = 0, 0, i
        while cov < w and j < len(sky):
            top = max(top, sky[j][2])
            cov = sky[j][0] + sky[j][1] - sx
            j += 1
        if cov < w or top + h > limit:
            continue
        if best is None or top < best[1] or (top == best[1] and sx < best[0]):
            best = (sx, top)
    return best


def _skyline_add(sky, x, w, top):
    """Raise the skyline over [x, x + w) to top (in place)."""
    out = []
    for (a, b, c) in sky:
        e = a + b
        if e <= x or a >= x + w:
            out.append((a, b, c))
            continue
        if a < x:
            out.append((a, x - a, c))
        if e > x + w:
            out.append((x + w, e - x - w, c))
    out.append((x, w, top))
    out.sort()
    sky[:] = []
    for seg in out:
        if sky and sky[-1][2] == seg[2] and sky[-1][0] + sky[-1][1] == seg[0]:
            sky[-1] = (sky[-1][0], sky[-1][1] + seg[1], seg[2])
        else:
            sky.append(seg)


class Atlas:
    """Detail pieces are stored at 1x and upscaled to SCALE (nearest) when
    packed; mask pieces are stored at MASK_RES and drawn scaled up by the
    app. Pages are packed per (group, kind), where a group is a body's
    animation group ("h4-average/core") or one hair / facial-hair style
    ("hair/afro"), so the app only decodes pages that are actually drawn."""

    UPSCALE = {"detail": SCALE, "mask": 1}        # stored units -> page pixels
    PER_UNIT = {"detail": 1, "mask": MASK_RES}    # stored units per art pixel

    def __init__(self):
        self.sizes = []     # pieces stay zlib-compressed until their page is drawn
        self.zdata = []
        self.keys = []      # (group, kind)
        self.index = {}

    def put(self, group, kind, key, size, zbytes):
        k = (group, kind, key)
        if k not in self.index:
            self.index[k] = len(self.sizes)
            self.sizes.append(tuple(size))
            self.zdata.append(zbytes)
            self.keys.append((group, kind))
        return self.index[k]

    def pack(self):
        """Skyline-pack pieces into pages (bottom-left; tighter than shelves). Returns (pages, page groups, page
        scales, rects): pages is a PackedPages that draws one page at a time
        (all of them at once no longer fit in memory); a page scale says how
        many frame pixels one page pixel covers."""
        rects = [None] * len(self.sizes)
        pages, page_groups, page_scales = [], [], []
        members = collections.defaultdict(list)
        for i, g in enumerate(self.keys):
            members[g].append(i)
        for group, kind in dict.fromkeys(self.keys):
            limit = PAGE_PX // self.UPSCALE[kind]
            order = sorted(members[(group, kind)], key=lambda i: (-self.sizes[i][1], -self.sizes[i][0]))
            sky = None
            for i in order:
                w, h = self.sizes[i]
                spot = None if sky is None else _skyline_spot(sky, w + PAD, h + PAD, limit)
                if spot is None:
                    page = len(pages)
                    pages.append([0, 0, kind, []])
                    page_groups.append(group)
                    page_scales.append(SCALE / (self.PER_UNIT[kind] * self.UPSCALE[kind]))
                    sky = [(PAD, limit - PAD, PAD)]
                    spot = _skyline_spot(sky, w + PAD, h + PAD, limit)
                x, y = spot
                _skyline_add(sky, x, w + PAD, y + h + PAD)
                rects[i] = (page, x, y, w, h)
                pages[page][3].append(i)
                pages[page][0] = max(pages[page][0], x + w + PAD)
                pages[page][1] = max(pages[page][1], y + h + PAD)
        ups = [self.UPSCALE[kind] for _, _, kind, _ in pages]
        out_rects = [[p, px * ups[p], py * ups[p], w * ups[p], h * ups[p]] for p, px, py, w, h in rects]
        return PackedPages(self, pages, rects, ups), page_groups, page_scales, out_rects


class PackedPages:
    """Atlas pages, drawn on demand: pages[i] builds page i from its
    compressed pieces. len() and .sizes need no drawing."""

    def __init__(self, atlas, specs, rects, ups):
        self.atlas, self.specs, self.rects, self.ups = atlas, specs, rects, ups
        self.sizes = [[pw * u, ph * u] for (pw, ph, _, _), u in zip(specs, ups)]

    def __len__(self):
        return len(self.specs)

    def __getitem__(self, i):
        pw, ph, _, members = self.specs[i]
        img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        for j in members:
            _, px, py, w, h = self.rects[j]
            img.paste(Image.frombytes("RGBA", (w, h), zlib.decompress(self.atlas.zdata[j])), (px, py))
        u = self.ups[i]
        return img.resize((pw * u, ph * u), Image.NEAREST) if u != 1 else img

    def __iter__(self):
        for i in range(len(self)):
            yield self[i]


class DiskPages:
    """Atlas pages read back from the written PNGs as previews need them."""

    def __init__(self, atlas_dir, n):
        self.dir, self.n, self.cache = atlas_dir, n, {}

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        if i not in self.cache:
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[i] = Image.open(os.path.join(self.dir, "page%d.png" % i)).convert("RGBA")
        return self.cache[i]


# ---------------------------------------------------------------- previews (emulate the app)
def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def tinted(img, rgb):
    """What <Image tintColor> does: every pixel becomes the tint, alpha kept."""
    solid = Image.new("RGBA", img.size, rgb + (255,))
    solid.putalpha(img.getchannel("A"))
    return solid


def _composite(canvas, img, x, y):
    """alpha_composite that allows the piece to hang off the canvas edges."""
    x, y = round(x), round(y)
    sx, sy = max(0, -x), max(0, -y)
    if sx >= img.width or sy >= img.height or x >= canvas.width or y >= canvas.height:
        return
    canvas.alpha_composite(img.crop((sx, sy, img.width, img.height)), (x + sx, y + sy))


class Compositor:
    def __init__(self, data, bodies, pages):
        self.data = data
        self.bodies = bodies
        self.pages = pages
        self.cache = {}

    def piece(self, table, idx, tint):
        key = (id(table), idx, tint)
        if key not in self.cache:
            p, sx, sy, w, h = table[idx]
            img = self.pages[p].crop((sx, sy, sx + w, sy + h))
            k = self.data["pageScale"][p]
            if k != 1:
                img = img.resize((round(w * k), round(h * k)), Image.BILINEAR)
            self.cache[key] = tinted(img, tint) if tint else img
        return self.cache[key]

    def frame(self, body, anim, i, look, colors):
        """look: skin, hair, facial, hairColor, and optionally outfit (see
        OUTFIT_KEYS: shorts/sock/shoe/sole colors, wear {region: color},
        headwear (kind, color))."""
        f = frame_obj(self.bodies, body, anim, i)
        own = self.bodies[body]["pieces"]
        shared = self.data["pieces"]
        out = dict(DEFAULT_OUTFIT, **(look.get("outfit") or {}))
        canvas = Image.new("RGBA", (self.data["frameWidth"], self.data["frameHeight"]), (0, 0, 0, 0))
        fx = f.get("fx") or [None, None]
        layers = [(fx[0], None), (f["skin"], look["skin"])]
        worn = out.get("wear") or {}
        for ref, name in zip(f["wear"] or [], self.data["wearRegions"]):
            if name in worn:
                layers.append((ref, worn[name]))
        layers += [(f["jersey"], colors["jersey"]), (f["trim"], colors["trim"])]
        if out.get("print") and f["prints"]:
            layers.append((f["prints"][[p_["id"] for p_ in self.data["prints"]].index(out["print"])], None))
        legs_after = []
        if out.get("legPrint") and f.get("legPrints"):
            legs_after.append((f["legPrints"][[p_["id"] for p_ in self.data["legPrints"]].index(out["legPrint"])],
                               None))
        layers += [(f[k], out[k]) for k in ("shorts", "sock", "shoe", "sole")]
        if colors.get("pattern") and f.get("uniforms") and not out.get("print"):
            # team uniform: the pattern's two accent layers over the jersey and shorts
            k_ = list(UNIFORM_PATTERNS).index(colors["pattern"])
            layers += [(f["uniforms"][2 * k_], colors["accent"]), (f["uniforms"][2 * k_ + 1], colors["accent2"])]
        if out.get("legPrint") not in self.data.get("legPrintsOver", []):
            layers += legs_after
            legs_after = []
        layers.append((f["detail"], None))
        layers += legs_after
        if out.get("boots") and f.get("boots"):
            # cowboy boots: (foot, shaft, heel) colors over everything on the legs
            layers += list(zip(f["boots"], list(out["boots"]) + [None]))
        oset, hx, hy = f["head"]
        ids = self.data["overlays"][oset]
        styles = self.data["hairStyles"] + self.data["facialHair"] + self.data["headwear"]
        head_layers = []
        hides = self.data.get("headwearHides", {}).get(out["headwear"][0], []) if out.get("headwear") else []
        wanted = [(None if "facial" in hides else look.get("facial"), look.get("hairColor")),
                  (None if "hair" in hides else look.get("hair"), look.get("hairColor"))]
        if out.get("headwear"):
            wanted.append(tuple(out["headwear"]))
        for style, tint in wanted:
            if style:
                pid = ids[styles.index(style)]
                if pid >= 0:
                    m, d = self.data["overlayPairs"][pid]
                    head_layers += [(m, tint), (d, None)]
        for ref, tint in layers:
            if ref:
                _composite(canvas, self.piece(own, ref[0], hex_rgb(tint) if tint else None), ref[1], ref[2])
        for ref, tint in head_layers:
            if ref:
                canvas.alpha_composite(self.piece(shared, ref[0], hex_rgb(tint) if tint else None),
                                       (round(ref[1] + hx), round(ref[2] + hy)))
        if fx[1]:                       # the ball slash goes over the player
            _composite(canvas, self.piece(own, fx[1][0], None), fx[1][1], fx[1][2])
        return canvas


# ---------------------------------------------------------------- output
def build_ball_sheet():
    size = BALL_CELL
    frames = []
    for i in range(BALL_SPIN_FRAMES):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        _blit_rgba(img, ball_layer((5.5, 5.5), i * 360 / BALL_SPIN_FRAMES))
        frames.append(("spin_%d" % i, img))
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _blit_rgba(img, ball_layer((5.5, 6.5), 0, 1))
    frames.append(("squash", img))
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((1, 7, 9, 10), fill=(0, 0, 0, 90))
    frames.append(("shadow", img))

    sheet = Image.new("RGBA", (size * len(frames), size), (0, 0, 0, 0))
    meta = {"frames": {}, "meta": {"image": "ball.png", "size": {"w": sheet.width, "h": size},
                                   "frameTags": [
                                       {"name": "spin", "from": 0, "to": BALL_SPIN_FRAMES - 1, "fps": 20},
                                       {"name": "squash", "from": BALL_SPIN_FRAMES, "to": BALL_SPIN_FRAMES},
                                       {"name": "shadow", "from": BALL_SPIN_FRAMES + 1,
                                        "to": BALL_SPIN_FRAMES + 1},
                                   ]}}
    for i, (name, img) in enumerate(frames):
        sheet.paste(img, (i * size, 0))
        meta["frames"]["ball_" + name] = {"frame": {"x": i * size, "y": 0, "w": size, "h": size}}
    return sheet, meta


def _blit_rgba(img, layer):
    pix = img.load()
    for src in (layer.outline(), layer.px):
        for (x, y), c in src.items():
            if 0 <= x < img.width and 0 <= y < img.height:
                pix[x, y] = FIXED[c] if isinstance(c, str) else c


def _pt(p):
    return None if p is None else [round(p[0] * SCALE, 1), round(p[1] * SCALE, 1)]


STAND_POSE = P((0, 0, 0), (0, 0, 0), (0, 0), (0, 0), lean=0)
FRAME_FIELDS = ["skin", "jersey", "trim", "detail", "head", "nearHand", "farHand", "ball", "ballDepth", "lift",
                "shorts", "sock", "shoe", "sole", "wear", "prints", "shirtHem", "shortsPrints", "shoePrints",
                "legPrints", "boots", "uniforms", "fx"]


def frame_obj(bodies, body, anim, i):
    """Expand a compact frame record into a dict (same as frameData() in TS)."""
    return dict(zip(FRAME_FIELDS, bodies[body]["frames"][anim][i]))
UNIT = {"detail": 1, "mask": MASK_RES}


# ---------------------------------------------------------------- 360 directions
# Movement and dribbling turn all the way round: each gets 4 more drawn
# facings (SE, S, NE, N; W, SW and NW are mirrors of E, SE and NE), stored
# as "<anim>@<dir>". Shots, layups, dunks, posts, turns, steals, blocks,
# reactions and celebrations stay side-on: players face the basket for those.
DIR_DRAWN = ("SE", "S", "NE", "N")
DIR_YAW = {"E": 0, "SE": -45, "S": -90, "NE": 45, "N": 90}
# Every animation is drawn at all 5 facings (W, SW, NW are mirrors): E is the
# plain name (also exported as "<anim>@E"), the rest "<anim>@<dir>".
# Celebrations and moods only need E and S (the camera side).
MOODS = set(CELEBRATIONS) | {"celebrate", "frustrated"}


def dirs_for(name):
    return ("S",) if name in MOODS else DIR_DRAWN


DIRECTIONAL = [n for n, *_ in ANIMS]
ANIMS += [("%s@%s" % (n, d), fn, fps, loop, ev) for (n, fn, fps, loop, ev) in list(ANIMS)
          for d in dirs_for(n)]


def build_body(body):
    """Everything for one body (runs in a worker process). Returns the cut
    pieces and per-frame references to them."""
    use_body(body)
    import sys as _sys
    import render3d as R3                             # every frame comes from the 3D renderer
    R3.G = _sys.modules[__name__]                     # this module, as run (its use_body() picked the build)
    stand_grid, stand = R3.render_compat(STAND_POSE, 0)
    standing = (FRAME_H - min(y for _, y in stand_grid)) * SCALE
    pieces = {}
    frames = {}

    def ref(pixels, kind, group, origin=(0, 0)):
        cut = cut_piece(pixels, kind)
        if cut is None:
            return None
        key, size, x0, y0, z = cut
        pieces.setdefault((group, kind, key), (size, z))
        u = UNIT[kind]
        return (group, kind, key, x0 - origin[0] * u, y0 - origin[1] * u)

    for name, fn, _, _, _ in ANIMS:
        group = "%s/%s" % (body, anim_group(name))
        base_name, _, d = name.partition("@")
        yaw = DIR_YAW[d or "E"]
        fac = d or "E"
        out = []
        history = []
        for i, pose in enumerate(fn()):
            where = "%s/%s/%d" % (body, name, i)
            bald, info = R3.render_compat(pose, yaw)
            fx = None
            if base_name in MOVE_ANIMS or base_name in DEF_ANIMS:
                history.append((bald, info, pose))
                fx = (move_fx(history, MOVE_COLORS.get(base_name, "yellow"), yaw) if base_name in MOVE_ANIMS
                      else defense_fx(history))
            if info["clipped"]:
                print("WARNING: %s clipped" % where)
            masks, detail = body_layers(bald)
            rec = {s_: ref(masks[s_], "mask", group) for s_ in BODY_SLOTS}
            rec["wear"] = [ref(masks[r], "mask", group) for r in WEAR_REGIONS]
            opaque = {p_ for p_, t_ in bald.items() if split_tag(t_)[0] in FIXED}
            rec["prints"] = []
            for pname, (_, pfn) in PRINTS.items():
                pix = {p_: pfn(u_, v_) + (255,) for p_, (u_, v_) in info["print_uv"].items()}
                rec["prints"].append(ref(to_mask_res(pix, opaque), "mask", "%s/print_%s@%s" % (body, pname, fac)))
            rec["legPrints"] = []
            for pname, (_, pfn) in LEG_PRINTS.items():
                pix = {}
                for p_, (u_, v_) in info["leg_print_uv"].items():
                    c_ = pfn(u_, v_)
                    if c_:
                        pix[p_] = c_
                if pname == "banana_peel":
                    pix.update(info["peel_flaps"])                   # flaps curling out past the legs
                if pname == "rocket_car":
                    pix.update(info["car_extras"])                   # wheels and boost
                if pname == "hot_dog":
                    pix.update(info["dog_extras"])                   # bun and sausage
                rec["legPrints"].append(ref(to_mask_res(pix, set() if pname in LEG_PRINTS_OVER else opaque), "mask",
                                            "%s/legprint_%s@%s" % (body, pname, fac)))
            rec["shirtHem"] = ref(to_mask_res({p_: WHITE for p_ in info["hem_px"]}, opaque), "mask", group)
            rec["shortsPrints"] = [ref(to_mask_res({p_: court_shorts_colour(cn, f_, p_[1]) + (255,)
                                                    for p_, f_ in info["shorts_design"].items()}, opaque),
                                       "mask", "%s/court_%s@%s" % (body, cn, fac)) for cn in COURT_COLLECTIONS]
            rec["shoePrints"] = [ref(to_mask_res({p_: court_shoe_colour(cn, t_) + (255,)
                                                  for p_, t_ in info["shoe_design"].items()}, opaque),
                                     "mask", "%s/court_%s@%s" % (body, cn, fac)) for cn in COURT_COLLECTIONS]
            rec["detail"] = ref(detail, "detail", group)
            rec["fx"] = [ref(fx[0], "detail", group), ref(fx[1], "detail", group)] if fx else [None, None]
            rec["uniforms"] = []
            for pname, (a_, b_) in zip(UNIFORM_PATTERNS, uniform_layers(info, bald)):
                for m_ in (a_, b_):
                    rec["uniforms"].append(ref(to_mask_res(m_, opaque), "mask", "%s/uniform_%s@%s" % (body, pname, fac)))
            bm, bd = boot_layers(bald, info["booted"](), where)
            rec["boots"] = [ref(m_, "mask", "%s/boots@%s" % (body, fac)) for m_ in bm] + \
                [ref(bd, "detail", "%s/boots@%s" % (body, fac))]
            head = info["head_origin"]
            overlays = []
            for style in HAIR_STYLES:
                m, d = overlay_layers(bald, info["restyle"](style, None), "hair", where + "/" + style)
                overlays.append((ref(m, "mask", "hair/%s@%s" % (style, fac), head),
                                 ref(d, "detail", "hair/%s@%s" % (style, fac), head)))
            for kind in FACIAL_HAIR:
                m, d = overlay_layers(bald, info["restyle"](None, kind), "facial", where + "/" + kind)
                overlays.append((ref(m, "mask", "facial/%s@%s" % (kind, fac), head),
                                 ref(d, "detail", "facial/%s@%s" % (kind, fac), head)))
            for kind in HEADWEAR:
                if kind in STATIC_HEADWEAR and not pose.get("mirror"):
                    m, d = static_overlay(kind, head)
                else:
                    m, d = overlay_layers(bald, info["restyle"](None, None, kind), "headwear", where + "/" + kind)
                overlays.append((ref(m, "mask", "headwear/%s@%s" % (kind, fac), head),
                                 ref(d, "detail", "headwear/%s@%s" % (kind, fac), head)))
            rec["overlays"] = overlays
            rec["headOrigin"] = head
            rec["nearHand"] = _pt(info["near_hand"])
            rec["farHand"] = _pt(info["far_hand"])
            rec["ball"] = _pt(info["ball"])
            rec["ballDepth"] = info["ball_depth"]
            rec["lift"] = info["lift"] * SCALE
            out.append(rec)
        frames[name] = out
    return body, standing, pieces, frames


SHARED_KINDS = ("hair", "facial", "headwear")      # overlay pieces: shared by every body


def _is_shared(group):
    return group.split("/")[0] in SHARED_KINDS


def _build_body_to_disk(job):
    """Worker: build one body and park the result on disk (the main process
    finishes one body at a time, so the whole set never sits in memory)."""
    body, tmp = job
    result = build_body(body)
    path = os.path.join(tmp, body + ".pickle")
    with open(path, "wb") as fh:
        pickle.dump(result, fh, protocol=pickle.HIGHEST_PROTOCOL)
    return body, path


def _draw_page(job):
    """Worker: draw one atlas page from its compressed pieces and save it."""
    path, pw, ph, u, members = job
    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    for px, py, w, h, z in members:
        img.paste(Image.frombytes("RGBA", (w, h), zlib.decompress(z)), (px, py))
    if u != 1:
        img = img.resize((pw * u, ph * u), Image.NEAREST)
    img.save(path, optimize=True)
    return path


class PageWriter:
    """Hands out page numbers and writes pages as they are packed."""

    def __init__(self, atlas_dir, pool):
        self.dir, self.pool = atlas_dir, pool
        self.sizes, self.groups, self.scales = [], [], []

    def add(self, atlas):
        """Pack an Atlas and write its pages. Returns piece rects in page pixels
        (with game-wide page numbers), indexed like the atlas's pieces."""
        packed, groups, scales, rects = atlas.pack()
        base = len(self.sizes)
        jobs = []
        for i, (pw, ph, _, members) in enumerate(packed.specs):
            u = packed.ups[i]
            jobs.append((os.path.join(self.dir, "page%d.png" % (base + i)), pw, ph, u,
                         [(packed.rects[j][1], packed.rects[j][2], packed.rects[j][3], packed.rects[j][4],
                           atlas.zdata[j]) for j in members]))
            self.sizes.append([pw * u, ph * u])
        self.groups += groups
        self.scales += scales
        for _ in self.pool.imap_unordered(_draw_page, jobs, chunksize=4):
            pass
        return [None if r is None else [r[0] + base] + list(r[1:]) for r in rects]


class LazyBodies(dict):
    """bodies/<body>.json read back on use (a few at a time), for the previews."""

    def __init__(self, names, body_dir):
        super().__init__((n, None) for n in names)
        self._dir, self._cache = body_dir, {}

    def __getitem__(self, k):
        if k not in self:
            raise KeyError(k)
        if k not in self._cache:
            if len(self._cache) > 2:
                self._cache.clear()
            with open(os.path.join(self._dir, k + ".json")) as fh:
                self._cache[k] = json.load(fh)
        return self._cache[k]

    def values(self):
        return (self[k] for k in self)

    def items(self):
        return ((k, self[k]) for k in self)


def build_all():
    """Build every body, pack and write the atlas pages and body files one
    body at a time, then the shared head pieces. Returns (spriteData, bodies,
    pages): bodies reads the written body files back on use; pages has the
    written pages' count and sizes."""
    import tempfile
    atlas_dir = os.path.join(RN_DIR, "atlas")
    body_dir = os.path.join(RN_DIR, "bodies")
    for d_ in (atlas_dir, body_dir):
        shutil.rmtree(d_, ignore_errors=True)
        os.makedirs(d_)
    tmp = tempfile.mkdtemp(prefix="sprites_build_")
    order = list(BODIES)
    paths = {}
    with multiprocessing.Pool() as pool:
        for body, path in pool.imap(_build_body_to_disk, [(b_, tmp) for b_ in order]):
            print("built", body, flush=True)
            paths[body] = path

    shared = Atlas()                                  # hair / facial hair / headwear, every body
    pairs, overlay_sets = {}, {}
    standing, frame_counts = {}, {}

    def rnd(pt):
        return None if pt is None else [round(pt[0]), round(pt[1])]

    with multiprocessing.Pool() as wpool:
        writer = PageWriter(atlas_dir, wpool)
        for body in order:
            with open(paths[body], "rb") as fh:
                _, stand_h, pieces, fr = pickle.load(fh)
            os.remove(paths[body])
            standing[body] = stand_h
            atlas, idx = Atlas(), {}
            for (group, kind, key), (size, z) in pieces.items():
                if _is_shared(group):
                    idx[(group, kind, key)] = ("S", shared.put(group, kind, key, size, z))
                else:
                    idx[(group, kind, key)] = ("B", atlas.put(group, kind, key, size, z))
            del pieces
            rects = writer.add(atlas)
            del atlas
            local = {}

            def conv(r):
                """A body piece ref -> [local piece, x, y] in frame px."""
                if r is None:
                    return None
                group, kind, key, x0, y0 = r
                k = SCALE / UNIT[kind]
                _, i = idx[(group, kind, key)]
                return [local.setdefault(i, len(local)), round(x0 * k, 2), round(y0 * k, 2)]

            def conv_shared(r):
                if r is None:
                    return None
                group, kind, key, x0, y0 = r
                k = SCALE / UNIT[kind]
                _, i = idx[(group, kind, key)]
                return (i, round(x0 * k, 2), round(y0 * k, 2))

            out_frames = {}
            for name, recs in fr.items():
                out = []
                for rec in recs:
                    ids = []
                    for pair in rec["overlays"]:
                        pair = tuple(conv_shared(r_) for r_ in pair)
                        ids.append(-1 if pair == (None, None) else pairs.setdefault(pair, len(pairs)))
                    oi = overlay_sets.setdefault(tuple(ids), len(overlay_sets))
                    hx, hy = rec["headOrigin"]
                    wear_refs = [conv(r_) for r_ in rec["wear"]] + [None] * len(WEAR_LEGACY)
                    lst = lambda key: [conv(r_) for r_ in rec[key]] if any(rec[key]) else None  # noqa: E731
                    # compact record; see FRAME_FIELDS for the order
                    out.append([conv(rec["skin"]), conv(rec["jersey"]), conv(rec["trim"]), conv(rec["detail"]),
                                [oi, hx * SCALE, hy * SCALE], rnd(rec["nearHand"]), rnd(rec["farHand"]),
                                rnd(rec["ball"]), rec["ballDepth"], rec["lift"],
                                conv(rec["shorts"]), conv(rec["sock"]), conv(rec["shoe"]), conv(rec["sole"]),
                                wear_refs if any(wear_refs) else None,
                                lst("prints"), conv(rec["shirtHem"]), lst("shortsPrints"), lst("shoePrints"),
                                lst("legPrints"), lst("boots"), lst("uniforms"), lst("fx")])
                out_frames[name] = out
            del fr
            for name in list(out_frames):
                if "@" not in name:                   # "<anim>@E": the plain (E) frames under the facing name
                    out_frames[name + "@E"] = out_frames[name]
            if body == MID_BODY:
                frame_counts = {n: len(v) for n, v in out_frames.items()}
            table = [None] * len(local)
            for i, li in local.items():
                table[li] = rects[i]
            with open(os.path.join(body_dir, body + ".json"), "w") as fh:
                json.dump({"pieces": table, "frames": out_frames}, fh, separators=(",", ":"))
            del out_frames, table, rects, local, idx
            print("wrote", body, "(%d pages so far)" % len(writer.sizes), flush=True)
        srects = writer.add(shared)
    shutil.rmtree(tmp, ignore_errors=True)

    # shared piece table: in order of first use by an overlay pair
    stable = {}

    def to_shared(r):
        if r is None:
            return None
        return [stable.setdefault(r[0], len(stable)), r[1], r[2]]
    pair_list = [[to_shared(r_) for r_ in pair] for pair in pairs]
    shared_pieces = [None] * len(stable)
    for i, si in stable.items():
        shared_pieces[si] = srects[i]

    class _Pages(list):
        sizes = writer.sizes
    pages = _Pages([None] * len(writer.sizes))
    data = {
        "_comment": "AUTO-GENERATED by tools/generate_sprites.py. All positions are frame pixels.",
        "scale": SCALE,
        "frameWidth": FRAME_W * SCALE,
        "frameHeight": FRAME_H * SCALE,
        "anchorX": ANCHOR_X * SCALE,
        "anchorY": ANCHOR_Y * SCALE,
        "pages": writer.sizes,
        "pageGroups": writer.groups,
        "pageScale": writer.scales,
        "pieces": shared_pieces,
        "hairStyles": list(HAIR_STYLES),
        "facialHair": list(FACIAL_HAIR),
        "headwear": list(HEADWEAR),
        "prints": [{"id": k, "label": v[0]} for k, v in PRINTS.items()],
        "legPrints": [{"id": k, "label": v[0]} for k, v in LEG_PRINTS.items()],
        "legPrintsOver": sorted(LEG_PRINTS_OVER),
        "uniformPatterns": [{"id": k, "label": v[0]} for k, v in UNIFORM_PATTERNS.items()],
        "headwearHides": HEADWEAR_HIDES,
        "wearRegions": [WEAR_NAMES[r] for r in WEAR_REGIONS] + WEAR_LEGACY,
        "courtCollections": list(COURT_COLLECTIONS),
        "defaultOutfit": DEFAULT_OUTFIT,
        "frameFields": FRAME_FIELDS,
        "overlayPairs": pair_list,
        "overlays": [list(o) for o in overlay_sets],
        "standingHeight": standing,
        "anims": {nm: {"fps": fps, "loop": loop, "frameCount": frame_counts[name],
                       "group": anim_group(nm), "family": anim_family(nm), "facing": anim_facing(nm),
                       "classicGroup": classic_group(nm), "events": ev}
                  for name, _, fps, loop, ev in ANIMS
                  for nm in ((name, name + "@E") if "@" not in name else (name,))},
    }
    return data, LazyBodies(order, body_dir), pages


def compact_numbers(v):
    """Whole-number floats as ints (6.0 -> 6): the same values in JS and
    Python, about 7 MB smaller, which keeps spriteData.json under GitHub's
    100 MiB file limit."""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, (list, tuple)):
        return [compact_numbers(x) for x in v]
    if isinstance(v, dict):
        return {k: compact_numbers(x) for k, x in v.items()}
    return v


def write_rn(data, bodies, pages):
    """spriteData.json and spriteData.ts (the pages and body files are
    written by build_all as it goes)."""
    os.makedirs(RN_DIR, exist_ok=True)
    with open(os.path.join(RN_DIR, "spriteData.json"), "w") as f:
        json.dump(compact_numbers(data), f, separators=(",", ":"))
    lines = [
        "// AUTO-GENERATED by tools/generate_sprites.py - do not edit by hand.",
        "import type { ImageSourcePropType } from 'react-native';",
        "import type { SpriteData } from './types';",
        "import raw from './spriteData.json';",
        "",
        "export const SPRITES = raw as unknown as SpriteData;",
        "",
        "export const PAGES: ImageSourcePropType[] = [",
    ]
    lines += ["  require('./atlas/page%d.png')," % i for i in range(len(pages))]
    lines += ["];", ""]
    with open(os.path.join(RN_DIR, "spriteData.ts"), "w") as f:
        f.write("\n".join(lines))
    lines = [
        "// AUTO-GENERATED by tools/generate_sprites.py - do not edit by hand.",
        "import type { BodyKey } from './features';",
        "import type { BodyData } from './types';",
        "",
        "/** Per-body frame data, required lazily so only bodies on court are parsed. */",
        "export const BODY_LOADERS: Record<BodyKey, () => BodyData> = {",
    ]
    lines += ["  '%s': () => require('./bodies/%s.json')," % (b, b) for b in bodies]
    lines += ["};", ""]
    with open(os.path.join(RN_DIR, "bodyData.ts"), "w") as f:
        f.write("\n".join(lines))


def body_for(palettes, inches, lbs):
    h = next(c["class"] for c in palettes["heightClasses"]
             if c["maxInches"] is None or inches <= c["maxInches"])
    bmi = 703.0 * lbs / (inches * inches)
    w = next(c["id"] for c in palettes["weightClasses"] if c["maxBmi"] is None or bmi < c["maxBmi"])
    return "h%d-%s" % (h, w)


def write_previews(data, bodies, pages, palettes):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    comp = Compositor(data, bodies, pages)
    bg = (40, 70, 170, 255)
    fw, fh = FRAME_W * 2, FRAME_H * 2      # previews at 2 px per art pixel
    crop_top = fh // 3
    skins = [s["color"] for s in palettes["skinTones"]]
    hair_c = {h["id"]: h["color"] for h in palettes["hairColors"]}
    base = {"skin": skins[1], "hair": "crew", "hairColor": hair_c["black"]}
    mid = MID_BODY

    def small(img):
        return img.resize((fw, fh), Image.NEAREST)

    def label(d, xy, text):
        d.text(xy, text, fill=(255, 255, 255, 255))

    def cell(body, look, team, anim="idle", i=0):
        return small(comp.frame(body, anim, i, look, team)).crop((0, crop_top, fw, fh))

    # every jersey
    teams = palettes["teams"] + [palettes["white"]]
    cols = 11
    rows = (len(teams) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * fw, rows * (fh - crop_top + 14)), bg)
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(teams):
        x, y = (i % cols) * fw, (i // cols) * (fh - crop_top + 14)
        sheet.alpha_composite(cell(mid, base, t), (x, y + 12))
        label(d, (x + 4, y + 1), t["id"])
    sheet.save(os.path.join(PREVIEW_DIR, "jerseys.png"))

    # skin tones x hair styles, then facial hair
    styles = [None] + list(HAIR_STYLES)
    hcols = ["black", "darkBrown", "brown", "auburn", "blond", "bleached"]
    ch = fh - crop_top
    sheet = Image.new("RGBA", (len(styles) * fw + 60, (len(skins) + 1) * ch + 30), bg)
    d = ImageDraw.Draw(sheet)
    team = palettes["teams"][13]
    for c, st in enumerate(styles):
        label(d, (60 + c * fw + 4, 2), st or "bald")
        for r, sk in enumerate(palettes["skinTones"]):
            look = {"skin": sk["color"], "hair": st, "hairColor": hair_c[hcols[(c + r) % 6]]}
            sheet.alpha_composite(cell(mid, look, team), (60 + c * fw, 16 + r * ch))
            if c == 0:
                label(d, (4, 16 + r * ch + 40), sk["id"])
    y = 16 + len(skins) * ch + 14
    for c, fac in enumerate([None] + list(FACIAL_HAIR)):
        look = dict(base, facial=fac, skin=skins[c % 5], hairColor=hair_c[hcols[c % 6]])
        sheet.alpha_composite(cell(mid, look, team), (60 + c * fw, y))
        label(d, (60 + c * fw + 4, y - 12), fac or "clean")
    label(d, (4, y + 40), "facial")
    sheet.save(os.path.join(PREVIEW_DIR, "looks.png"))

    # 5 height classes x 3 weight classes
    sheet = Image.new("RGBA", (len(HEIGHT_CLASSES) * fw + 60, len(WEIGHT_CLASSES) * fh + 24), bg)
    d = ImageDraw.Draw(sheet)
    for c, h in enumerate(HEIGHT_CLASSES):
        label(d, (60 + c * fw + 4, 2), "height %d" % h)
        for r, w in enumerate(WEIGHT_CLASSES):
            img = small(comp.frame("h%d-%s" % (h, w), "idle", 0, base, team))
            sheet.alpha_composite(img, (60 + c * fw, 16 + r * fh))
            if c == 0:
                label(d, (4, 16 + r * fh + fh // 2), w)
    sheet.save(os.path.join(PREVIEW_DIR, "bodies.png"))

    # a random matchup, drawn the way the game will: body from height and
    # weight, then scaled by real height
    rng = random.Random(5)
    home, away = palettes["teams"][13], palettes["teams"][1]
    court = Image.new("RGBA", (10 * 80 + 40, 200), bg)
    d = ImageDraw.Draw(court)
    d.rectangle((0, 170, court.width, court.height), fill=(30, 50, 140, 255))
    for i in range(10):
        inches = rng.randint(72, 87)
        lbs = int(inches * inches * rng.uniform(21.5, 29) / 703)
        body = body_for(palettes, inches, lbs)
        look = {"skin": rng.choice(skins), "hair": rng.choice(styles),
                "facial": rng.choice([None, None] + list(FACIAL_HAIR)),
                "hairColor": hair_c[rng.choice(["black", "black", "darkBrown", "brown", "blond", "auburn"])]}
        img = comp.frame(body, "idle", 0, look, home if i < 5 else away)
        s = (inches * 1.6) / data["standingHeight"][body]      # ~in-game size
        img = img.resize((int(img.width * s), int(img.height * s)), Image.BILINEAR)
        cx = 50 + i * 80 + (20 if i >= 5 else 0)
        court.alpha_composite(img, (cx - img.width // 2, 170 - img.height))
        label(d, (cx - 22, 174), "%d'%d\" %d" % (inches // 12, inches % 12, lbs))
        label(d, (cx - 22, 186), body)
    court.save(os.path.join(PREVIEW_DIR, "matchup.png"))

    # full animation sheet + gifs for one look, with the ball drawn the way
    # the game should: at the frame's ball point, nudged down the screen by
    # ballDepth (toward the camera) and behind the player when depth < 0
    look = {"skin": skins[3], "hair": "locs", "facial": "goatee", "hairColor": hair_c["black"]}
    team = palettes["teams"][9]
    ball_img = Image.new("RGBA", (BALL_CELL, BALL_CELL), (0, 0, 0, 0))
    _blit_rgba(ball_img, ball_layer((5.5, 5.5), 0))
    ball_img = ball_img.resize((BALL_CELL * 2, BALL_CELL * 2), Image.NEAREST)

    def with_ball(img, rec):
        if not rec["ball"]:
            return img
        depth = rec["ballDepth"] or 0
        bx = rec["ball"][0] * 2 / SCALE - BALL_CELL
        by = rec["ball"][1] * 2 / SCALE - BALL_CELL + depth * 4
        out = Image.new("RGBA", img.size, (0, 0, 0, 0))
        layers = [ball_img, img] if depth < 0 else [img, ball_img]
        for layer in layers:
            if layer is ball_img:
                out.alpha_composite(ball_img, (int(round(bx)), int(round(by))))
            else:
                out.alpha_composite(layer)
        return out

    side = [n for n in data["anims"] if "@" not in n]          # the sheet shows the side view; see previews/360_*
    ncols = max(data["anims"][n]["frameCount"] for n in side)
    sheet = Image.new("RGBA", (ncols * fw, len(side) * fh), bg)
    d = ImageDraw.Draw(sheet)
    for r, name in enumerate(side):
        n = data["anims"][name]["frameCount"]
        imgs = []
        for c in range(n):
            img = with_ball(small(comp.frame(mid, name, c, look, team)), frame_obj(bodies, mid, name, c))
            sheet.alpha_composite(img, (c * fw, r * fh))
            f = Image.new("RGBA", img.size, bg)
            f.alpha_composite(img)
            imgs.append(f.convert("RGB"))
        label(d, (4, r * fh + 4), name)
        imgs[0].save(os.path.join(PREVIEW_DIR, name + ".gif"), save_all=True, append_images=imgs[1:],
                     duration=int(1000 / data["anims"][name]["fps"]), loop=0)
    for x in range(0, sheet.width, fw):
        d.line([(x, 0), (x, sheet.height)], fill=(255, 255, 255, 50))
    for y in range(0, sheet.height, fh):
        d.line([(0, y), (sheet.width, y)], fill=(255, 255, 255, 50))
    sheet.save(os.path.join(PREVIEW_DIR, "animations.png"))


def write_outfit_preview(data, bodies, pages, palettes):
    """Park-mode outfits on a few bodies and poses."""
    comp = Compositor(data, bodies, pages)
    bg = (40, 70, 170, 255)
    fw, fh = FRAME_W * 3, FRAME_H * 3
    hair_c = {h["id"]: h["color"] for h in palettes["hairColors"]}
    skins = [t["color"] for t in palettes["skinTones"]]
    fits = [
        ("league", {}, {"jersey": "#1d2a5c", "trim": "#f2c230"}, "crew", None),
        ("tee + long shorts", {"wear": {"sleeveShort": "#d62b2b", "shortsLong": "#26262c"}, "shorts": "#26262c",
                               "shoe": "#f2f2f4", "sole": "#d62b2b"}, {"jersey": "#d62b2b", "trim": "#f2f2f4"},
         "fade", None),
        ("compression + headband", {"wear": {"sleeveShort": "#26262c", "sleeveLong": "#26262c"},
                                    "shorts": "#2c5fd6", "headwear": ("headband", "#f2f2f4"),
                                    "shoe": "#26262c", "sole": "#f2f2f4"}, {"jersey": "#f2f2f4", "trim": "#2c5fd6"},
         "afro", None),
        ("retro tube socks", {"wear": {"sockTall": "#f2f2f4"}, "sock": "#f2f2f4", "shorts": "#f07a1a",
                              "headwear": ("wide_headband", "#f07a1a"), "shoe": "#f2f2f4", "sole": "#26262c"},
         {"jersey": "#1fa6a0", "trim": "#f07a1a"}, "high_top", "mustache"),
        ("sleeve + wristbands", {"wear": {"armSleeveNear": "#f2f2f4", "wristband": "#f2c230"},
                                 "shorts": "#7a3fc4", "shoe": "#f2c230", "sole": "#7a3fc4",
                                 "headwear": ("tied_headband", "#d62b2b")},
         {"jersey": "#7a3fc4", "trim": "#f2c230"}, "cornrows", "goatee"),
        ("long sleeve tee", {"wear": {"sleeveShort": "#2f9e4f", "sleeveLong": "#2f9e4f", "shortsLong": "#9a9ca6",
                                      "wristband": "#f2f2f4"},
                             "shorts": "#9a9ca6", "shoe": "#2f9e4f", "sole": "#f2f2f4"},
         {"jersey": "#2f9e4f", "trim": "#f2f2f4"}, "locs", "beard"),
    ]
    poses = [("idle", 0), ("run", 3), ("shoot", 4), ("dance_two_step", 1), ("victory_arms_up", 4)]
    ch = fh - fh // 4
    sheet = Image.new("RGBA", (len(poses) * fw + 150, len(fits) * ch + 8), bg)
    d = ImageDraw.Draw(sheet)
    for r, (name, outfit, colors, hair, facial) in enumerate(fits):
        look = {"skin": skins[(r + 1) % len(skins)], "hair": hair, "facial": facial,
                "hairColor": hair_c["black"], "outfit": outfit}
        d.text((6, r * ch + ch // 2), name, fill=(255, 255, 255, 255))
        for c, (anim, i) in enumerate(poses):
            img = comp.frame(MID_BODY, anim, i, look, colors).resize((fw, fh), Image.NEAREST)
            sheet.alpha_composite(img.crop((0, fh // 4, fw, fh)), (150 + c * fw, r * ch + 4))
    sheet.save(os.path.join(PREVIEW_DIR, "outfits.png"))
    # headbands on each hair style
    styles = list(HAIR_STYLES)
    sheet = Image.new("RGBA", (len(styles) * FRAME_W * 2, 3 * (FRAME_H * 2 // 2) + 10), bg)
    for r, hw in enumerate(("headband", "wide_headband", "tied_headband")):
        for c, st in enumerate(styles):
            look = {"skin": skins[c % len(skins)], "hair": st, "hairColor": hair_c["black"],
                    "outfit": {"headwear": (hw, ["#d62b2b", "#f2f2f4", "#2c5fd6"][r])}}
            img = comp.frame(MID_BODY, "idle", 0, look, {"jersey": "#26262c", "trim": "#f2f2f4"})
            img = img.resize((FRAME_W * 2, FRAME_H * 2), Image.NEAREST).crop((0, 56, FRAME_W * 2, FRAME_H + 56))
            sheet.alpha_composite(img, (c * FRAME_W * 2, r * FRAME_H + 4))
    sheet.save(os.path.join(PREVIEW_DIR, "headbands.png"))
    # every shirt print, as a tee, in a few poses
    poses = [("idle", 0), ("run", 3), ("shoot", 4), ("dribble_run", 6), ("victory_arms_up", 4)]
    cw, chh = FRAME_W * 3, int(FRAME_H * 3 * 0.62)
    sheet = Image.new("RGBA", (len(poses) * cw + 110, len(PRINTS) * chh), bg)
    d = ImageDraw.Draw(sheet)
    for r, (pid, (label, _)) in enumerate(PRINTS.items()):
        d.text((6, r * chh + chh // 2), label, fill=(255, 255, 255, 255))
        look = {"skin": skins[r % len(skins)], "hair": ["crew", "afro", "fade", "cornrows"][r % 4],
                "hairColor": hair_c["black"], "outfit": {"print": pid, "wear": {"sleeveShort": "#f2f2f4"},
                                                         "shorts": "#26262c", "shoe": "#f2f2f4"}}
        for c, (anim, i) in enumerate(poses):
            img = comp.frame(MID_BODY, anim, i, look, {"jersey": "#f2f2f4", "trim": "#26262c"})
            img = img.resize((cw, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.3), cw,
                                                                      int(FRAME_H * 3 * 0.92)))
            sheet.alpha_composite(img, (110 + c * cw, r * chh))
    sheet.save(os.path.join(PREVIEW_DIR, "shirt_prints.png"))
    # the brown suit (OUTFIT_PRESETS.brown_suit in outfit.ts)
    suit = {"print": "suit_brown", "shorts": "#6e4222", "sock": "#6e4222", "shoe": "#3b2416", "sole": "#1c120c",
            "wear": {"sleeveShort": "#7a4a26", "sleeveLong": "#7a4a26", "shortsLong": "#6e4222",
                     "pantsLong": "#6e4222"}}
    poses = [("idle", 0), ("walk", 2), ("run", 3), ("shoot", 4), ("dribble", 0), ("dance_two_step", 1),
             ("victory_bow", 4), ("victory_cool", 3)]
    sheet = Image.new("RGBA", (len(poses) * cw, 2 * chh), bg)
    for r, (sk, hair, fac) in enumerate([(skins[1], "fade", "goatee"), (skins[3], "afro", "beard")]):
        look = {"skin": sk, "hair": hair, "facial": fac, "hairColor": hair_c["black"], "outfit": suit}
        for c, (anim, i) in enumerate(poses):
            img = comp.frame(MID_BODY, anim, i, look, {"jersey": "#7a4a26", "trim": "#4e2c14"})
            img = img.resize((cw, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.3), cw,
                                                                      int(FRAME_H * 3 * 0.92)))
            sheet.alpha_composite(img, (c * cw, r * chh))
    sheet.save(os.path.join(PREVIEW_DIR, "brown_suit.png"))
    # the banana suit (OUTFIT_PRESETS.banana_suit in outfit.ts)
    banana = {"print": "banana_top", "legPrint": "banana_peel", "shorts": "#ffe44a", "sock": "#ffe44a",
              "shoe": "#f2f2f4", "sole": "#5a3a14",
              "wear": {"sleeveShort": "#efe2a8", "shortsLong": "#ffe44a", "pantsLong": "#ffe44a"}}
    poses = [("idle", 0), ("walk", 2), ("run", 3), ("shoot", 4), ("dribble", 0), ("air_guitar", 5),
             ("dance_two_step", 1), ("victory_arms_up", 4)]
    sheet = Image.new("RGBA", (len(poses) * cw, 2 * chh), bg)
    for r, (sk, hair, fac) in enumerate([(skins[1], "crew", None), (skins[3], "afro", "goatee")]):
        look = {"skin": sk, "hair": hair, "facial": fac, "hairColor": hair_c["black"], "outfit": banana}
        for c, (anim, i) in enumerate(poses):
            img = comp.frame(MID_BODY, anim, i, look, {"jersey": "#efe2a8", "trim": "#e0b628"})
            img = img.resize((cw, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.3), cw,
                                                                      int(FRAME_H * 3 * 0.97)))
            sheet.alpha_composite(img, (c * cw, r * chh))
    sheet.save(os.path.join(PREVIEW_DIR, "banana_suit.png"))
    # the hot dog suit (OUTFIT_PRESETS.hot_dog in outfit.ts)
    dog = {"print": "hot_dog", "legPrint": "hot_dog", "shorts": "#ffd228", "sock": "#ffd228",
           "shoe": "#f2f2f4", "sole": "#3c3c46", "headwear": ("hot_dog_top", "#ffffff"),
           "wear": {"sleeveShort": "#c84830", "shortsLong": "#ffd228", "pantsLong": "#ffd228"}}
    sheet = Image.new("RGBA", (len(poses) * cw, 2 * chh), bg)
    for r, (sk, fac) in enumerate([(skins[1], None), (skins[3], "goatee")]):
        look = {"skin": sk, "hair": "afro", "facial": fac, "hairColor": hair_c["black"], "outfit": dog}
        for c, (anim, i) in enumerate(poses):
            img = comp.frame(MID_BODY, anim, i, look, {"jersey": "#c84830", "trim": "#962e20"})
            img = img.resize((cw, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.3), cw,
                                                                      int(FRAME_H * 3 * 0.97)))
            sheet.alpha_composite(img, (c * cw, r * chh))
    sheet.save(os.path.join(PREVIEW_DIR, "hot_dog_suit.png"))
    # the rocket car (OUTFIT_PRESETS.rocket_car in outfit.ts)
    car = {"print": "rocket_car_body", "legPrint": "rocket_car", "shorts": "#1e64e6", "sock": "#1e64e6",
           "shoe": "#1c1c22", "sole": "#1c1c22", "headwear": ("rocket_car_top", "#ffffff"),
           "wear": {"sleeveShort": "#1e64e6", "sleeveLong": "#3a3a44", "shortsLong": "#1e64e6",
                    "pantsLong": "#1e64e6"}}
    poses = [("idle", 0), ("dribble", 0), ("dribble", 3), ("dribble_run", 2), ("run", 3), ("shoot", 4),
             ("dunk_basic", 4), ("air_guitar", 5)]
    sheet = Image.new("RGBA", (len(poses) * cw, chh + 40), bg)
    look = {"skin": skins[2], "hair": None, "facial": None, "hairColor": hair_c["black"], "outfit": car}
    for c, (anim, i) in enumerate(poses):
        img = comp.frame(MID_BODY, anim, i, look, {"jersey": "#1e64e6", "trim": "#ff8c1e"})
        rec = frame_obj(bodies, MID_BODY, anim, i)
        if rec["ball"]:
            bx, by = rec["ball"]
            ball = ball_layer((bx / SCALE, by / SCALE), 0)
            bimg = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
            _blit_rgba(bimg, ball)
            img.alpha_composite(bimg.resize(img.size, Image.NEAREST))
        img = img.resize((cw, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.2), cw, FRAME_H * 3))
        sheet.alpha_composite(img, (c * cw, 0))
    sheet.save(os.path.join(PREVIEW_DIR, "rocket_car.png"))
    # park store items: hats, parachute pants, cowboy boots
    def colorsys_hex(h):
        import colorsys
        r, g_, b = colorsys.hls_to_rgb(h, 0.55, 0.75)
        return "#%02x%02x%02x" % (int(r * 255), int(g_ * 255), int(b * 255))
    hats = [("top_hat", "#1c1c22"), ("cap_forward", "#d62b2b"), ("cap_backward", "#2c5fd6"), ("halo", None),
            ("cat_ears", "#2a2a30"), ("fedora", "#6b5a48"), ("goat_head", "#eeeade"), ("fishbowl", None),
            ("propeller_hat_0", None)]
    fits = [{"headwear": (h, c or "#ffffff")} for h, c in hats]
    fits += [{"shorts": c, "legPrint": "parachute", "sock": c,
              "wear": {"shortsLong": c, "pantsLong": c}} for c in ("#8a3cf0", "#ff4fb3", "#2ee06a", "#ff3b3b")]
    fits.append({"boots": ("#5c2e14", "#c48a4a", "#24160c")})
    fits.append({"boots": ("#1e1c22", "#1e1c22", "#121014"), "shorts": "#2a3a6e", "legPrint": "parachute",
                 "sock": "#2a3a6e", "wear": {"shortsLong": "#2a3a6e", "pantsLong": "#2a3a6e"}})
    cell_w, cell_h = FRAME_W * 3, int(FRAME_H * 3 * 0.66)
    sheet = Image.new("RGBA", (len(fits) * cell_w // 2 + 40, 2 * cell_h), bg)
    for k, outfit in enumerate(fits):
        hide = HEADWEAR_HIDES.get(outfit.get("headwear", ("",))[0], [])
        look = {"skin": skins[k % len(skins)], "hair": None if "hair" in hide else ["afro", "fade", "crew"][k % 3],
                "facial": None if "facial" in hide else "goatee", "hairColor": hair_c["black"], "outfit": outfit}
        img = comp.frame(MID_BODY, "idle", 0, look, {"jersey": "#f2f2f4", "trim": "#26262c"})
        img = img.resize((cell_w, FRAME_H * 3), Image.NEAREST).crop((0, int(FRAME_H * 3 * 0.3), cell_w,
                                                                       FRAME_H * 3))
        col, row = k % ((len(fits) + 1) // 2), k // ((len(fits) + 1) // 2)
        sheet.alpha_composite(img, (col * cell_w, row * cell_h))
    sheet.save(os.path.join(PREVIEW_DIR, "store_items.png"))
    # every tintable hat in six colors (HAT_COLOR_OPTIONS in outfit.ts), plus the fixed-color ones
    variants = {
        "top_hat": ["#1c1c22", "#f0f0f0", "#7a3ac8", "#c82830", "#2e8250", "#6e5032"],
        "cap_forward": ["#d62828", "#1c1c22", "#2c5fd6", "#f0f0f0", "#2ea050", "#ffc828"],
        "cap_backward": ["#2c5fd6", "#d62828", "#1c1c22", "#ff7828", "#f064aa", "#2ea050"],
        "fedora": ["#6b5a48", "#464650", "#1c1c22", "#c4aa78", "#962832", "#f0f0f0"],
        "cat_ears": ["#28282e", "#f0f0f0", "#f08cb4", "#e68c3c", "#9696a0", "#7a3ac8"],
        "goat_head": ["#eeeade", "#28282e", "#825a3c", "#c8c8cd", "#e6be8c", "#a0785a"],
        "fixed": ["halo", "fishbowl", "propeller_hat_0", "propeller_hat_1", "propeller_hat_2", "propeller_hat_3"],
    }
    cw_, ch_ = 26 * 4, 30 * 4
    sheet = Image.new("RGBA", (6 * cw_, len(variants) * ch_), bg)
    for r, (hat, cols) in enumerate(variants.items()):
        for c, colr in enumerate(cols):
            hw = (colr, "#ffffff") if hat == "fixed" else (hat, colr)
            hide = HEADWEAR_HIDES.get(hw[0], [])
            look = {"skin": skins[(r + c) % len(skins)], "hair": None if "hair" in hide else "afro",
                    "facial": None if "facial" in hide else "goatee", "hairColor": hair_c["black"],
                    "outfit": {"headwear": hw}}
            img = comp.frame(MID_BODY, "idle", 0, look, {"jersey": "#2c5fd6", "trim": "#f2f2f4"})
            f_ = frame_obj(bodies, MID_BODY, "idle", 0)
            hx, hy = f_["head"][1] / SCALE, f_["head"][2] / SCALE
            crop = img.crop((int((hx - 5) * SCALE), int((hy - 8) * SCALE), int((hx + 21) * SCALE),
                             int((hy + 22) * SCALE)))
            sheet.alpha_composite(crop.resize((cw_, ch_), Image.NEAREST), (c * cw_, r * ch_))
    sheet.save(os.path.join(PREVIEW_DIR, "hat_colors.png"))
    # developer tee shifting color while running, and the propeller hat spinning
    gif = []
    for i in range(48):
        t = i / 12
        look = {"skin": skins[1], "hair": None, "hairColor": hair_c["black"],
                "outfit": {"wear": {"sleeveShort": colorsys_hex((t / 4) % 1)}, "shorts": "#26262c",
                           "shoe": "#f2f2f4", "headwear": ("propeller_hat_%d" % (i % 4), "#fff")}}
        img = comp.frame(MID_BODY, "run", i % 12, look, {"jersey": colorsys_hex((t / 4) % 1), "trim": "#f2f2f4"})
        f_ = Image.new("RGBA", img.size, bg)
        f_.alpha_composite(img)
        gif.append(f_.resize((FRAME_W * 3, FRAME_H * 3), Image.NEAREST).convert("RGB"))
    gif[0].save(os.path.join(PREVIEW_DIR, "developer_tee.gif"), save_all=True, append_images=gif[1:],
                duration=83, loop=0)


def write_moves_preview(comp, bodies, names=None, out="dribble_moves"):
    """previews/dribble_moves.png and previews/dribble_moves.gif: the
    dribble-button moves with their effects and the ball, on a wide canvas
    (the effects reach past the frame)."""
    look = {"skin": "#8d5a3b", "hair": "afro", "facial": None, "hairColor": "#1a1618"}
    team = {"jersey": "#d62b2b", "trim": "#f2f2f4"}
    k = 2
    spill = FX_SPILL * SCALE
    ball_img = Image.new("RGBA", (BALL_CELL, BALL_CELL), (0, 0, 0, 0))
    _blit_rgba(ball_img, ball_layer((5.5, 5.5), 0))
    ball_img = ball_img.resize((BALL_CELL * SCALE, BALL_CELL * SCALE), Image.NEAREST)
    names = names or ["move_cross_up", "move_double_cross", "move_hesi_burst", "move_stepback"]
    rows, gif = [], []
    for name in names:
        row = []
        n = len(bodies[MID_BODY]["frames"][name])
        for c in range(n):
            rec = frame_obj(bodies, MID_BODY, name, c)
            wide = Image.new("RGBA", (FRAME_W * SCALE + 2 * spill, FRAME_H * SCALE), (52, 60, 92, 255))
            body = Image.new("RGBA", wide.size, (0, 0, 0, 0))
            fx = rec.get("fx") or [None, None]
            if fx[0]:
                _composite(body, comp.piece(comp.bodies[MID_BODY]["pieces"], fx[0][0], None), fx[0][1] + spill, fx[0][2])
            body.alpha_composite(comp.frame(MID_BODY, name, c, look, team), (spill, 0))
            if fx[1]:
                _composite(body, comp.piece(comp.bodies[MID_BODY]["pieces"], fx[1][0], None), fx[1][1] + spill, fx[1][2])
            if rec["ball"]:
                depth = rec["ballDepth"] or 0
                bx = rec["ball"][0] + spill - BALL_CELL * SCALE / 2
                by = rec["ball"][1] + depth * 4 * SCALE - BALL_CELL * SCALE / 2
                ball = Image.new("RGBA", wide.size, (0, 0, 0, 0))
                _composite(ball, ball_img, bx, by)
                if depth < 0:
                    ball.alpha_composite(body)
                    body = ball
                else:
                    body.alpha_composite(ball)
            wide.alpha_composite(body)
            wide = wide.crop((spill // 2, int(FRAME_H * SCALE * 0.2), wide.width - spill // 2, FRAME_H * SCALE))
            row.append(wide.resize((wide.width * k // SCALE, wide.height * k // SCALE), Image.NEAREST))
            gif.append(row[-1].convert("RGB"))
        rows.append(row)
    cw, ch = rows[0][0].size
    sheet = Image.new("RGBA", (cw * max(len(r) for r in rows), ch * len(rows)), (24, 24, 34, 255))
    d = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            sheet.alpha_composite(cell, (c * cw, r * ch))
        d.text((4, r * ch + 3), names[r], fill=(255, 255, 255))
    sheet.save(os.path.join(PREVIEW_DIR, out + ".png"))
    gif[0].save(os.path.join(PREVIEW_DIR, out + ".gif"), save_all=True, append_images=gif[1:], duration=80, loop=0)


def write_boots_preview(comp):
    """previews/cowboy_boots.png: three colorways (foot, shaft, heel) standing, walking, running."""
    cells = []
    for fit in [("#5c2e14", "#c48a4a", "#24160c"), ("#1e1c22", "#1e1c22", "#121014"),
                ("#e8e4dc", "#b8322c", "#2a1a10")]:
        for anim, i in [("idle", 0), ("walk", 2), ("run", 3)]:
            img = comp.frame(MID_BODY, anim, i, {"skin": "#8d5a3b", "hair": "afro", "facial": None,
                                                 "hairColor": "#1a1618", "outfit": {"boots": fit}},
                             {"jersey": "#f2f2f4", "trim": "#26262c"})
            bb = img.getbbox()
            img = img.crop((bb[0] - 6, bb[1] + (bb[3] - bb[1]) * 2 // 3, bb[2] + 6, bb[3] + 3))
            cell = Image.new("RGBA", img.size, (200, 214, 230, 255))
            cell.alpha_composite(img)
            cells.append(cell.resize((cell.width * 3, cell.height * 3), Image.NEAREST))
    w, h = max(c.width for c in cells), max(c.height for c in cells)
    sheet = Image.new("RGBA", (w * 3, h * 3), (255, 255, 255, 255))
    for k, c in enumerate(cells):
        sheet.paste(c, ((k % 3) * w, (k // 3) * h))
    sheet.save(os.path.join(PREVIEW_DIR, "cowboy_boots.png"))


def main():
    with open(os.path.join(RN_DIR, "palettes.json")) as f:
        palettes = json.load(f)
    data, bodies, pages = build_all()
    write_rn(data, bodies, pages)
    pages = DiskPages(os.path.join(RN_DIR, "atlas"), len(pages))     # previews read the written pages back
    ball, ball_meta = build_ball_sheet()
    ball.save(os.path.join(SPRITE_DIR, "ball.png"))
    with open(os.path.join(SPRITE_DIR, "ball.json"), "w") as f:
        json.dump(ball_meta, f, indent=2)
    write_previews(data, bodies, pages, palettes)
    write_outfit_preview(data, bodies, pages, palettes)
    write_boots_preview(Compositor(data, bodies, pages))
    write_moves_preview(Compositor(data, bodies, pages), bodies)
    write_moves_preview(Compositor(data, bodies, pages), bodies,
                        ["move_hesi_cross_up", "move_legs_triple_up", "move_behind_back_up", "move_spin"],
                        "dribble_combos")
    write_moves_preview(Compositor(data, bodies, pages), bodies, list(DEF_ANIMS), "defense_reactions")
    per = {}
    for (w, h), g in zip(data["pages"], data["pageGroups"]):
        per[g] = per.get(g, 0) + w * h * 4 / 1e6
    npieces = len(data["pieces"]) + sum(len(b["pieces"]) for b in bodies.values())
    print("pieces: %d  pages: %d  total ~%.0f MB decoded" % (npieces, len(pages), sum(per.values())))
    body_all = {}
    for g, v in per.items():
        b_, grp = g.split("/")
        body_all.setdefault(b_, {})[grp] = round(v, 1)
    print("MB per group for", MID_BODY, body_all[MID_BODY])
    print("hair/facial/headwear MB:", {g: v for g, v in body_all.items() if g in ("hair", "facial", "headwear")})
    sizes = {b: os.path.getsize(os.path.join(RN_DIR, "bodies", b + ".json")) for b in bodies}
    print("data: meta %.1f MB, per body %.2f-%.2f MB" % (
        os.path.getsize(os.path.join(RN_DIR, "spriteData.json")) / 1e6, min(sizes.values()) / 1e6,
        max(sizes.values()) / 1e6))
    print("standing height (atlas px):", data["standingHeight"])


if __name__ == "__main__":
    main()
