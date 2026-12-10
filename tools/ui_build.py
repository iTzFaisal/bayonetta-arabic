"""Redraw the translated text sprites inside the Spanish UI bundles (.idd)."""
import collections
import glob
import json
import os
import re
import shutil
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import etcpak
import numpy as np
from scipy import ndimage

sys.path.insert(0, "tools")
from artext import SS, Font, layout, raster
from bntx import find_all, swz
from catalog_ui import path
from idd import sprites

FACE = ("ElMessiri", 600)
SIZE = 0.94  # alef height relative to the Latin cap height
NB = 14  # distance bins outside the stroke (px)


_fonts = {}


def font(px, face=FACE):
    k = (face, round(px * 4) / 4)
    if k not in _fonts:
        _fonts[k] = Font(face[0], face[1], k[1])
    return _fonts[k]


_ref = font(100)
_a = _ref.glyph(_ref.shape("ا", True)[0][0])
ALEF = _a[2] / SS / 100  # height of isolated alef relative to the em


def load_ui():
    A = {}
    for f in sorted(glob.glob("text/ui/*.json")):
        for k, v in json.load(open(f, encoding="utf8")).items():
            A[int(k)] = v
    if os.path.exists("text/ui_fixups.json"):
        fx = json.load(open("text/ui_fixups.json", encoding="utf8"))
        for k, v in fx.items():
            if v is None:
                A.pop(int(k), None)
            else:
                A[int(k)] = {**({} if v.pop("replace", False) else A.get(int(k), {})), **v}
    return A


