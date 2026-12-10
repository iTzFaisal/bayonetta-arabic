"""Build Arabic .mes files: US structure/timing + Arabic text with an embedded sliced-glyph font."""
import glob
import json
import os
import re
import struct
import sys

import etcpak
import numpy as np

sys.path.insert(0, "tools")
from artext import SS, Font, down, outline, raster, visual_runs
from bntx import find_all, swz
from extract_text import segs
from mes import parse

CELL = 39  # glyph cell height used by the game
BASE = 27  # baseline row inside the cell
OUT = 1.6  # outline radius (px)
FACE = ("MarkaziText", 600, 34)
LATIN = ("MarkaziText", 600, 34)
KIND = 3  # index into the game spacing table {2,2,2,0,2}: 3 = no extra tracking, letters join
TAG = re.compile(r"\[([0-9a-f.]+)\]")


def icon_w(code):
    """advance of the inline button icons (game table at main+0xd58ff8)"""
    return 96 if 0x805E <= code <= 0x8064 else 43 if code in (0x8056, 0x8058) else 38


SP_W = 9

_tpl = {}


def templates():
    if _tpl:
        return _tpl
    for p in sorted(glob.glob("work/x/mess/jp/*.mes")) + sorted(glob.glob("work/x14/mess/*/*.mes")):
        d = open(p, "rb").read()
        t = find_all(d)
        if len(t) == 1:
            t = t[0]
            w, = struct.unpack_from("<I", d)
            w += struct.unpack_from("<I", d, w + 4)[0]
            if t.o - w == 0x2000 and (t.w, t.h) not in _tpl:
                _tpl[t.w, t.h] = (d[w:], t.dp - w, t)
    return _tpl


def fit_texture(need_w, need_h):
    c = [(w * h, w, h) for w, h in templates() if w >= need_w and h >= need_h]
    return min(c)[1:] if c else None


def encode_bc7(rgba):
    h, w = rgba.shape[:2]
    return etcpak.compress_bc7(rgba[..., [0, 1, 2, 3]].tobytes(), w, h, None)


def swizzle(lin, t, buf, dp, m=0):
    """write linear block data into block-linear surface (in place)"""
    w, h, wb, hb, bpp, bhl = t.layout(m)
    off = swz(wb, hb, bpp, bhl)
    src = np.frombuffer(lin, np.uint8).reshape(hb, wb, bpp)
    out = np.frombuffer(buf, np.uint8)
    out[dp + off[..., None] + np.arange(bpp)] = src


