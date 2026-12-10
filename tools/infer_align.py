"""Infer how each localized sprite is anchored by comparing Spanish and US layouts -> work/align.json {n: l|c|r}"""
import collections
import glob
import json
import os
import struct
import sys

sys.path.insert(0, "tools")
from bntx import find_all
from catalog_ui import path
from idd import secs, sprites


def elems(d):
    s = secs(d)
    o = sorted(s.values()) + [len(d)]
    i = s["IDT"]
    idt = d[i : o[o.index(i) + 1]]
    if len(idt) < 64:
        return {}
    out = {}
    n = struct.unpack_from("<I", idt, 4)[0]
    for k in range(n):
        a, x = struct.unpack_from("<2I", idt, 8 + 8 * k)
        ne = struct.unpack_from("<I", idt, x + 4)[0]
        for j, e in enumerate(struct.unpack_from(f"<{ne}I", idt, x + 16)):
            B = x + e
            b = struct.unpack_from("<9I", idt, B)
            pos = struct.unpack_from("<2f", idt, B + b[3]) if b[3] else (0.0, 0.0)
            # local position relative to parent is the second vector
            loc = struct.unpack_from("<2f", idt, B + b[3] + 16) if b[3] else (0.0, 0.0)
            sz = struct.unpack_from("<2f", idt, B + b[4]) if b[4] else None
            ref = struct.unpack_from("<2I", idt, B + 0xE0)
            out[a, j] = (pos, loc, sz, ref, b)
    return out


def dims(lang):
    r = {}
    for f in glob.glob(f"work/x/id/{lang}/*.idd"):
        b = os.path.basename(f)
        d = open(path(lang, b), "rb").read()
        tx = find_all(d)
        for q, g, s, t, uv in sprites(d):
            r.setdefault((b, g, s), ((uv[2] - uv[0]) * tx[t].w, (uv[3] - uv[1]) * tx[t].h))
    return r


if __name__ == "__main__":
    SP, US = dims("sp"), dims("us")
    by = collections.defaultdict(list)
    for k in SP:
        if k in US and abs(SP[k][0] - US[k][0]) > 2:
            by[round(SP[k][0]), round(US[k][0])].append(k)
    votes = collections.defaultdict(collections.Counter)
    tot = collections.Counter()
    perfile = collections.defaultdict(collections.Counter)
    for f in sorted(glob.glob("work/x/id/us/*.idd")):
        b = os.path.basename(f)
        if not os.path.exists(path("sp", b)):
            continue
        A, B = elems(open(path("sp", b), "rb").read()), elems(open(path("us", b), "rb").read())
        if len(A) != len(B):
            tot["layout count differs " + b] += 1
        for k in A:
            if k not in B or not A[k][2] or not B[k][2]:
                continue
            ws, wu = A[k][2][0], B[k][2][0]
            if abs(ws - wu) < 3:
                continue
            dx = A[k][1][0] - B[k][1][0]
            h = (ws - wu) / 2
            v = "c" if abs(dx) < 0.15 * abs(h) + 0.6 else "l" if abs(dx - h) < 0.25 * abs(h) + 1 else "r" if abs(dx + h) < 0.25 * abs(h) + 1 else "?"
            tot[v] += 1
            perfile[b][v] += 1
            m = []
            for sc in (1, 2 / 3, 0.5, 0.75, 0.8, 0.9):
                for q in (0, 1, -1):
                    for r in (0, 1, -1):
                        m += by.get((round(ws / sc) + q, round(wu / sc) + r), [])
                if m:
                    break
            for s in set(m):
                votes[s][v] += 1
            tot["matched" if m else "unmatched"] += 1
    print(tot)
    for b, c in perfile.items():
        print(b, dict(c))
    cat = json.load(open("work/ui_catalog.json"))
    out = {}
    for u in cat:
        c = collections.Counter()
        for b, g, s, *_ in u["uses"]:
            c += votes.get((b, g, s), collections.Counter())
        c.pop("?", None)
        if c:
            out[u["n"]] = c.most_common(1)[0][0]
    json.dump(out, open("work/align.json", "w"))
    print("sprites classified", len(out), collections.Counter(out.values()))
