#!/usr/bin/env python3
"""Media members for post-game interviews: 15 reporters as front-view
pixel-art portraits in the coach's headshot style (64 x 64 art px, a dark
outline, light from the upper left), each with the coach's five mouth frames
(closed, small, open, wide, blink) so they talk the same way.

A mix of TV sideline reporters and radio hosts with station mics, a
podcaster, newspaper writers and columnists, a stats guy and
a blogger: men and women, young and old, every skin tone, and a spread of
hair, facial hair, glasses and clothes. Colors are baked in (no tinting).

Writes integration/react-native/media/:
  <id>.png       the reporter's 5 frames side by side (256 px each)
  reporters.json id, name, outlet, role and the frame order, for the app
and previews/media_reporters.png, previews/media_talking.gif.

Run:  python3 tools/generate_media.py
"""
import json
import math
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_logos as lg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "integration", "react-native", "media")
PREVIEW = os.path.join(ROOT, "previews")
N, SCALE, CX = 64, 4, 32
FRAMES = ["closed", "small", "open", "wide", "blink"]     # the coach's order (coach/lines.ts COACH_FRAMES)
OUTLINE = (28, 22, 32)
WARM_DARK = (72, 26, 12)
EYE_WHITE, PUPIL, MOUTH_IN, TEETH = (241, 235, 226), (40, 30, 26), (70, 20, 24), (238, 232, 220)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shades(c):
    """hi, base, s1, s2, s3 of a colour, lit from the upper left."""
    return {"hi": mix(c, (255, 255, 255), 0.22), "base": c, "s1": mix(c, (20, 14, 24), 0.25),
            "s2": mix(c, (20, 14, 24), 0.45), "s3": mix(c, (10, 6, 12), 0.65)}


def skin(c):
    c = hexrgb(c)
    return {"hi": mix(c, (255, 255, 255), 0.16), "base": c, "s1": mix(c, WARM_DARK, 0.24),
            "s2": mix(c, WARM_DARK, 0.42), "s3": mix(c, (42, 12, 6), 0.62),
            "lip": mix(mix(c, WARM_DARK, 0.3), (176, 70, 74), 0.22)}


SKINS = {k: skin(v) for k, v in {"light": "#F2C8A0", "medium": "#D9A778", "tan": "#B67E52", "brown": "#8A5634",
                                  "deep": "#5A3522"}.items()}
HAIR = {k: shades(hexrgb(v)) for k, v in {"black": "#1E1814", "dark": "#3B2518", "brown": "#6B4226",
                                           "auburn": "#8C3A1E", "blond": "#C9A25A", "grey": "#A8A29A",
                                           "white": "#DCD8D2", "red": "#A8442A"}.items()}


def ellipse(cx, cy, rx, ry):
    out = set()
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                out.add((x, y))
    return out


def lit(x, y, cx, cy, rx, ry):
    """-1 (shadow) .. 1 (lit), light from the upper left."""
    return -((x + 0.5 - cx) / rx) * 0.6 - ((y + 0.5 - cy) / ry) * 0.8


def tone(pal, l, hi=0.45, lo=-0.3):
    return pal["hi"] if l > hi else pal["s1"] if l < lo else pal["base"]


# a 2 x 5 font for the call signs on the mic flags
MINI_FONT = {"7": ["11", "01", "01", "10", "10"], "4": ["10", "10", "11", "01", "01"],
             "C": ["11", "10", "10", "10", "11"], "N": ["11", "11", "11", "11", "11"],
             "S": ["11", "10", "11", "01", "11"], "L": ["10", "10", "10", "10", "11"],
             "F": ["11", "10", "11", "10", "10"]}

HEAD = (CX, 28.5, 11.5, 13.0)                             # centre x, y and radii of the face


def head_px():
    return ellipse(*HEAD)