class Atlas:
    """collects unique slices; code = 0x1000 + index"""

    def __init__(s):
        s.idx, s.sl = {}, []
        s.blank(SP_W)

    def add(s, fill, cov):
        k = (fill.shape[1], fill.tobytes(), cov.tobytes())
        if k not in s.idx:
            s.idx[k] = len(s.sl)
            s.sl.append((fill.shape[1], fill, cov))
        return 0x1000 + s.idx[k]

    def blank(s, w):
        k = ("blank", w)
        if k not in s.idx:
            s.idx[k] = len(s.sl)
            s.sl.append((w, None, None))
        return 0x1000 + s.idx[k]

    def pack(s):
        PAD = 2
        items = sorted((i for i, g in enumerate(s.sl) if g[1] is not None), key=lambda i: -s.sl[i][0])
        for W, H in sorted(templates(), key=lambda k: (k[0] * k[1], k[0])):
            pos, x, y, ok = {}, 8, 1, True  # leave a blank column at x<8 for blank glyphs
            for i in items:
                w = s.sl[i][0]
                if x + w + PAD > W:
                    x, y = 1, y + CELL + PAD
                    if y < 8:
                        x = 8
                if y + CELL + 1 > H or x + w + PAD > W:
                    ok = False
                    break
                pos[i] = (x, y)
                x += w + PAD
            if ok and W >= 64:
                return W, H, pos
        raise RuntimeError("font atlas overflow")

    def build(s):
        W, H, pos = s.pack()
        a = np.zeros((H, W, 4), np.uint8)
        uv, met = [], []
        for i, (w, f, c) in enumerate(s.sl):
            if f is None:
                uv.append((i, 1 / W, 1 / H, 3 / W, 3 / H))
                met.append((i, float(w), float(CELL)))
                continue
            x, y = pos[i]
            # extrude edges by one pixel so bilinear filtering never shows seams
            fe, ce = np.pad(f, ((0, 0), (1, 1)), "edge"), np.pad(c, ((0, 0), (1, 1)), "edge")
            a[y : y + CELL, x - 1 : x + w + 1, 0] = a[y : y + CELL, x - 1 : x + w + 1, 2] = np.where(ce > 0, 255 - fe, 0)
            a[y : y + CELL, x - 1 : x + w + 1, 1] = np.where(ce > 0, 255, 0)
            a[y : y + CELL, x - 1 : x + w + 1, 3] = ce
            uv.append((i, x / W, y / H, (x + w) / W, (y + CELL) / H))
            met.append((i, float(w), float(CELL)))
        b, dp, t = templates()[W, H]
        b = bytearray(b)
        swizzle(encode_bc7(a), t, b, dp)
        n = len(uv)
        hdr = struct.pack("<3I", 12 + 20 * n, 0, n) + b"".join(struct.pack("<I4f", *u) for u in uv)
        hdr += struct.pack("<4I", n, 36, 36, 0) + b"".join(struct.pack("<I2fI", i, w, h, KIND) for i, w, h in met)
        tex = (len(hdr) + 16 + 0xFFF) & ~0xFFF
        hdr = bytearray(hdr.ljust(tex, b"\0"))
        struct.pack_into("<I", hdr, 4, tex)
        return bytes(hdr) + bytes(b), (W, H, n), a


class Composer:
    def __init__(s, atlas, face=FACE):
        s.at = atlas
        s.f = Font(*face)
        s.w = {}

    def line(s, text):
        """text: logical string with [tags]; -> (codes, width_px)"""
        chars, col, cur = [], [], 0
        icons = []
        pos = 0
        lead, trail = [], []
        parts = TAG.split(text)
        for i, p in enumerate(parts):
            if i % 2 == 0:
                chars += p
                col += [cur] * len(p)
            else:
                v = [int(x, 16) for x in p.split(".")]
                if v[0] in (0x8030, 0x8035):
                    cur = v[0]
                elif v[0] == 0x803F:
                    cur = 0
                elif 0x8050 <= v[0] <= 0x806F:
                    chars.append(chr(0xE000 + len(icons)))
                    icons.append(v)
                    col.append(cur)
                else:  # positional control: start or end of line
                    (trail if "".join(chars).strip() and v[0] in (0x8071, 0x8011) else lead if not "".join(chars).strip() else trail).append(v)
        t = "".join(chars)
        a = len(t) - len(t.lstrip())
        t, col = t.strip(), col[a:]
        if not t:
            return [c for v in lead + trail for c in v], 0
        # ----- lay out, integer advances
        x, items, units = 0, [], []  # units: (x0, x1, colour, icon)
        off = len(t)
        for r, rtl in visual_runs(t):
            off -= len(r)
            ps, o = [], 0
            for p in re.split("([-])", r):
                if p:
                    ps.append((p, off + o))
                o += len(p)
            for p, o in ps[::-1] if rtl else ps:
                if 0xE000 <= ord(p[0]) <= 0xF8FF:
                    units.append((x, x, col[o], icons[ord(p[0]) - 0xE000]))
                    continue
                pend = 0
                for gid, cl, adv, xo, yo in s.f.shape(p, rtl):
                    c = p[cl]
                    w = int(adv) if "ؠ" <= c <= "ۿ" and adv >= 5 else int(round(adv))
                    items.append(("g", s.f, gid, x + xo, yo))
                    if w > 0:
                        units.append((x, x + w, col[o + cl], None))
                        x += w
        # ----- rasterise each icon-delimited stretch as one bitmap (icons have zero width in x)
        M = 6
        fill = raster(items, x + 2 * M, CELL, BASE, M)
        cov = down(outline(fill, OUT))
        fill = down(fill)
        fill = np.round(fill * 255).astype(np.uint8)
        cov = np.round(cov * 255).astype(np.uint8)
        cov = np.where(cov > 250, 255, cov)
        codes = [c for v in lead for c in v]
        cur = 0
        # ink hanging over the line ends
        if cov[:, :M].any():
            codes.append(s.at.add(fill[:, M - 3 : M], cov[:, M - 3 : M]))
            x += 3
        for n, (x0, x1, c, ic) in enumerate(units):
            if c != cur:
                if cur:
                    codes.append(0x803F)
                if c:
                    codes.append(c)
                cur = c
            if ic:
                codes += ic
            else:
                codes.append(s.at.add(fill[:, M + x0 : M + x1], cov[:, M + x0 : M + x1]))
        if cur:
            codes.append(0x803F)
        e = M + units[-1][1]
        if cov[:, e:].any():
            codes.append(s.at.add(fill[:, e : e + 3], cov[:, e : e + 3]))
            x += 3
        codes += [c for v in trail for c in v]
        return codes, x + sum(icon_w(v[0]) for v in icons)