# ------------------------------------------------------------------ analysis of the original lettering
class Style:
    def __init__(s, im):
        """im: RGBA crop on transparency"""
        a = im[..., 3].astype(np.float32) / 255
        v = im[..., :3].max(2).astype(np.float32) / 255
        p = a * v
        hi = np.percentile(p[p > 0.1], 92) if (p > 0.1).sum() > 8 else 1.0
        core = p > 0.55 * hi
        s.dark = False
        if core.sum() < 6:
            core = a > 0.5
        s.core = core
        h = im.shape[0]
        rows = core.sum(1).astype(float)
        s.lines = s.split(rows)
        caps, bases = [], []
        for y0, y1 in s.lines:
            r = rows[y0:y1]
            top = y0
            m = np.sort(r)[-max(1, len(r) // 4) :].mean()
            b = y0 + max(i for i in range(len(r)) if r[i] > 0.38 * m) + 1
            # skip accents: the cap line is where density becomes substantial
            t = y0 + min(i for i in range(len(r)) if r[i] > 0.16 * m)
            caps.append(max(4, b - t))
            bases.append(b)
        s.caps, s.bases = caps, bases
        s.cap = float(np.median(caps)) if caps else h * 0.6
        s.pitch = float(np.median(np.diff(bases))) if len(bases) > 1 else s.cap * 1.75
        xs = np.nonzero(a.max(0) > 0.1)[0]
        s.pad = int(np.clip(xs[0] if len(xs) else 2, 1, 4))
        # ---- radial profile outside, vertical gradient inside
        d = ndimage.distance_transform_edt(~core)
        s.prof_a = np.zeros(NB + 1, np.float32)
        s.prof_c = np.zeros((NB + 1, 3), np.float32)
        col = im[..., :3].astype(np.float32)
        inner = ndimage.binary_erosion(core)
        k = inner if inner.sum() > 20 else core
        s.fill = np.median(col[k], 0) if k.any() else np.array([255.0, 255, 255])
        s.fill_a = float(np.median(a[k])) if k.any() else 1.0
        last = s.fill
        for i in range(1, NB + 1):
            m = (d > i - 0.5) & (d <= i + 0.5)
            if m.sum() > 4:
                w = a[m]
                s.prof_a[i] = w.mean()
                if w.sum() > 0.5:
                    last = (col[m] * w[:, None]).sum(0) / w.sum()
            s.prof_c[i] = last
        s.prof_a[0] = s.fill_a
        s.prof_c[0] = s.fill
        s.prof_a = np.minimum.accumulate(s.prof_a)
        s.prof_a[s.prof_a < 0.02] = 0
        # vertical gradient relative to cap height
        g = []
        for (y0, y1), b, c in zip(s.lines, bases, caps):
            for y in range(max(0, b - c), b):
                m = k[y]
                if m.sum() >= 3:
                    g.append(((b - y) / c, np.median(col[y][m], 0)))
        s.grad = None
        if len(g) > 5:
            t = np.array([x[0] for x in g])
            cs = np.array([x[1] for x in g])
            bins = [cs[(t >= q / 5) & (t <= (q + 1) / 5 + 1e-6)].mean(0) if ((t >= q / 5) & (t <= (q + 1) / 5 + 1e-6)).any() else s.fill for q in range(5)]
            if np.ptp(np.array(bins), axis=0).max() > 14:
                s.grad = np.array(bins)

    @staticmethod
    def split(rows):
        on = rows > 0
        L, i, n = [], 0, len(rows)
        while i < n:
            if on[i]:
                j = i
                while j < n and on[j]:
                    j += 1
                L.append([i, j])
                i = j
            else:
                i += 1
        if not L:
            return []
        big = max(b - a for a, b in L)
        # merge accents / dots into the neighbouring line
        out = []
        for a, b in L:
            if out and ((b - a) < 0.42 * big or (out[-1][1] - out[-1][0]) < 0.42 * big) and a - out[-1][1] < 0.45 * big:
                out[-1][1] = b
            else:
                out.append([a, b])
        # a tall block may hold several touching lines
        fin = []
        for a, b in out:
            fin.append((a, b))
        return fin


def paint(cov, st, baseline_of_row, cap, scale=1.0):
    """cov: coverage at SS res -> RGBA float premult-free image at 1x"""
    H, W = cov.shape[0] // SS, cov.shape[1] // SS
    d = ndimage.distance_transform_edt(cov < 0.5) / SS / scale
    x = np.clip(d, 0, NB)
    i = np.arange(NB + 1)
    al = np.interp(x, i, np.r_[st.prof_a[1], st.prof_a[1:]])
    al[d > NB] = 0
    c = np.stack([np.interp(x, i, np.r_[st.prof_c[1, q], st.prof_c[1:, q]]) for q in range(3)], 2)
    if st.grad is not None:
        y = np.arange(H * SS) / SS
        t = np.clip((baseline_of_row(y) - y) / cap, 0, 1) * 5 - 0.5
        f = np.stack([np.interp(t, np.arange(5), st.grad[:, q]) for q in range(3)], 1)[:, None, :]
    else:
        f = st.fill[None, None, :]
    cv = cov[..., None]
    ca = cv * st.fill_a + (1 - cv) * al[..., None]
    rgbp = cv * st.fill_a * f + (1 - cv) * al[..., None] * c
    ca = ca[: H * SS, : W * SS].reshape(H, SS, W, SS).mean((1, 3))
    rgbp = rgbp[: H * SS, : W * SS].reshape(H, SS, W, SS, 3).mean((1, 3))
    rgb = np.where(ca[..., None] > 1e-3, rgbp / np.maximum(ca[..., None], 1e-3), st.prof_c[NB])
    return np.dstack([rgb, ca * 255])


ICON = re.compile(r"\{(\d+),(\d+),(\d+),(\d+)\}")


def compose(text, w, h, st, align="c", px=None, src=None, tight=False, boxfit=False, lines_hint=None):
    """-> (RGBA uint8 h x w', font px, icons composited)"""
    icons = []

    def rep(m):
        icons.append(tuple(map(int, m.groups())))
        return chr(0xE000 + len(icons) - 1)

    text = ICON.sub(rep, text)
    L = text.split("|")
    n = len(L)
    glow = int(np.nonzero(st.prof_a > 0.04)[0].max()) if (st.prof_a > 0.04).any() else 0
    m = min(max(1, glow), 4)
    px = px or st.cap / ALEF * SIZE
    pitch0 = st.pitch if len(st.bases) > 1 else (h / max(n, 1) if n > 1 else h)
    for _ in range(40):
        f = font(px)
        gap = px * 0.12

        def iadv(c):
            r = icons[ord(c) - 0xE000]
            return (r[2] - r[0]) + 2 * gap

        lay = [layout(f, t, icon_adv=iadv) for t in L]
        tw = max(x[1] for x in lay)
        # vertical ink extents
        asc, desc = 0.0, 0.0
        ext = []
        for it, _, _ in lay:
            a = d = 0.0
            for g in it:
                if g[0] == "g":
                    b, l, t = g[1].glyph(g[2])
                    if b.size:
                        a = max(a, t / SS + g[4])
                        d = max(d, (b.shape[0] - t) / SS - g[4])
                else:
                    r = icons[ord(g[1]) - 0xE000]
                    a = max(a, (r[3] - r[1]) * 0.5 + px * ALEF * 0.5)
                    d = max(d, (r[3] - r[1]) * 0.5 - px * ALEF * 0.5)
            ext.append((a, d))
        pitch = max(pitch0 if n > 1 else 0, 0)
        if n > 1:
            avail = h - 2 * min(m, 2) - ext[0][0] - ext[-1][1]
            pitch = min(pitch0, avail / (n - 1))
            okv = pitch >= px * 0.80
        else:
            okv = ext[0][0] + ext[0][1] <= h - 2 * min(m, 1)
        if tw <= w - 2 * min(m, 2) and okv:
            break
        px *= 0.965
    # ---- baselines
    if n == 1:
        b = st.bases[0] if len(st.bases) == 1 else (h + ext[0][0] - ext[0][1]) / 2
        mm = min(m, 1)
        b = min(b, h - mm - ext[0][1])
        b = max(b, ext[0][0] + mm)
        bs = [b]
    else:
        tot = ext[0][0] + pitch * (n - 1) + ext[-1][1]
        y = (h - tot) / 2 + ext[0][0]
        bs = [y + pitch * i for i in range(n)]
    W = w
    if tight:
        W = min(w, int(np.ceil(tw)) + 2 * max(st.pad, min(m, 3)))
    cov = np.zeros((h * SS, W * SS), np.float32)
    put = []
    for (it, lw, _), b in zip(lay, bs):
        if tight and n == 1:
            x0 = (W - lw) / 2
        else:
            x0 = {"c": (W - lw) / 2, "l": min(m, 3), "r": W - lw - min(m, 3)}[align]
        np.maximum(cov, raster(it, W, h, b, x0), out=cov)
        for g in it:
            if g[0] == "i":
                r = icons[ord(g[1]) - 0xE000]
                put.append((int(round(x0 + g[2] + gap)), int(round(b - px * ALEF * 0.5 - (r[3] - r[1]) / 2)), r))

    def bl(y):
        q = np.array(bs)
        return q[np.abs((q - px * 0.3)[None, :] - y[:, None]).argmin(1)]

    out = paint(cov, st, bl, px * ALEF, 1.0)
    out = np.clip(np.round(out), 0, 255).astype(np.uint8)
    for x, y, r in put:
        ic = src[r[1] : r[3], r[0] : r[2]]
        y = int(np.clip(y, 0, max(0, h - ic.shape[0])))
        x = int(np.clip(x, 0, max(0, W - ic.shape[1])))
        ic = ic[: h - y, : W - x]
        a = ic[..., 3:].astype(np.float32) / 255
        d = out[y : y + ic.shape[0], x : x + ic.shape[1]].astype(np.float32)
        da = d[..., 3:] / 255
        oa = a + da * (1 - a)
        rgb = (ic[..., :3] * a + d[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-3)
        out[y : y + ic.shape[0], x : x + ic.shape[1]] = np.dstack([rgb, oa * 255]).round().astype(np.uint8)
    return out, px


def over(dst, src):
    a = src[..., 3:].astype(np.float32) / 255
    da = dst[..., 3:].astype(np.float32) / 255
    oa = a + da * (1 - a)
    rgb = (src[..., :3] * a + dst[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-3)
    rgb = np.where(oa > 0, rgb, src[..., :3])
    return np.dstack([rgb, oa * 255]).round().clip(0, 255).astype(np.uint8)


_lang = {}


def plates(b, g, s, k, shape):
    """the same sprite in the other languages (identical art, different text)"""
    out = []
    for l in ("us", "fr", "gr", "it", "jp", "ko", "sc", "tc"):
        p = path(l, b)
        if (l, b) not in _lang:
            if not os.path.exists(p):
                _lang[l, b] = None
            else:
                d = open(p, "rb").read()
                _lang[l, b] = ([t.decode(d) for t in find_all(d)], sprites(d))
        if _lang[l, b] is None:
            continue
        T, S = _lang[l, b]
        m = [(t, uv) for _, g2, s2, t, uv in S if g2 == g and s2 == s]
        if k < len(m):
            t, uv = m[k]
            H, W = T[t].shape[:2]
            c = T[t][round(uv[1] * H) : round(uv[3] * H), round(uv[0] * W) : round(uv[2] * W)]
            if c.shape == shape:
                out.append(c)
    return out


def draw_mixed(crop, parts, others=()):
    """erase each text box (borrow text-free pixels from other languages, else inpaint) and redraw"""
    out = crop.copy()
    H, W = out.shape[:2]
    for p in parts:
        x0, y0, x1, y1 = p["box"]
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        reg = crop[y0:y1, x0:x1]
        if reg.size == 0:
            continue
        ring = np.concatenate([reg[0], reg[-1], reg[:, 0], reg[:, -1]])
        opaque = np.median(ring[:, 3]) > 128
        if opaque:
            bg = np.median(ring[:, :3].astype(float), 0)
            pad = 6
            X0, Y0, X1, Y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
            big = out[Y0:Y1, X0:X1]
            g = big[..., :3].astype(np.float32)
            blur = cv2.medianBlur(big[..., :3].copy(), 2 * min(15, max(3, (y1 - y0) // 2)) + 1).astype(np.float32)
            diff = np.abs(g - blur).max(2)
            mask = np.zeros(diff.shape, np.uint8)
            sub = (diff > 22)[y0 - Y0 : y1 - Y0, x0 - X0 : x1 - X0]
            mask[y0 - Y0 : y1 - Y0, x0 - X0 : x1 - X0] = cv2.dilate(sub.astype(np.uint8), np.ones((5, 5), np.uint8))
            clean = cv2.inpaint(big[..., :3].copy(), mask, 4, cv2.INPAINT_TELEA)
            acc, cnt = np.zeros(clean.shape, np.float32), np.zeros(mask.shape, np.float32)
            est = cv2.GaussianBlur(clean, (0, 0), 3).astype(np.float32)
            for p2 in others:
                z = p2[Y0:Y1, X0:X1, :3]
                zb = cv2.medianBlur(z.copy(), 2 * min(15, max(3, (y1 - y0) // 2)) + 1).astype(np.float32)
                tm = cv2.dilate((np.abs(z.astype(np.float32) - zb).max(2) > 22).astype(np.uint8), np.ones((5, 5), np.uint8))
                good = (mask > 0) & (tm == 0) & (np.abs(z.astype(np.float32) - est).max(2) < 30)
                acc[good] += z[good]
                cnt[good] += 1
            use = cnt > 0
            clean[use] = (acc[use] / cnt[use][:, None]).round().astype(np.uint8)
            # style measured on the difference to the clean plate
            dl = reg[..., :3].astype(np.float32) - clean[y0 - Y0 : y1 - Y0, x0 - X0 : x1 - X0]
            lum = dl.mean(2)
            sign = 1 if np.percentile(lum, 98) >= -np.percentile(lum, 2) else -1
            e = np.clip(lum * sign / max(20, np.percentile(lum * sign, 99)), 0, 1)
            fake = np.dstack([reg[..., :3], e * 255]).astype(np.uint8)
            k = e > 0.6
            if sign < 0:
                fake[..., :3] = 255
            st = Style(fake)
            if k.sum() > 4:
                st.fill = np.median(reg[..., :3][k].astype(np.float32), 0)
            st.grad = None
            st.fill_a = 1.0
            st.prof_a[:] = 0
            st.prof_a[0] = 1
            if sign > 0 and st.cap >= 9:
                st.prof_a[1:4] = (0.55, 0.3, 0.1)
            st.prof_c[:] = bg * 0.25 if sign > 0 else bg
            st.prof_c[0] = st.fill
            out[Y0:Y1, X0:X1, :3] = clean
        else:
            st = Style(reg)
            out[y0:y1, x0:x1, 3] = 0
        if p.get("ar"):
            t, _ = compose(p["ar"], x1 - x0, y1 - y0, st, p.get("align", "c"), src=crop)
            out[y0:y1, x0:x1] = over(out[y0:y1, x0:x1], t)
    return out


# ------------------------------------------------------------------ texture write-back
def down2(im):
    h, w = im.shape[:2]
    if h == 1 and w == 1:
        return im
    p = np.pad(im, ((0, h & 1 if h > 1 else 1), (0, w & 1 if w > 1 else 1), (0, 0)), "edge")
    h, w = p.shape[:2]
    a = p[..., 3:]
    q = np.concatenate([p[..., :3] * a, a], 2).reshape(h // 2, 2, w // 2, 2, 4).mean((1, 3))
    c = p[..., :3].reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))
    return np.concatenate([np.where(q[..., 3:] > 0.5, q[..., :3] / np.maximum(q[..., 3:], 1e-3), c), q[..., 3:]], 2)


def encode(rgba, kind):
    h, w = rgba.shape[:2]
    b = rgba.tobytes()
    if kind == "BC3":
        return etcpak.compress_bc3(b, w, h)
    if kind == "BC1":
        return etcpak.compress_bc1(b, w, h)
    raise ValueError(kind)


def write_texture(buf, t, img, touched):
    """re-encode only touched 4x4 blocks in every mip"""
    cur, tm = img.astype(np.float32), touched
    for m in range(t.mips):
        w, h, wb, hb, bpp, bhl = t.layout(m)
        W, H = wb * 4, hb * 4
        p = np.pad(cur.round().clip(0, 255).astype(np.uint8), ((0, H - h), (0, W - w), (0, 0)), "edge")
        tb = np.pad(tm, ((0, H - h), (0, W - w))).reshape(hb, 4, wb, 4).any((1, 3))
        if tb.any():
            new = np.frombuffer(encode(np.ascontiguousarray(p), t.f[0]), np.uint8).reshape(hb, wb, bpp)
            off = swz(wb, hb, bpp, bhl)
            arr = np.frombuffer(buf, np.uint8)
            o = t.mipo[m] + off[tb][:, None] + np.arange(bpp)
            arr[o] = new[tb]
        if m + 1 < t.mips:
            cur = down2(cur)
            h2, w2 = cur.shape[:2]
            q = np.pad(tm, ((0, 2 * h2 - tm.shape[0] if 2 * h2 > tm.shape[0] else 0), (0, 2 * w2 - tm.shape[1] if 2 * w2 > tm.shape[1] else 0)))
            tm = q[: 2 * h2, : 2 * w2].reshape(h2, 2, w2, 2).any((1, 3))


def relocate(cramped, img, touched, final, d, resized):
    """move sprites that do not fit their slot at full size into atlas space freed by the (narrower) Arabic; returns those left over"""
    left, free = [], {}
    for t in {k[0] for k, _ in cramped}:
        H, W = img[t].shape[:2]
        occ = np.zeros((H, W), np.uint8)
        vis = img[t][..., 3] > 6
        occ[vis] = 1
        for q, g, s, tt, uv in sprites(bytes(d)):
            if tt == t:
                _, a, b, c, e = final.get(q, (t, round(uv[0] * W), round(uv[1] * H), round(uv[2] * W), round(uv[3] * H)))
                occ[max(0, b - 1) : e + 1, max(0, a - 1) : c + 1] = 1
        free[t] = occ
    todo = sorted(cramped, key=lambda c: -(c[0][1][2] - c[0][1][0]))
    tries = collections.Counter()
    while todo:
        (t, r), w = todo.pop(0)
        x0, y0, x1, y1 = r
        rw, rh = x1 - x0, y1 - y0
        H, W = img[t].shape[:2]
        st, e = w["st"], w["e"]
        pad = int(rh * 0.5)
        o, px = compose(e["ar"], min(W - 8, rw * 4 + 60), rh + pad, st, "c", w["px"], tight=True)
        ys = np.nonzero(o[..., 3].max(1) > 5)[0]
        nh = min(len(o), max(rh, int(ys[-1]) + 2))
        o = o[:nh]
        bw, bh = o.shape[1] + 4, nh + 4
        ii = cv2.integral(free[t])
        ok = ii[bh:, bw:] - ii[:-bh, bw:] - ii[bh:, :-bw] + ii[:-bh, :-bw] == 0
        ok = ok[::4, ::4]
        if o.shape[1] > rw * 3.2 or not ok.any():
            tries[t, r] += 1
            if tries[t, r] < 3 and o.shape[1] <= rw * 3.2 and todo:
                todo.append(((t, r), w))  # space may open up once others have moved
            else:
                left.append(((t, r), w, True))
            continue
        yy, xx = np.nonzero(ok)
        i = np.argmin(yy * 4 + xx)  # keep things near the top left
        X, Y = int(xx[i]) * 4 + 2, int(yy[i]) * 4 + 2
        # the old slot is cleared and released only now that its own sprite has a new home
        img[t][y0:y1, x0:x1] = np.r_[st.prof_c[NB], 0].astype(np.uint8)
        touched[t][y0:y1, x0:x1] = True
        free[t][y0:y1, x0:x1] = 0
        img[t][Y - 2 : Y + nh + 2, X - 2 : X + bw - 2] = np.r_[st.prof_c[NB], 0].astype(np.uint8)
        img[t][Y : Y + nh, X : X + o.shape[1]] = o
        touched[t][Y - 2 : Y + nh + 2, X - 2 : X + bw - 2] = True
        free[t][Y - 1 : Y + nh + 1, X - 1 : X + o.shape[1] + 1] = 1
        for q in w["recs"]:
            struct.pack_into("<4f", d, q + 4, X / W, Y / H, (X + o.shape[1]) / W, (Y + nh) / H)
            g, s = w["ids"][q]
            resized.append((g & 0xFFFF, s, o.shape[1] / rw, nh / rh))
            final[q] = (t, X, Y, X + o.shape[1], Y + nh)
    return left


def build_file(b, uses, A, outdir):
    """uses: {(gid, sprite, k): n}"""
    d = bytearray(open(path("sp", b), "rb").read())
    tx = find_all(bytes(d))
    img = [None] * len(tx)
    touched = [None] * len(tx)
    seen = collections.Counter()
    recs = []
    for q, g, s, t, uv in sprites(bytes(d)):
        k = seen[g, s]
        seen[g, s] += 1
        n = uses.get((g, s, k))
        if n is not None and n in A:
            recs.append((q, g, s, t, uv, n))
    # pass 1: styles and common sizes
    work = {}
    for q, g, s, t, uv, n in recs:
        if img[t] is None:
            img[t] = tx[t].decode(bytes(d))
            touched[t] = np.zeros(img[t].shape[:2], bool)
        H, W = img[t].shape[:2]
        r = (round(uv[0] * W), round(uv[1] * H), round(uv[2] * W), round(uv[3] * H))
        if (t, r) not in work:
            c = img[t][r[1] : r[3], r[0] : r[2]].copy()
            e = A[n]
            w = dict(n=n, crop=c, e=e, grp=(g, t), recs=[])
            if "mixed" not in e:
                w["st"] = Style(c)
            work[t, r] = w
        work[t, r]["recs"].append(q)
        work[t, r].setdefault("ids", {})[q] = (g, s)
    # a word without tall letters measures its x-height (~0.7 cap): pull such outliers to the cap height of their neighbours
    one = [(w, t) for (t, r), w in work.items() if "st" in w and len(w["st"].bases) == 1]
    for w, t in one:
        h = w["crop"].shape[0]
        sim = [v["st"].cap0 if hasattr(v["st"], "cap0") else v["st"].cap for v, t2 in one if t2 == t and abs(v["crop"].shape[0] - h) <= 0.3 * h]
        med = float(np.median(sim))
        w["st"].cap0 = w["st"].cap
        if len(sim) > 2 and 0.6 < w["st"].cap / med < 0.82:
            w["st"].cap = med
    # one size per (group, size class)
    groups = collections.defaultdict(list)
    for w in work.values():
        if "st" in w and not w["e"].get("inline") and "|" not in w["e"]["ar"]:
            groups[w["grp"], round(np.log(max(4, w["st"].cap)) / 0.3)].append(w)
    for ws in groups.values():
        p = float(np.median([w["st"].cap for w in ws])) / ALEF * SIZE
        for w in ws:
            w["px"] = w["e"].get("px") or min(p, w["st"].cap / ALEF * 1.12)
    # occupancy: every sprite rect + all visible pixels
    occ = {}
    for q, g, s_, t, uv in sprites(bytes(d)):
        if img[t] is None:
            continue
        H, W = img[t].shape[:2]
        if t not in occ:
            occ[t] = np.zeros((H, W), np.int16)
            occ[t][img[t][..., 3] > 6] += 1
        occ[t][max(0, round(uv[1] * H) - 1) : round(uv[3] * H) + 1, max(0, round(uv[0] * W) - 1) : round(uv[2] * W) + 1] += 1
    rects = {}
    for q, g, s_, t, uv in sprites(bytes(d)):
        if img[t] is not None:
            H, W = img[t].shape[:2]
            rects.setdefault(t, set()).add((round(uv[0] * W), round(uv[1] * H), round(uv[2] * W), round(uv[3] * H)))
    # pass 2: draw
    small, resized = [], []
    final = {}  # record offset -> (tex, x0, y0, x1, y1) after the redraw
    cramped = []
    queue = [(k, w, False) for k, w in work.items()]
    while queue:
        (t, r), w, last = queue.pop(0)
        x0, y0, x1, y1 = r
        e = w["e"]
        rw, rh = x1 - x0, y1 - y0
        TH, TW = img[t].shape[:2]
        nh = rh
        if "mixed" in e:
            g_, s_ = next(iter(w["ids"].values()))
            o = draw_mixed(w["crop"], e["mixed"], plates(b, g_, s_, 0, w["crop"].shape))
        elif e.get("inline"):
            o, px = compose(e["ar"], rw, rh, w["st"], e.get("align", "c"), src=w["crop"])
        elif "|" in e["ar"] or e.get("keep") or "align" in e:
            o, px = compose(e["ar"], rw, rh, w["st"], e.get("align", "c"), w.get("px"), tight="align" not in e and not e.get("keep"))
        else:
            # how far may this sprite grow into free atlas space?
            gr = gb = 0
            lim = int(rw * 0.8) + 8
            while gr < lim and x1 + gr + 2 < TW and not occ[t][y0:y1, x1 + gr + 1].any():
                gr += 1
            need = min(x1, x0 + int(rw))
            lim = int(rh * 0.45) + 1
            o, px = compose(e["ar"], rw + gr, rh + lim, w["st"], "c", w["px"], tight=True)
            ew = min(x0 + o.shape[1], TW)
            while gb < lim and y1 + gb + 2 < TH and not occ[t][y1 + gb + 1, x0:ew].any():
                gb += 1
            o, px = compose(e["ar"], rw + gr, rh + gb, w["st"], "c", w["px"], tight=True)
            if px < 0.9 * w["px"] and not last:
                cramped.append(((t, r), w))
                if not queue:
                    queue = relocate(cramped, img, touched, final, d, resized)
                    cramped = []
                continue
            ys = np.nonzero(o[..., 3].max(1) > 5)[0]
            nh = max(rh, min(rh + gb, int(ys[-1]) + 2 if len(ys) else rh))
            o = o[:nh]
            if px < w["st"].cap / ALEF * 0.6:
                small.append((w["n"], e["ar"], round(px / (w["st"].cap / ALEF), 2)))
        ow = o.shape[1]
        bg = np.zeros((max(nh, rh), max(ow, rw), 4), np.uint8)
        if "mixed" not in e:
            bg[..., :3] = w["st"].prof_c[NB]
        bg[:nh, :ow] = o
        X1, Y1 = x0 + bg.shape[1], y0 + bg.shape[0]
        # only overwrite outside the old rect where new content lives
        img[t][y0:y1, x0:x1] = bg[:rh, :rw]
        if nh > rh:
            img[t][y1 : y0 + nh, x0 : x0 + ow] = bg[rh:nh, :ow]
        if ow > rw:
            img[t][y0 : y0 + nh, x1 : x0 + ow] = bg[:nh, rw:ow]
        touched[t][y0:y1, x0:x1] = True
        touched[t][y0 : y0 + nh, x0 : x0 + ow] = True
        if t in occ:
            occ[t][y0 : y0 + nh + 1, x0 : x0 + ow + 1] += 1
        if ow != rw or nh != rh:
            for q in w["recs"]:
                struct.pack_into("<f", d, q + 4 + 8, (x0 + ow) / TW)
                struct.pack_into("<f", d, q + 4 + 12, (y0 + nh) / TH)
                gid, sid = w["ids"][q]
                resized.append((gid & 0xFFFF, sid, ow / rw, nh / rh))
        for q in w["recs"]:
            final[q] = (t, x0, y0, x0 + ow, y0 + nh)
        if not queue and cramped:
            queue = relocate(cramped, img, touched, final, d, resized)
            cramped = []
    for i, t in enumerate(tx):
        if img[i] is not None:
            write_texture(d, t, img[i], touched[i])
    os.makedirs(outdir, exist_ok=True)
    open(f"{outdir}/{b}", "wb").write(d)
    return b, len(work), small, resized


def build_all(outdir, only=None):
    if only is None:
        shutil.rmtree(outdir, ignore_errors=True)  # layouts are patched in place: always start from the originals
    A = load_ui()
    cat = json.load(open("work/ui_catalog.json"))
    files = collections.defaultdict(dict)
    for u in cat:
        if u["n"] in A:
            for b, g, s, k, *_ in u["uses"]:
                files[b][g, s, k] = u["n"]
    # every use of a file must be known so that indices match
    jobs = [(b, us) for b, us in sorted(files.items()) if only is None or b in only]
    tot, small, rz = 0, [], {}
    with ProcessPoolExecutor(8) as ex:
        for f in [ex.submit(build_file, b, us, A, outdir) for b, us in jobs]:
            b, n, sm, rs = f.result()
            tot += n
            small += sm
            for g, s, kx, ky in rs:
                rz.setdefault((g, s), {})[b] = (kx, ky)
    print("ui files", len(jobs), "sprites redrawn", tot, "strongly shrunk", len(small))
    for s in small:
        print("  ", *s)
    if only is None:
        fix_layouts(rz, outdir)


def fix_layouts(rz, outdir):
    """scale every layout element that shows a resized sprite by the same ratio"""
    dims = collections.defaultdict(dict)  # gid -> {file: {sprite: (w, h)}}
    for f in glob.glob("work/x/id/sp/*.idd"):
        b = os.path.basename(f)
        d = open(path("sp", b), "rb").read()
        tx = find_all(d)
        for q, g, s, t, uv in sprites(d):
            dims[g & 0xFFFF].setdefault(b, {}).setdefault(s, ((uv[2] - uv[0]) * tx[t].w, (uv[3] - uv[1]) * tx[t].h))

    pre = lambda n: re.match("[a-z]+", n)[0]

    def owner(g, b):
        """bundle that provides sprite group g for a layout living in bundle b (ids are reused between bundles)"""
        c = dims.get(g, {})
        if b in c or not c:
            return b if b in c else None
        if "core.idd" in c:
            return "core.idd"
        if len(c) == 1:
            return next(iter(c))
        fam = [x for x in c if pre(x) == pre(b)]
        same = [x for x in fam if x[:-5] == b[:-5]] or fam
        if same:
            return sorted(same, key=lambda x: abs(int("0" + re.sub("[^0-9a-f]", "", x[len(pre(x)) : -4]) or "0", 16) - int("0" + re.sub("[^0-9a-f]", "", b[len(pre(b)) : -4]) or "0", 16)))[0]
        return None

    R = {(f, g, s): v for (g, s), m in rz.items() for f, v in m.items()}

    stat = collections.Counter()
    for f in sorted(glob.glob("work/x/id/sp/*.idd")):
        b = os.path.basename(f)
        src = f"{outdir}/{b}" if os.path.exists(f"{outdir}/{b}") else path("sp", b)
        d = bytearray(open(src, "rb").read())
        pages = collections.defaultdict(list)
        for pg, B, blk in elements(d):
            if not blk[4]:
                continue
            g, s = struct.unpack_from("<2H", d, B + 0xE0)
            w, h = struct.unpack_from("<2f", d, B + blk[4])
            if not (2 < w < 4000 and 2 < h < 4000):
                continue
            pos = struct.unpack_from("<2f", d, B + blk[3]) if blk[3] else (0.0, 0.0)
            pages[pg].append([B, blk, g, s, w, h, pos, None])
        n = 0
        for pg, E in pages.items():
            for e in E:
                B, blk, g, s, w, h, pos, _ = e
                o = owner(g, b)
                if o is None:
                    stat["unresolved"] += g in dims
                    continue
                tab = dims[g][o]
                if s in tab and abs(w / tab[s][0] / (h / tab[s][1]) - 1) < 0.05:
                    e[7] = (o, g, s)
                    stat["direct"] += e[7] in R
                    continue
                # placeholder: sized for another sprite of the group that the game swaps in at run time
                m = [k for k, (a, c) in tab.items() if abs(a - w) < 1.6 and abs(c - h) < 1.6]
                if m and (o != "core.idd" or (o, g, s) in R):
                    e[7] = (o, g, m[0])
                    stat["placeholder"] += e[7] in R
                elif (o, g, s) in R and 0.4 < (w / h) / (tab[s][0] / tab[s][1]) < 2.5 and 0.4 < h / tab[s][1] < 2.5:
                    e[7] = (o, g, s)
                    stat["loose"] += 1
            for e in E:  # glow / blur overlays lying exactly on a text element
                if e[7] is None or e[7] not in R:
                    for q in E:
                        if q is not e and q[7] in R and abs(q[6][0] - e[6][0]) < 4.5 and abs(q[6][1] - e[6][1]) < 4.5 and abs(q[4] / e[4] - 1) < 0.12 and 0.65 < q[5] / e[5] < 1.1 and e[2] != q[2]:
                            e[7] = q[7]
                            stat["overlay"] += 1
                            break
            for B, blk, g, s, w, h, pos, k in E:
                if k not in R:
                    continue
                kx, ky = R[k]
                struct.pack_into("<2f", d, B + blk[4], w * kx, h * ky)
                if ky != 1 and blk[3]:  # keep the top edge where it was
                    for o in (4, 20):
                        y, = struct.unpack_from("<f", d, B + blk[3] + o)
                        struct.pack_into("<f", d, B + blk[3] + o, y - h * (ky - 1) / 2)
                n += 1
        if n:
            open(f"{outdir}/{b}", "wb").write(d)
            stat["files"] += 1
            stat["elements"] += n
    print("layouts:", dict(stat))


def elements(d):
    """yield (absolute element offset, block offsets)"""
    from idd import secs

    i = secs(d)["IDT"]
    if bytes(d[i : i + 3]) != b"IDT":
        return
    for k in range(struct.unpack_from("<I", d, i + 4)[0]):
        _, x = struct.unpack_from("<2I", d, i + 8 + 8 * k)
        m, = struct.unpack_from("<I", d, i + x + 4)
        for e in struct.unpack_from(f"<{m}I", d, i + x + 16):
            yield k, i + x + e, struct.unpack_from("<9I", d, i + x + e)


if __name__ == "__main__":
    build_all("work/out/id/sp", set(sys.argv[1:]) or None)
