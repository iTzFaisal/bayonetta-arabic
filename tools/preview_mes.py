"""Simulate the game's renderer from a finished .mes (decodes the real file: UVs, metrics, BC7 texture)."""
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, "tools")
from bntx import find_all
from mes import font, parse, tokens


def render(d, msgs=None, W=1100):
    F = font(d)
    t = find_all(d)[0]
    im = t.decode(d)
    G = []
    for i, (k, u0, v0, u1, v1) in enumerate(F["uv"]):
        w, h = F["met"][i][2:]
        x0, y0 = round(u0 * t.w), round(v0 * t.h)
        c = im[y0 : round(v1 * t.h), x0 : round(u1 * t.w)]
        G.append((int(w), c))
    rows = []
    _, _, ms = parse(d)
    for a, w in ms:
        if msgs is not None and a not in msgs:
            continue
        line = np.zeros((42, W, 3), np.uint8) + np.array([90, 80, 70], np.uint8)
        x, col, used = 4, (255, 255, 255), False
        for k, v in tokens(w):
            if k == "c":
                g = G[v - 0x1000] if v >= 0x1000 else (14, np.full((20, 14, 4), 255, np.uint8))
                gw, c = g
                if x + gw < W and c.shape[1] == gw:
                    al = c[..., 3:] / 255.0
                    f = 1 - c[..., :1] / 255.0
                    rgb = f * np.array(col)
                    s = line[: c.shape[0], x : x + gw]
                    s[:] = (al * rgb + (1 - al) * s).astype(np.uint8)
                    used = True
                x += gw
            elif v[0] in (0x8000, 0x8002):
                if used:
                    rows.append(line)
                line = np.zeros((42, W, 3), np.uint8) + np.array([90, 80, 70] if v[0] == 0x8000 else [70, 80, 100], np.uint8)
                x, used = 4, False
            elif v[0] in (0x8030, 0x8035):
                col = (255, 190, 60)
            elif v[0] == 0x803F:
                col = (255, 255, 255)
            elif 0x8050 <= v[0] < 0x8070:
                line[6:34, x + 4 : x + 36] = (40, 200, 220)
                x += 40
                used = True
        if used:
            rows.append(line)
    return Image.fromarray(np.concatenate(rows)) if rows else None


if __name__ == "__main__":
    from mes_build import build_file, load_translation

    tr = load_translation()
    n = sys.argv[1]
    ids = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else None
    d, info, miss, _ = build_file(f"work/x/mess/us/{n}.mes", tr, sys.argv[3] if len(sys.argv) > 3 else None)
    print(info, len(miss))
    im = render(d, ids)
    im.crop((0, 0, im.width, min(im.height, 1500))).save("work/preview.png")
