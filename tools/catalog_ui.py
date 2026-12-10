"""Catalogue unique UI sprites that need translation -> work/ui_catalog.json + numbered sheets."""
import glob
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, "tools")
from bntx import find_all
from idd import sprites

BG = (60, 60, 90)


def path(lang, b):
    p = f"work/x14/id/{lang}/{b}"
    return p if os.path.exists(p) else f"work/x/id/{lang}/{b}"


def bundles():
    """every localized bundle; those without a Spanish version come last so that sprite numbers stay stable"""
    ls = lambda l: {os.path.basename(f) for r in ("x", "x14") for f in glob.glob(f"work/{r}/id/{l}/*.idd")}
    sp, us = ls("sp"), ls("us")
    return sorted(sp) + sorted(us - sp)


def source(b):
    """the bundle the Arabic one is built from: Spanish, or US if there is no Spanish version"""
    p = path("sp", b)
    return p if os.path.exists(p) else path("us", b)


def load(lang, b):
    p = path(lang, b)
    if not os.path.exists(p):
        return None
    d = open(p, "rb").read()
    tx = [t.decode(d) for t in find_all(d)]
    out = {}
    for q, g, s, t, uv in sprites(d):
        h, w = tx[t].shape[:2]
        x0, y0, x1, y1 = round(uv[0] * w), round(uv[1] * h), round(uv[2] * w), round(uv[3] * h)
        out.setdefault((g, s), []).append((t, x0, y0, x1, y1, tx[t][y0:y1, x0:x1]))
    return out


def same(a, b):
    if a.shape != b.shape:
        return False
    if a.size == 0:
        return True
    pa = a[..., :3].astype(float) * a[..., 3:] / 255
    pb = b[..., :3].astype(float) * b[..., 3:] / 255
    return (np.abs(pa - pb).max(2) > 48).mean() < 0.004


def main():
    U, order = {}, []
    nspr = 0
    for b in bundles():
        S, E = load("sp", b), load("us", b)
        if S is None:
            S, E = E, None
        for (g, s), L in S.items():
            for k, (t, x0, y0, x1, y1, c) in enumerate(L):
                if c.size == 0 or c[..., 3].max() < 16:
                    continue
                e = E[(g, s)][k][5] if E and (g, s) in E and k < len(E[(g, s)]) else None
                if e is not None and same(c, e):
                    e, st = None, "same"
                else:
                    st = "diff" if e is not None else "nous"
                h = hashlib.md5(c.tobytes() + str(c.shape).encode()).hexdigest()[:12]
                nspr += 1
                if h not in U:
                    U[h] = dict(h=h, w=x1 - x0, hgt=y1 - y0, st=st, uses=[], img=c, en=e)
                    order.append(h)
                elif U[h]["st"] == "same" and st != "same":
                    U[h]["st"] = st
                    U[h]["en"] = e
                U[h]["uses"].append([b, g, s, k, t, x0, y0, x1, y1])
    import collections

    print("sprites", nspr, "unique", len(U), collections.Counter(u["st"] for u in U.values()))
    cat = []
    os.makedirs("work/crops", exist_ok=True)
    os.makedirs("work/sheets", exist_ok=True)
    for i, h in enumerate(order):
        u = U[h]
        u["n"] = i
        Image.fromarray(u["img"]).save(f"work/crops/{i:04d}.png")
        if u["en"] is not None and u["en"].size:
            Image.fromarray(u["en"]).save(f"work/crops/{i:04d}_en.png")
        cat.append({k: v for k, v in u.items() if k not in ("img", "en")})
    json.dump(cat, open("work/ui_catalog.json", "w"))
    for st in ("diff", "nous", "same"):
        sheets(st, [U[h] for h in order if U[h]["st"] == st])


def sheets(st, items):
    """flow layout sheets"""
    W, H = 1800, 1800
    sh, x, y, rh, k = None, 0, 0, 0, 0

    def new():
        s = Image.new("RGB", (W, H), BG)
        return s, ImageDraw.Draw(s)

    sh, d = new()
    for u in items:
        ims = [u["img"]] + ([u["en"]] if u["en"] is not None and u["en"].size else [])
        rs = []
        for im in ims:
            p = Image.fromarray(im)
            sc = min(1.0, 600 / p.width, 300 / p.height)
            if st == "same":
                sc = min(1.0, 160 / p.width, 120 / p.height)
            p = p.resize((max(1, int(p.width * sc)), max(1, int(p.height * sc))))
            b = Image.new("RGBA", p.size, BG + (255,))
            b.alpha_composite(p)
            rs.append(b.convert("RGB"))
        w = max([r.width for r in rs] + [34]) + 6
        h = sum(r.height + 1 for r in rs) + 14
        if x + w > W:
            x, y, rh = 0, y + rh + 3, 0
        if y + h > H:
            sh.save(f"work/sheets/{st}_{k:02d}.png")
            k += 1
            sh, d = new()
            x = y = rh = 0
        d.text((x + 1, y), str(u["n"]), fill=(255, 255, 0))
        yy = y + 12
        for r in rs:
            sh.paste(r, (x, yy))
            yy += r.height + 1
        x += w
        rh = max(rh, h)
    sh.save(f"work/sheets/{st}_{k:02d}.png")
    print(st, len(items), "sheets", k + 1)


if __name__ == "__main__":
    main()