def build_file(src, tr, align=None):
    """src: path of US .mes ; tr: {english segment: arabic}; align: None, 'r' (block) or 'c' (dialogue)"""
    d = open(src, "rb").read()
    _, m1, ms = parse(d)
    at = Atlas()
    co = Composer(at)
    body, table, missing = b"", [], []
    n = len(ms)
    for (mid, orig), (a, ss) in zip(ms, segs(d)):
        w = []
        for pre, t, end in ss:
            for v in pre:
                w += v
            k = t.strip()
            if k:
                ar = tr.get(k)
                if ar is None:
                    missing.append(k)
                    ar = k
                lines = [co.line(x) for x in ar.split("|")]
                mw = max(x[1] for x in lines)
                for i, (c, lw) in enumerate(lines):
                    if i:
                        w.append(0x8000)
                    if align and lw < mw and (align == "r" or mw - lw > 2):
                        # leading controls stay first
                        j = 0
                        while j < len(c) and c[j] in (0x8010, 0x9014, 0x8070):
                            j += 2 if c[j] == 0x8010 else 1
                        c = c[:j] + [at.blank(mw - lw if align == "r" else (mw - lw) // 2)] + c[j:]
                    w += c or [0x1000]
            elif t:
                w.append(0x1000)
            if end:
                w.append(0x8002)
        table.append((mid, w))
    off = 8 + 12 * n
    tb, bb = b"", b""
    for mid, w in table:
        tb += struct.pack("<3I", mid, off + len(bb), 2 * len(w))
        bb += struct.pack(f"<{len(w)}H", *w)
    txt = struct.pack("<Ii", n, m1) + tb + bb
    fo = (4 + len(txt) + 0xFFF) & ~0xFFF
    fnt, info, img = at.build()
    out = (struct.pack("<I", fo) + txt).ljust(fo, b"\0") + fnt
    return out, info, missing, img


def load_translation():
    en = {x["id"]: x["en"] for x in json.load(open("text/en.json", encoding="utf8"))}
    ar = {}
    for f in sorted(glob.glob("text/ar_*.json")):
        ar.update(json.load(open(f, encoding="utf8")))
    fx = json.load(open("text/fixups.json", encoding="utf8")) if os.path.exists("text/fixups.json") else {}
    out = {}
    for k, v in ar.items():
        for a, b in fx.get("replace", []):
            v = v.replace(a, b)
        out[en[int(k)]] = fx.get("id", {}).get(k, v)
    return out


if __name__ == "__main__":
    from PIL import Image

    tr = load_translation()
    for n in sys.argv[1:]:
        o, info, miss, img = build_file(f"work/x/mess/us/{n}.mes", tr)
        print(n, len(o), info, "missing", miss[:3])
        bg = Image.new("RGBA", img.shape[1::-1], (60, 90, 60, 255))
        bg.alpha_composite(Image.fromarray(img))
        bg.convert("RGB").save(f"work/font_{n}.png")