# ------------------------------------------------------------------ the parts
def body(px, spec):
    """Shoulders and clothes, the neck."""
    top = spec["top"]
    c = shades(hexrgb(spec.get("color", "#2B3A67")))
    inner = shades(hexrgb(spec.get("inner", "#F2F2F4")))
    shoulders = set()
    for y in range(46, N):
        u = min(1.0, (y - 46) / 8)
        hw = 13 + 18 * math.sqrt(u)
        for x in range(N):
            if abs(x + 0.5 - CX) <= hw:
                shoulders.add((x, y))
    sk = SKINS[spec["skin"]]
    for y in range(38, 52):                               # the neck, in the chin's shadow
        for x in range(CX - 5, CX + 5):
            px[(x, y)] = sk["s2"] if y < 43 else (sk["base"] if x < CX + 1 else sk["s1"])
    for (x, y) in shoulders:
        l = -((x + 0.5 - CX) / 30) * 0.7 - ((y - 46) / 18) * 0.2
        px[(x, y)] = tone(c, l, 0.4, -0.25)
        if top == "flannel" and ((x // 3 + y // 3) % 2 == 0):
            px[(x, y)] = mix(px[(x, y)], (20, 14, 24), 0.35)
        if top == "flannel" and (x % 6 == 0 or y % 6 == 0):
            px[(x, y)] = mix(px[(x, y)], (240, 230, 210), 0.35)
    dx = lambda x: abs(x + 0.5 - CX)  # noqa: E731
    if top in ("suit", "blazer", "cardigan", "vest"):
        # a V opening down the front showing the shirt or blouse, lapels either side
        for (x, y) in shoulders:
            depth = (y - 46)
            if dx(x) < 1.5 + depth * 0.55 and y < 62:
                px[(x, y)] = tone(inner, -0.1 if x >= CX else 0.2)
            elif dx(x) < 3.0 + depth * 0.55 and y < 62 and top != "cardigan":
                px[(x, y)] = c["s2"] if x >= CX else c["hi"]   # lapels
        if spec.get("tie"):
            t = shades(hexrgb(spec["tie"]))
            for y in range(47, 63):
                w = 0 if y < 49 else 1
                for x in range(CX - 1 - w, CX + 1 + w):
                    px[(x, y)] = t["hi"] if x < CX else t["base"]
            px[(CX - 1, 47)] = t["s1"]
            px[(CX, 47)] = t["s1"]
        if spec.get("bowtie"):
            t = shades(hexrgb(spec["bowtie"]))
            for (x, y) in ellipse(CX - 2.5, 47.5, 2.2, 1.6) | ellipse(CX + 2.5, 47.5, 2.2, 1.6):
                px[(x, y)] = t["base"] if x < CX else t["s1"]
            px[(CX - 1, 47)] = t["s2"]
            px[(CX, 47)] = t["s2"]
        if top == "vest":                                 # sweater vest over a shirt and tie
            for (x, y) in shoulders:
                if dx(x) > 9 + (y - 46) * 0.3:
                    px[(x, y)] = tone(inner, -0.2 if x > CX else 0.2)   # the shirt sleeves
    elif top == "hoodie":
        for (x, y) in shoulders:                          # the hood bunched round the neck
            if y < 50 and dx(x) < 9:
                px[(x, y)] = c["s2"] if dx(x) < 6 else c["s1"]
        for side in (-1, 1):                              # drawstrings
            x = CX + side * 3 - (1 if side < 0 else 0)
            for y in range(50, 58):
                px[(x, y)] = (236, 236, 236)
    elif top == "polo":
        for side in (-1, 1):
            for k in range(6):
                for j in range(3 + (k > 2)):
                    px[(int(CX + side * (4 + k * 0.9 + j) - (1 if side < 0 else 0)), 46 + k)] = \
                        c["hi"] if j < 2 else c["s2"]
        for y in range(50, 57):
            px[(CX - 1, y)] = c["s2"]
    elif top == "tee":
        for x in range(CX - 6, CX + 6):
            px[(x, 46)] = c["s1"]
    if top in ("blazer", "cardigan") and spec.get("neckline") == "round":
        for (x, y) in shoulders:
            if y < 49 and dx(x) < 5:
                px[(x, y)] = sk["base"] if x < CX else sk["s1"]
    return shoulders


def face(px, spec, mouth):
    sk = SKINS[spec["skin"]]
    hcx, hcy, hrx, hry = HEAD
    for (x, y) in head_px():
        l = lit(x, y, hcx, hcy, hrx, hry)
        c = sk["hi"] if l > 0.55 else sk["s1"] if l < -0.35 else sk["base"]
        if y > 36 and abs(x + 0.5 - CX) > 6:
            c = sk["s1"]                                   # jaw shadow
        px[(x, y)] = c
    for side in (-1, 1):                                  # ears
        ex = CX + side * 12
        for (x, y) in ellipse(ex, 29.5, 2.0, 3.2):
            px[(x, y)] = sk["s1"] if side > 0 else sk["base"]
        px[(int(ex) - (1 if side < 0 else 0), 29)] = sk["s2"]
    brow = HAIR[spec.get("brows", spec.get("hair_color", "dark"))]
    for side in (-1, 1):                                  # brows
        for k in range(4):
            x = int(CX + side * (2 + k)) - (1 if side < 0 else 0)
            y = 25 - (1 if k in (1, 2) and spec.get("arched") else 0)
            px[(x, y)] = brow["s1"] if spec.get("thick_brows") or k < 3 else brow["base"]
            if spec.get("thick_brows"):
                px[(x, y - 1)] = brow["base"]
    for side in (-1, 1):                                  # eyes
        x0 = int(CX + side * 4) - (2 if side < 0 else 0)
        if mouth == "blink":
            for x in range(x0, x0 + 3):
                px[(x, 28)] = sk["s3"]
        else:
            px[(x0, 28)] = EYE_WHITE
            px[(x0 + 1, 28)] = PUPIL
            px[(x0 + 2, 28)] = EYE_WHITE
            for x in range(x0, x0 + 3):
                px[(x, 27)] = sk["s1"]
            if spec.get("lashes"):
                px[(x0 + (3 if side > 0 else -1), 27)] = PUPIL
        if spec.get("age", 0) >= 2:
            px[(x0 + (3 if side > 0 else -1), 29)] = sk["s1"]   # crow's feet
    for y in range(28, 33):                               # nose
        px[(CX, y)] = sk["base"] if y < 32 else sk["s1"]
        px[(CX - 1, y)] = sk["hi"] if y < 31 else sk["base"]
    for p_, c_ in (((CX - 2, 33), "s2"), ((CX + 1, 33), "s2"), ((CX - 1, 33), "s1"), ((CX, 33), "s1")):
        px[p_] = sk[c_]
    if spec.get("blush"):
        for side in (-1, 1):
            for x in range(3):
                px[(int(CX + side * (6 + x)) - (1 if side < 0 else 0), 32)] = mix(sk["base"], (220, 90, 100), 0.3)
    if spec.get("age", 0) >= 2:
        for side in (-1, 1):                              # cheek lines
            for y in (34, 35):
                px[(int(CX + side * 6) - (1 if side < 0 else 0), y)] = sk["s1"]
    lip = hexrgb(spec["lipstick"]) if spec.get("lipstick") else sk["lip"]
    my = 36
    if mouth in ("closed", "blink"):
        for x in range(CX - 3, CX + 3):
            px[(x, my)] = sk["s3"]
        if spec.get("smile"):
            px[(CX - 4, my - 1)] = sk["s3"]
            px[(CX + 3, my - 1)] = sk["s3"]
        px[(CX - 1, my + 1)] = lip
        px[(CX, my + 1)] = lip
        if spec.get("lipstick"):
            for x in range(CX - 2, CX + 2):
                px[(x, my - 1)] = mix(lip, (255, 255, 255), 0.1) if x != CX - 1 else lip
                px[(x, my + 1)] = lip
    else:
        h = {"small": 1, "open": 2, "wide": 3}[mouth]
        w = {"small": 2, "open": 3, "wide": 3}[mouth]
        for y in range(my, my + h):
            for x in range(CX - w, CX + w):
                px[(x, y)] = MOUTH_IN
        if h >= 2:
            for x in range(CX - w + 1, CX + w - 1):
                px[(x, my)] = TEETH
        for x in range(CX - w + 1, CX + w - 1):
            px[(x, my + h)] = lip
        if spec.get("lipstick"):
            for x in range(CX - w + 1, CX + w - 1):
                px[(x, my - 1)] = lip


def facial_hair(px, spec, mouth):
    kind = spec.get("facial")
    if not kind:
        return
    h = HAIR[spec.get("facial_color", spec.get("hair_color", "dark"))]
    hcx, hcy, hrx, hry = HEAD
    open_ = {"closed": 0, "blink": 0, "small": 1, "open": 2, "wide": 3}[mouth]
    if kind in ("beard", "stubble"):
        for (x, y) in head_px():
            if y >= 31 and abs(x + 0.5 - CX) > 3 or y >= 38 or (y >= 34 and abs(x + 0.5 - CX) > 2.5):
                if 36 <= y < 37 + open_ and abs(x + 0.5 - CX) < 3.5:
                    continue                              # the mouth shows through
                if kind == "stubble":
                    px[(x, y)] = mix(px[(x, y)], h["base"], 0.45)
                else:
                    px[(x, y)] = tone(h, lit(x, y, hcx, hcy + 6, hrx, hry))
        if kind == "beard":
            for x in range(CX - 6, CX + 6):               # a little fuller under the chin
                px[(x, 42)] = h["s1"]
    if kind in ("beard", "mustache", "goatee"):
        for x in range(CX - 4, CX + 4):
            px[(x, 35)] = h["base"] if x < CX + 1 else h["s1"]
        px[(CX - 4, 36)] = h["s1"]
        px[(CX + 3, 36)] = h["s2"]
    if kind == "goatee":
        for y in range(38 + open_, 42):
            for x in range(CX - 2, CX + 2):
                px[(x, y)] = h["base"] if x < CX else h["s1"]


def hair(px, spec, back):
    """Back layer (behind the head and shoulders) or front layer (over the head)."""
    style = spec.get("hair")
    if not style:
        return
    h = HAIR[spec.get("hair_color", "dark")]
    hcx, hcy, hrx, hry = HEAD

    def cap(top_y, side_y, extra=0.8, pal=h, fade=False):
        for (x, y) in ellipse(hcx, hcy - 0.5, hrx + extra, hry + extra):
            dxn = abs(x + 0.5 - CX)
            hairline = top_y + (side_y - top_y) * min(1.0, max(0.0, (dxn - 4) / 7.5)) ** 1.2
            if y < hairline:
                c = tone(pal, lit(x, y, hcx, hcy - 6, hrx, hry))
                if fade and dxn > 8.5 and y > hcy - 8:
                    c = mix(px.get((x, y), c), pal["base"], 0.5)
                px[(x, y)] = c

    if back:
        if style in ("long", "long_wavy"):
            for (x, y) in ellipse(CX, 33, 15.5, 20) :
                if y > 26 and y < 54:
                    wav = (style == "long_wavy" and (y // 3) % 2 == 0)
                    px[(x, y)] = h["s1"] if (x >= CX + 6 or wav) else h["base"]
        if style == "braids":
            for k in range(-5, 6):
                if abs(k) < 3:
                    continue
                x = CX + k * 2.6
                for y in range(26, 56):
                    for xx in (int(x), int(x) + 1):
                        px[(xx, y)] = h["base"] if (y + k) % 3 else h["s2"]
        if style == "bob":
            for (x, y) in ellipse(CX, 29, 14.5, 13.5):
                if y > 24:
                    px[(x, y)] = h["s1"]
        if style == "ponytail":
            for t in range(16):
                for (x, y) in ellipse(CX + 12 + t * 0.15, 26 + t * 1.3, 2.8 - t * 0.1, 1.6):
                    px[(x, y)] = h["s1"] if t > 8 else h["base"]
        if style == "afro_puff":
            for (x, y) in ellipse(CX + 1, 13, 9.5, 8.5):
                px[(x, y)] = tone(h, lit(x, y, CX + 1, 13, 9.5, 8.5))
                if (x * 7 + y * 3) % 11 == 0:
                    px[(x, y)] = h["s1"]
        if style == "hijab":
            cloth = shades(hexrgb(spec["hijab"]))
            for (x, y) in ellipse(CX, 30, 15.5, 17.5) | {(x, y) for x in range(CX - 15, CX + 15) for y in range(40, 52)}:
                px[(x, y)] = tone(cloth, lit(x, y, CX, 30, 15.5, 17.5))
        return
    # ---- front
    if style in ("short", "slick", "long", "long_wavy", "bob", "ponytail", "bun", "braids", "curly"):
        side = {"short": 26, "slick": 25, "long": 33, "long_wavy": 33, "bob": 37, "ponytail": 25, "bun": 25,
                "braids": 24, "curly": 26}[style]
        top = {"short": 20, "slick": 20, "long": 21, "long_wavy": 21, "bob": 22, "ponytail": 20, "bun": 20,
               "braids": 19, "curly": 20}[style]
        cap(top, side, 1.4 if style == "curly" else 0.8)
        if style == "curly":
            for (x, y) in ellipse(hcx, hcy - 0.5, hrx + 1.6, hry + 1.6):
                if y < 21 and (x + y) % 3 == 0:
                    px[(x, y)] = h["s1"]
        if style in ("long", "long_wavy", "bob"):
            for side_ in (-1, 1):                         # side curtains over the cheeks
                for y in range(22, side + 3):
                    for k in range(3):
                        x = int(CX + side_ * (9 + k)) - (1 if side_ < 0 else 0)
                        px[(x, y)] = h["s1"] if side_ > 0 else h["base"]
            if spec.get("bangs"):
                for x in range(CX - 8, CX + 8):
                    for y in range(19, 23 - (1 if abs(x + 0.5 - CX) > 5 else 0)):
                        px[(x, y)] = h["base"] if x < CX + 2 else h["s1"]
            else:                                         # a side part
                for y in range(16, 21):
                    px[(CX - 4, y)] = h["s2"]
        if style == "slick":
            for k in range(6):
                px[(CX - 7 + k * 2, 17 + (k % 2))] = h["hi"]   # comb lines catching the light
            for y in range(16, 21):
                px[(CX - 5, y)] = h["s2"]                 # side part
        if style == "braids":
            for k in range(-3, 4):                        # cornrows over the top
                x = CX + k * 3
                for y in range(16, 21):
                    px[(x, y)] = h["s2"]
        if style == "bun":
            for (x, y) in ellipse(CX, 13.5, 4.2, 3.6):
                px[(x, y)] = tone(h, lit(x, y, CX, 13.5, 4.2, 3.6))
        if style == "short" and spec.get("fade"):
            for (x, y) in list(px):
                if abs(x + 0.5 - CX) > 9 and 20 <= y <= 27 and px[(x, y)] in h.values():
                    px[(x, y)] = mix(SKINS[spec["skin"]]["s1"], h["base"], 0.55)
    if style == "bald_ring":
        for (x, y) in head_px():                          # a shine on the dome
            if lit(x, y, *HEAD) > 0.75 and y < 22:
                px[(x, y)] = mix(SKINS[spec["skin"]]["hi"], (255, 255, 255), 0.35)
        for side_ in (-1, 1):
            for y in range(21, 30):
                for k in range(2):
                    px[(int(CX + side_ * (10 + k)) - (1 if side_ < 0 else 0), y)] = h["base"] if k == 0 else h["s1"]
    if style == "combover":
        for k in range(5):
            y = 16 + k
            for x in range(CX - 9 + k, CX + 8 - k):
                if (x + k) % 2 == 0:
                    px[(x, y)] = h["base"]
        for side_ in (-1, 1):
            for y in range(21, 29):
                px[(int(CX + side_ * 11) - (1 if side_ < 0 else 0), y)] = h["base"]
    if style == "afro_puff":
        cap(19, 24, 0.8)
    if style == "hijab":
        cloth = shades(hexrgb(spec["hijab"]))
        face_open = ellipse(CX, 30.5, 9.0, 11.0)
        for (x, y) in ellipse(CX, 29, 13.0, 14.5):
            if (x, y) not in face_open or y < 21:
                px[(x, y)] = tone(cloth, lit(x, y, CX, 29, 13.0, 14.5))
        for x in range(CX - 8, CX + 8):                   # the folded edge round the face
            px[(x, 20)] = cloth["hi"]


def hat(px, spec):
    kind = spec.get("hat")
    if not kind:
        return
    c = shades(hexrgb(spec.get("hat_color", "#3A3A44")))
    if kind == "fedora":
        for (x, y) in ellipse(CX, 15.5, 10.5, 7.0):
            if y <= 18:
                px[(x, y)] = tone(c, lit(x, y, CX, 13, 10.5, 6))
        for x in range(CX - 3, CX + 3):                   # the pinch at the top
            px[(x, 9)] = c["s2"]
        band = shades(hexrgb(spec.get("band", "#1C1C20")))
        for x in range(CX - 10, CX + 10):
            for y in (17, 18):
                px[(x, y)] = band["base"] if x < CX + 4 else band["s1"]
        px[(CX + 6, 16)] = (232, 222, 196)                # a press card in the band
        px[(CX + 7, 16)] = (232, 222, 196)
        px[(CX + 6, 15)] = (232, 222, 196)
        for x in range(CX - 16, CX + 16):                 # the brim
            dx = (x + 0.5 - CX) / 16
            y0 = 19 + int(round(dx * dx * 1.2))
            for y in (y0, y0 + 1):
                px[(x, y)] = c["s1"] if y == y0 + 1 else c["base"]
    elif kind == "beanie":
        for (x, y) in ellipse(CX, 20, 12.8, 9.5):
            if y <= 20:
                px[(x, y)] = tone(c, lit(x, y, CX, 15, 12.8, 8))
                if x % 2 == 0:
                    px[(x, y)] = mix(px[(x, y)], (20, 14, 24), 0.18)   # knit ribs
        for x in range(CX - 13, CX + 13):                 # the folded cuff
            for y in (19, 20, 21):
                px[(x, y)] = c["s1"] if y == 21 else c["base"]
        for (x, y) in ellipse(CX, 9.5, 2.6, 2.3):         # pom-pom
            px[(x, y)] = (236, 236, 236) if lit(x, y, CX, 9.5, 2.6, 2.3) > -0.2 else (200, 200, 206)
    elif kind == "cap_back":
        for (x, y) in ellipse(CX, 21, 12.8, 10.5):
            if y <= 21:
                px[(x, y)] = tone(c, lit(x, y, CX, 15, 12.8, 8))
        for x in range(CX - 3, CX + 3):                   # the strap gap at the front (backwards)
            for y in (19, 20):
                px[(x, y)] = SKINS[spec["skin"]]["s1"] if y == 20 else c["s2"]


def glasses(px, spec):
    kind = spec.get("glasses")
    if not kind:
        return
    fr = hexrgb(spec.get("frames", "#1E1E24"))
    lens = mix(EYE_WHITE, (170, 200, 230), 0.25)
    for side in (-1, 1):
        x0 = int(CX + side * 4) - (2 if side < 0 else 0)
        box = [(x, y) for x in range(x0 - 1, x0 + 4) for y in range(26, 31)]
        for (x, y) in box:
            edge = x in (x0 - 1, x0 + 3) or y in (26, 30)
            if kind == "round" and (x, y) in ((x0 - 1, 26), (x0 + 3, 26), (x0 - 1, 30), (x0 + 3, 30)):
                continue
            if edge:
                px[(x, y)] = fr
            elif px.get((x, y)) == EYE_WHITE:
                px[(x, y)] = lens
        if kind == "thick":
            for x in range(x0 - 1, x0 + 4):
                px[(x, 25)] = fr
    px[(CX - 1, 27)] = fr                                 # the bridge
    px[(CX, 27)] = fr
    for side in (-1, 1):                                  # arms to the ears
        x = int(CX + side * 9) - (1 if side < 0 else 0)
        px[(x, 27)] = fr


def gear(px, spec):
    """Role gear and jewellery, drawn last (in front)."""
    for g in spec.get("gear", ()):
        if g == "lanyard":
            col = hexrgb(spec.get("lanyard", "#D22630"))
            for t in range(13):
                for side in (-1, 1):
                    x = int(CX + side * (6 - t * 0.35)) - (1 if side < 0 else 0)
                    px[(x, 46 + t)] = col
            for x in range(CX - 3, CX + 3):               # the press badge
                for y in range(58, 64):
                    px[(x, y)] = (246, 246, 240) if y > 59 else col
            px[(CX - 1, 61)] = (60, 60, 70)
            px[(CX, 61)] = (60, 60, 70)
        elif g == "mic":
            flag = shades(hexrgb(spec.get("flag", "#D22630")))
            for t in range(12):                           # the handle, up from the bottom corner
                x, y = int(CX + 13 - t * 0.35), 63 - t
                px[(x, y)] = (40, 40, 46)
                px[(x + 1, y)] = (70, 70, 80)
            for x in range(CX + 7, CX + 14):              # the station flag (a cube on the mic)
                for y in range(47, 52):
                    px[(x, y)] = flag["base"] if x < CX + 12 else flag["s1"]
            call = spec.get("call", "7")[:2]
            x = CX + 8 + (1 if len(call) == 1 else 0)
            for ch in call:                               # the station's call sign on the flag
                for r, row in enumerate(MINI_FONT[ch]):
                    for k, bit in enumerate(row):
                        if bit == "1":
                            px[(x + k, 47 + r)] = (250, 250, 250)
                x += 3
            for (x, y) in ellipse(CX + 10.5, 43.5, 3.4, 3.4):   # the mic head
                l = lit(x, y, CX + 10.5, 43.5, 3.4, 3.4)
                px[(x, y)] = (220, 224, 232) if l > 0.4 else (120, 124, 136) if l < -0.3 else (170, 174, 186)
                if (x + y) % 2 == 0 and l < 0.4:
                    px[(x, y)] = (92, 96, 108)            # the mesh
        elif g in ("headset", "headphones"):
            col = shades(hexrgb(spec.get("gear_color", "#202028")))
            r = 13.2 if g == "headset" else 14.0
            for k in range(60):                           # the band over the head
                a = math.pi + k * math.pi / 59
                x, y = int(CX + math.cos(a) * r), int(26 + math.sin(a) * 12.5)
                if y < 26:
                    px[(x, y)] = col["base"]
                    px[(x, y + 1)] = col["s1"]
            cup = (2.6, 3.6) if g == "headset" else (3.4, 4.6)
            for side in (-1, 1):
                for (x, y) in ellipse(CX + side * 12.5, 29.5, *cup):
                    px[(x, y)] = tone(col, lit(x, y, CX + side * 12.5, 29.5, *cup))
            if g == "headset":                            # the boom mic round to the mouth
                for t in range(11):
                    x, y = int(CX - 12 + t * 0.8), int(31 + t * 0.45)
                    px[(x, y)] = col["base"]
                for (x, y) in ellipse(CX - 3.5, 36, 1.6, 1.3):
                    px[(x, y)] = col["s1"]
        elif g == "earrings":
            col = hexrgb(spec.get("earring", "#F2C230"))
            for side in (-1, 1):
                x = int(CX + side * 12) - (1 if side < 0 else 0)
                if spec.get("hoops"):
                    for (xx, yy) in ((x, 33), (x - 1, 34), (x + 1, 34), (x, 35)):
                        px[(xx, yy)] = col
                else:
                    px[(x, 33)] = col
        elif g == "pencil":
            for t in range(7):
                x, y = CX + 10 + t, 22 + int(t * 0.3)
                px[(x, y)] = (240, 196, 50) if t < 5 else (240, 170, 150) if t == 5 else (60, 50, 40)
        elif g == "pearls":
            for k in range(11):
                a = math.pi * (0.15 + 0.7 * k / 10)
                x, y = int(CX - math.cos(a) * 6), int(46 + math.sin(a) * 4)
                px[(x, y)] = (246, 242, 232) if k % 2 == 0 else (214, 208, 196)
        elif g == "scarf":
            col = shades(hexrgb(spec.get("scarf", "#B83A4B")))
            for x in range(CX - 8, CX + 8):
                for y in range(43, 48):
                    px[(x, y)] = col["base"] if (x + y) % 4 else col["s1"]
            for y in range(48, 60):                       # the tail hanging down the front
                for x in range(CX + 2, CX + 6):
                    px[(x, y)] = col["s1"] if x == CX + 5 else col["base"]


# ------------------------------------------------------------------ the reporters
REPORTERS = [
    dict(id="dana_brooks", name="Dana Brooks", outlet="Channel 7 Sports", role="TV sideline reporter",
         skin="light", hair="long", hair_color="blond", lashes=True, lipstick="#C0475A", smile=True, arched=True,
         top="blazer", color="#C8303C", inner="#F4F0EA", neckline="round", gear=("mic", "earrings"), flag="#1D4FB8",
         call="7"),
    dict(id="marcus_hale", name="Marcus Hale", outlet="Courtside Network", role="TV sideline reporter",
         skin="brown", hair="short", fade=True, hair_color="black", facial="beard", smile=True,
         top="suit", color="#1E2A4A", inner="#E8EEF6", tie="#C8A030", gear=("mic",), flag="#D22630", call="CN"),
    dict(id="walt_pruitt", name="Walt Pruitt", outlet="The Daily Ledger", role="Veteran beat writer",
         skin="medium", hair="bald_ring", hair_color="white", brows="grey", age=3, glasses="round",
         frames="#6B4A2A", top="suit", color="#7A6A4E", inner="#F0E8D8", bowtie="#8C1E2A", hat="fedora",
         hat_color="#5A4A3A", gear=("pencil",)),
    dict(id="rico_vega", name="Rico Vega", outlet="1050 The Fan", role="Sports-talk radio host",
         skin="tan", hair="slick", hair_color="black", facial="goatee", thick_brows=True,
         top="polo", color="#2E6B3A", gear=("mic",), flag="#E8772E", call="F"),
    dict(id="jess_tran", name="Jess Tran", outlet="Full Court Pod", role="Podcaster",
         skin="medium", hair="ponytail", hair_color="black", lashes=True, glasses="square", frames="#C0304A",
         top="hoodie", color="#6A4CC8", gear=("earrings",), smile=True),
    dict(id="kev_okafor", name="Kev Okafor", outlet="Rim Report", role="Blogger",
         skin="deep", hair="short", hair_color="black", facial="stubble", hat="beanie", hat_color="#E8772E",
         top="hoodie", color="#2B2B33", smile=True),
    dict(id="priya_shah", name="Priya Shah", outlet="Metro Sports Desk", role="Reporter",
         skin="tan", hair="long_wavy", hair_color="black", lashes=True, lipstick="#A0475A", smile=True,
         arched=True,
         top="blazer", color="#3A3A46", inner="#F2F2F4", gear=("lanyard",), lanyard="#1D9BD8"),
    dict(id="gary_feld", name="Gary Feld", outlet="Numbers Game", role="Stats analyst",
         skin="light", hair="combover", hair_color="brown", age=2, glasses="thick", frames="#2A2A30",
         top="vest", color="#8A2E3A", inner="#E6ECF4", tie="#2B3A67", gear=("pencil", "lanyard"),
         lanyard="#2E6B3A"),
    dict(id="bill_thornton", name="Bill Thornton", outlet="Channel 4 News", role="TV sports anchor",
         skin="light", hair="slick", hair_color="grey", brows="grey", facial="mustache", facial_color="grey",
         age=2, top="suit", color="#2A2A30", inner="#F4F4F6", tie="#1D4FB8", gear=("mic",), flag="#2E8B4A",
         call="4", smile=True),
    dict(id="nia_carter", name="Nia Carter", outlet="Hoops Weekly", role="Magazine writer",
         skin="brown", hair="afro_puff", hair_color="black", lashes=True, lipstick="#9A3050", blush=True,
         top="blazer", color="#E8B030", inner="#2A2A30", neckline="round", gear=("earrings", "lanyard"),
         hoops=True, lanyard="#2A2A30", smile=True),
    dict(id="keisha_moore", name="Keisha Moore", outlet="SportsLine TV", role="TV sideline reporter",
         skin="deep", hair="braids", hair_color="black", lashes=True, lipstick="#B04060", arched=True, smile=True,
         top="blazer", color="#D2406A", inner="#F4F0EA", neckline="round", gear=("mic", "earrings"),
         flag="#2A2A30", call="SL"),
    dict(id="elena_petrova", name="Elena Petrova", outlet="Euro Hoops", role="International correspondent",
         skin="light", hair="bun", hair_color="auburn", lashes=True, glasses="round", frames="#B08030",
         top="blazer", color="#2E3E5A", inner="#F2F0EA", gear=("scarf", "lanyard"), scarf="#B83A4B",
         lanyard="#F2C230"),
    dict(id="sam_whitaker", name="Sam Whitaker", outlet="The Press Box", role="Columnist",
         skin="medium", hair="curly", hair_color="red", facial="beard", facial_color="red", thick_brows=True,
         top="flannel", color="#9A2A2A", gear=("lanyard",), lanyard="#2B3A67"),
    dict(id="tony_russo", name="Tony \"T-Bone\" Russo", outlet="Russo's Corner (AM 660)", role="Call-in show host",
         skin="tan", hair="short", hair_color="dark", facial="mustache", thick_brows=True, age=2,
         hat="cap_back", hat_color="#1D4FB8", top="tee", color="#ECECEC", gear=("pencil",)),
    dict(id="mia_lin", name="Mia Lin", outlet="The Gazette", role="Columnist",
         skin="light", hair="bob", hair_color="black", bangs=True, lashes=True,
         lipstick="#C04A6A", blush=True, top="blazer", color="#2E8A8A", inner="#F2EEE4", neckline="round",
         gear=("earrings", "lanyard"), lanyard="#C8303C", smile=True),
]


def draw(spec, mouth):
    px = {}
    hair(px, spec, back=True)
    body(px, spec)
    face(px, spec, mouth)
    facial_hair(px, spec, mouth)
    hair(px, spec, back=False)
    hat(px, spec)
    glasses(px, spec)
    gear(px, spec)
    filled = {p for p in px if 0 <= p[0] < N and 0 <= p[1] < N}
    for (x, y) in list(filled):                            # one dark outline round everything
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n not in filled and 0 <= n[0] < N and 0 <= n[1] < N:
                px[n] = OUTLINE
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    for (x, y), c in px.items():
        if 0 <= x < N and 0 <= y < N:
            img.putpixel((x, y), c + (255,))
    return img.resize((N * SCALE, N * SCALE), Image.NEAREST)


def build():
    os.makedirs(OUT, exist_ok=True)
    meta = {"_comment": "AUTO-GENERATED by tools/generate_media.py. Each <id>.png holds the frames side by side.",
            "size": N * SCALE, "frames": FRAMES, "reporters": []}
    for spec in REPORTERS:
        strip = Image.new("RGBA", (N * SCALE * len(FRAMES), N * SCALE), (0, 0, 0, 0))
        for i, f in enumerate(FRAMES):
            strip.alpha_composite(draw(spec, f), (i * N * SCALE, 0))
        strip.save(os.path.join(OUT, spec["id"] + ".png"), optimize=True)
        meta["reporters"].append({k: spec[k] for k in ("id", "name", "outlet", "role")})
    with open(os.path.join(OUT, "reporters.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(OUT, "images.ts"), "w") as fh:
        fh.write("// AUTO-GENERATED by tools/generate_media.py - do not edit by hand.\n")
        fh.write("import type { ImageSourcePropType } from 'react-native';\n\n")
        fh.write("/** Each reporter's frame strip, required lazily. */\n")
        fh.write("export const REPORTER_IMAGES: Record<string, () => ImageSourcePropType> = {\n")
        for spec in REPORTERS:
            fh.write("  %s: () => require('./%s.png'),\n" % (spec["id"], spec["id"]))
        fh.write("};\n")


def previews():
    s = N * SCALE // 2
    cols = 5
    rows = (len(REPORTERS) + cols - 1) // cols
    cw, ch = s + 40, s + 56
    sheet = Image.new("RGB", (cw * cols + 20, ch * rows + 20), (24, 20, 58))
    d = ImageDraw.Draw(sheet)
    for i, spec in enumerate(REPORTERS):
        x, y = 20 + (i % cols) * cw, 14 + (i // cols) * ch
        d.rectangle((x - 4, y - 4, x + s + 3, y + s + 3), fill=(48, 30, 104), outline=(244, 235, 208), width=2)
        im = draw(spec, "closed").resize((s, s), Image.NEAREST)
        sheet.paste(im, (x, y), im)
        d.text((x, y + s + 8), spec["name"].upper()[:22], fill=(242, 194, 48))
        d.text((x, y + s + 22), spec["outlet"][:24], fill=(244, 235, 208))
    sheet.save(os.path.join(PREVIEW, "media_reporters.png"))
    # everyone talking at once (the coach's talking cycle)
    cycle = [1, 2, 3, 2, 1, 0, 2, 3, 1, 0, 0, 0, 4, 0]
    t = N * SCALE // 4
    frames = []
    for k in cycle:
        img = Image.new("RGB", (t * 5 + 12, t * 3 + 12), (24, 20, 58))
        for i, spec in enumerate(REPORTERS):
            f = (k + i) % len(cycle)
            im = draw(spec, FRAMES[cycle[f]]).resize((t, t), Image.NEAREST)
            img.paste(im, (6 + (i % 5) * t, 6 + (i // 5) * t), im)
        frames.append(img)
    frames[0].save(os.path.join(PREVIEW, "media_talking.gif"), save_all=True, append_images=frames[1:],
                   duration=110, loop=0)


if __name__ == "__main__":
    build()
    previews()
    print("wrote %d reporters to %s" % (len(REPORTERS), os.path.relpath(OUT, ROOT)))
