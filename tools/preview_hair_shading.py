#!/usr/bin/env python3
"""Hair shading check: previews/hair_shading_check.png.

Close-ups of a dark style (buzz, black) and a light one (flow, blond) drawn
the way the game draws them: the body, then the hair mask tinted with the
hair colour, then the detail layer on top untinted. Columns: side-on with
the classic renderer, then the 360 renderer side-on (E) and at an angle (SE)
before the shading calibration and after it.

Run:  python3 tools/preview_hair_shading.py [--out file.png]
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import generate_sprites as G  # noqa: E402
import render3d as R3  # noqa: E402

R3.G = G
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [("buzz", "black", (0x1E, 0x18, 0x14)), ("flow", "blond", (0xC9, 0xA2, 0x5A))]
SKIN = (0x8A, 0x56, 0x34)
SLOT = {"skin": SKIN, "jersey": (210, 50, 50), "trim": (250, 250, 250), "shorts": (30, 30, 36), "sock": (240, 240, 244),
        "shoe": (170, 172, 180), "sole": (72, 72, 82)}
Z = 10                    # screen px per art px
POSE = ("idle", 0)


def over(dst, src):
    a = src[3] / 255.0
    return tuple(int(round(dst[i] * (1 - a) + src[i] * a)) for i in range(3))


def body_colour(tag):
    tag = G.split_tag(tag)[0]
    if tag in G.FIXED:
        return G.FIXED[tag][:3]
    slot, shade, alpha = G.TINTED[tag]
    c = SLOT.get(slot, (200, 200, 200))
    if shade:
        c = over(c, shade)
    return c


def draw(bald, mask, detail, hair_rgb, box):
    """The game's draw: body, hair mask tinted (alpha only), detail on top."""
    x0, y0, x1, y1 = box
    im = Image.new("RGB", ((x1 - x0) * Z, (y1 - y0) * Z), (92, 120, 168))
    px = im.load()
    r = G.MASK_RES
    for y in range(y0, y1):
        for x in range(x0, x1):
            for sy in range(Z):
                for sx in range(Z):
                    c = px[(x - x0) * Z + sx, (y - y0) * Z + sy]
                    t = bald.get((x, y))
                    if t is not None:
                        c = body_colour(t)
                    m = mask.get((x * r + sx * r // Z, y * r + sy * r // Z))
                    if m:
                        c = over(c, hair_rgb + (m[3],))
                    d = detail.get((x, y))
                    if d:
                        c = over(c, d)
                    px[(x - x0) * Z + sx, (y - y0) * Z + sy] = c
    return im


def head_box(bald, mask, info_head=None):
    xs = [x // G.MASK_RES for x, _ in mask] or [0]
    ys = [y // G.MASK_RES for _, y in mask] or [0]
    return (min(xs) - 4, min(ys) - 3, max(xs) + 5, max(ys) + 9)


def render_case(style, rgb, mode, facing):
    fns = {n: fn for n, fn, *_ in G.ANIMS}
    pose = fns[POSE[0]]()[POSE[1]]
    if mode == "classic":
        bald, _ = G.render(pose)
        styled, _ = G.render(pose, style=style)
    else:
        saved = R3.HAIR_CAL
        R3.HAIR_CAL = None if mode == "before" else saved
        bald, info = R3.render_compat(pose, G.DIR_YAW[facing])
        styled = info["restyle"](style, None)
        R3.HAIR_CAL = saved
    mask, detail = G.overlay_layers(bald, styled, "hair", style)
    return bald, mask, detail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "previews", "hair_shading_check.png"))
    args = ap.parse_args()
    G.use_body(G.MID_BODY)
    cols = [("classic", "E", "side-on, classic"), ("before", "E", "360 side-on, before"),
            ("before", "SE", "360 angled, before"), ("after", "E", "360 side-on, after"),
            ("after", "SE", "360 angled, after")]
    tiles = []
    for style, name, rgb in CASES:
        row = []
        for mode, facing, label in cols:
            bald, mask, detail = render_case(style, rgb, mode, facing)
            row.append((draw(bald, mask, detail, rgb, head_box(bald, mask)), label))
        tiles.append(("%s, %s" % (style, name), row))
    cw = max(t.width for _, row in tiles for t, _ in row) + 16
    ch = max(t.height for _, row in tiles for t, _ in row) + 34
    sheet = Image.new("RGB", (cw * len(cols) + 110, ch * len(tiles) + 10), (236, 236, 240))
    d = ImageDraw.Draw(sheet)
    for r, (title, row) in enumerate(tiles):
        d.text((8, r * ch + ch // 2), title, fill=(30, 30, 40))
        for c, (im, label) in enumerate(row):
            x, y = 110 + c * cw, r * ch + 26
            sheet.paste(im, (x, y))
            d.text((x, y - 16), label, fill=(30, 30, 40))
    sheet.save(args.out)
    print("wrote", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
