"""Automatic check of the finished bundles: sprite rects must not overlap text of other sprites, must stay inside the
texture, and untranslated sprites must be pixel-identical to the original."""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, "tools")
from bntx import find_all
from catalog_ui import path
from idd import sprites
from ui_build import load_ui

A = load_ui()
tr = set()
for u in json.load(open("work/ui_catalog.json")):
    if u["n"] in A:
        for b, g, s, k, *_ in u["uses"]:
            tr.add((b, g, s))
ov = changed = cut = n = 0
for f in sorted(glob.glob("work/out/id/sp/*.idd")):
    b = os.path.basename(f)
    d, o = open(f, "rb").read(), open(path("sp", b), "rb").read()
    assert len(d) == len(o), b
    T, O = find_all(d), find_all(o)
    I, J = [t.decode(d) for t in T], [t.decode(o) for t in O]
    S, Q = sprites(d), sprites(o)
    px = lambda uv, t: (round(uv[0] * t.w), round(uv[1] * t.h), round(uv[2] * t.w), round(uv[3] * t.h))
    R = []
    for (q, g, s, t, uv), (_, g2, s2, t2, uv2) in zip(S, Q):
        assert (g, s, t) == (g2, s2, t2) and 0 <= min(uv) and max(uv) <= 1.001, (b, g, s, uv)
        r, r0 = px(uv, T[t]), px(uv2, T[t])
        n += 1
        R.append((t, r, r0, (b, g, s) in tr, s))
        if (b, g, s) not in tr:
            x, y = I[t][r[1] : r[3], r[0] : r[2]].astype(int), J[t][r0[1] : r0[3], r0[0] : r0[2]].astype(int)
            if x.size and (np.abs(x[..., 3] - y[..., 3]) > 24).mean() > 0.002:
                # legitimate if the sprite is merely a crop of / identical to a translated one
                if not any(tt == t and z and rr0[0] < r0[2] and r0[0] < rr0[2] and rr0[1] < r0[3] and r0[1] < rr0[3] for tt, _, rr0, z, _ in R):
                    changed += 1
                    print("CHANGED untranslated", b, hex(g), s, r)
        elif r[2] > r[0] + 6:
            a = I[t][r[1] : r[3], r[0] : r[2], 3]
            if a.size and a.max() < 40:
                cut += 1
                print("EMPTY", b, hex(g), s, r)
    for i in range(len(R)):
        for j in range(i):
            t, r, r0, z, _ = R[i]
            t2, q, q0, z2, _ = R[j]
            if t == t2 and (z or z2) and r != q:
                w, h = min(r[2], q[2]) - max(r[0], q[0]), min(r[3], q[3]) - max(r[1], q[1])
                w0, h0 = min(r0[2], q0[2]) - max(r0[0], q0[0]), min(r0[3], q0[3]) - max(r0[1], q0[1])
                if w > 1 and h > 1 and not (w0 > 1 and h0 > 1):
                    ov += 1
                    print("OVERLAP", b, "tex", t, r, q)
print("sprites checked", n, "| new overlaps", ov, "| untranslated sprites altered", changed, "| empty", cut)
