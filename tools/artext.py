"""Arabic shaping + rasterising helpers (HarfBuzz + FreeType)."""
import re
import unicodedata
from functools import lru_cache

import freetype
import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from scipy import ndimage

SS = 4  # supersampling for rasterising


@lru_cache(None)
def font_file(name, wght=None):
    """static instance of a (variable) font -> path"""
    import os

    src = f"fonts/{name}.ttf"
    if wght is None:
        return src
    dst = f"work/fontcache/{name}-{wght}.ttf"
    if not os.path.exists(dst):
        os.makedirs("work/fontcache", exist_ok=True)
        f = TTFont(src)
        instancer.instantiateVariableFont(f, {"wght": wght}, inplace=True)
        tmp = f"{dst}.{os.getpid()}"  # parallel workers may all get here on the first build
        f.save(tmp)
        try:
            os.replace(tmp, dst)
        except PermissionError:  # Windows: another worker already finished it and has it open
            os.remove(tmp)
            if not os.path.exists(dst):
                raise
    return dst


class Font:
    def __init__(s, name, wght, px):
        """px may be fractional: em size in output pixels"""
        s.path = font_file(name, wght)
        s.px = px
        s.ft = freetype.Face(s.path)
        s.ft.set_char_size(int(round(px * SS * 64)), 0, 72, 72)
        s.hb = hb.Font(hb.Face(hb.Blob.from_file_path(s.path)))
        s.upem = s.hb.face.upem
        s.cmap = set(c for c, _ in s.ft.get_chars())
        s.cache = {}

    def has(s, ch):
        return ord(ch) in s.cmap

    def shape(s, text, rtl, feats=None):
        b = hb.Buffer()
        b.add_str(text)
        b.direction = "rtl" if rtl else "ltr"
        b.script = "Arab" if rtl else "Latn"
        b.language = "ar" if rtl else "en"
        hb.shape(s.hb, b, feats or {"kern": True, "liga": True})
        k = s.px / s.upem
        return [(i.codepoint, i.cluster, p.x_advance * k, p.x_offset * k, p.y_offset * k) for i, p in zip(b.glyph_infos, b.glyph_positions)]

    def glyph(s, gid):
        """-> (coverage array at SS resolution, left, top) in SS pixels"""
        if gid not in s.cache:
            s.ft.load_glyph(gid, freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
            g = s.ft.glyph
            b = g.bitmap
            a = np.array(b.buffer, np.uint8).reshape(b.rows, b.pitch)[:, : b.width] if b.rows else np.zeros((0, 0), np.uint8)
            s.cache[gid] = (a, g.bitmap_left, g.bitmap_top)
        return s.cache[gid]


AR = re.compile("[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
MIRROR = dict(zip("()[]<>{}«»", ")(][><}{»«"))


def runs(text):
    """Split a logical-order line (paragraph direction RTL) into visual-order (LTR) runs: [(string, is_rtl)].
    Private-use characters are treated as neutral objects (icons)."""
    from bidi import get_display  # noqa: F401  (python-bidi used for levels)
    from bidi.algorithm import get_empty_storage, get_base_level, get_embedding_levels, explicit_embed_and_overrides, resolve_weak_types, resolve_neutral_types, resolve_implicit_levels, reorder_resolved_levels

    raise NotImplementedError


def bidi_levels(text):
    """Small UBA subset adequate for our strings: RTL paragraph, L runs, EN numbers, neutrals."""
    n = len(text)
    t = []
    for c in text:
        b = unicodedata.bidirectional(c)
        if 0xE000 <= ord(c) <= 0xF8FF:
            b = "ON"
        t.append({"AL": "R", "AN": "EN"}.get(b, b))
    for i in range(n):  # combining marks take type of previous
        if t[i] == "NSM":
            t[i] = t[i - 1] if i else "R"
    for i in range(1, n - 1):  # separators inside numbers
        if t[i] in ("ES", "CS") and t[i - 1] == "EN" and t[i + 1] == "EN":
            t[i] = "EN"
    for i in range(n):  # terminators adjacent to numbers
        if t[i] == "ET" and ((i and t[i - 1] == "EN") or (i + 1 < n and t[i + 1] == "EN")):
            t[i] = "EN"
    last = "R"
    for i in range(n):  # W7: EN after L becomes L
        if t[i] in ("L", "R"):
            last = t[i]
        elif t[i] == "EN" and last == "L":
            t[i] = "L"
    i = 0
    while i < n:
        if t[i] not in ("L", "R", "EN"):
            j = i
            while j < n and t[j] not in ("L", "R", "EN"):
                j += 1
            a = t[i - 1] if i else "R"
            b = t[j] if j < n else "R"
            r = "L" if a == "L" and b == "L" else "R"
            for k in range(i, j):
                t[k] = r
            i = j
        else:
            i += 1
    return [1 if x == "R" else 2 for x in t]


def visual_runs(text):
    """-> runs in visual left-to-right order as (logical_substring, rtl)"""
    lv = bidi_levels(text)
    rs = []
    i = 0
    while i < len(text):
        j = i
        while j < len(text) and lv[j] == lv[i]:
            j += 1
        rs.append((text[i:j], lv[i] == 1))
        i = j
    return rs[::-1]


def outline(fill, r):
    """grow coverage (float 0..1 at SS resolution) by r output pixels"""
    if r <= 0:
        return fill
    d = ndimage.distance_transform_edt(fill < 0.5)
    return np.clip(r * SS + 0.5 - d, 0, 1)


def down(a):
    h, w = a.shape
    return a[: h // SS * SS, : w // SS * SS].reshape(h // SS, SS, w // SS, SS).mean((1, 3))


def layout(font, text, latin=None, icon_adv=None, track=0.0):
    """Lay a logical line out; returns (items, width): items = ('g', font, gid, x, y) | ('i', char, x, adv); x in px.
    boundaries = list of advance edges suitable for slicing."""
    x = 0.0
    items, cuts = [], [0.0]
    for s, rtl in visual_runs(text):
        parts = [p for p in re.split("([-])", s) if p]
        if rtl:
            parts = parts[::-1]
        for p in parts:
            if len(p) == 1 and 0xE000 <= ord(p) <= 0xF8FF:
                adv = icon_adv(p) if icon_adv else 0
                items.append(("i", p, x, adv))
                x += adv
                cuts.append(x)
                continue
            # split by font coverage
            segs, cur, cf = [], "", None
            for ch in p:
                f = font if (font.has(ch) and not (latin and ch.isascii() and ch.isalpha())) or latin is None else latin
                if ch == " " and cf:
                    f = cf
                if f is not cf and cur:
                    segs.append((cur, cf))
                    cur = ""
                cur += ch
                cf = f
            segs.append((cur, cf))
            if rtl:
                segs = segs[::-1]
            for q, f in segs:
                for gid, cl, adv, xo, yo in f.shape(q, rtl):
                    items.append(("g", f, gid, x + xo, yo))
                    x += adv
                    cuts.append(x)
    return items, x, cuts


def raster(items, width, height, baseline, x0=0.0):
    """coverage (float, SS resolution) of glyph items on a width x height px canvas; baseline/x0 in px"""
    W, H = int(round(width * SS)), int(round(height * SS))
    c = np.zeros((H, W), np.float32)
    for it in items:
        if it[0] != "g":
            continue
        _, f, gid, x, y = it
        a, l, t = f.glyph(gid)
        if a.size == 0:
            continue
        px = int(round((x0 + x) * SS)) + l
        py = int(round((baseline - y) * SS)) - t
        h, w = a.shape
        sx, sy = max(0, -px), max(0, -py)
        ex, ey = min(w, W - px), min(h, H - py)
        if ex <= sx or ey <= sy:
            continue
        d = c[py + sy : py + ey, px + sx : px + ex]
        np.maximum(d, a[sy:ey, sx:ex] / 255.0, out=d)
    return c
