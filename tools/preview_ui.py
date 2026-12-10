"""preview_ui.py OUT.png file.idd[:tex] ... : decode built bundles (real BC data) and show them on a dark background"""
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, "tools")
from bntx import find_all

ims = []
for a in sys.argv[2:]:
    b, _, t = a.partition(":")
    d = open(f"work/out/id/sp/{b}", "rb").read()
    for i, x in enumerate(find_all(d)):
        if t and int(t) != i:
            continue
        p = Image.fromarray(x.decode(d))
        bg = Image.new("RGBA", p.size, (60, 60, 90, 255))
        bg.alpha_composite(p)
        ys = np.nonzero(np.asarray(p)[..., 3].max(1) > 8)[0]
        ims.append(bg.convert("RGB").crop((0, 0, p.width, int(ys[-1]) + 4 if len(ys) else 8)))
W = max(i.width for i in ims)
rows, x, y, rh, pos = [], 0, 0, 0, []
W = max(W, 2048 if len(ims) > 1 else W)
for i in ims:
    if x + i.width > W:
        x, y, rh = 0, y + rh + 6, 0
    pos.append((x, y))
    x += i.width + 6
    rh = max(rh, i.height)
S = Image.new("RGB", (W, y + rh))
for i, p in zip(ims, pos):
    S.paste(i, p)
if max(S.size) > 2000:
    S.thumbnail((2000, 2000))
S.save(sys.argv[1])
print(S.size)
