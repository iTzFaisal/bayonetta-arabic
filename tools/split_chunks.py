import json
import re

o = json.load(open("text/en.json", encoding="utf8"))
N = 8


def w(x):
    return len(re.sub(r"\[[^\]]*\]", "", x["en"]).replace("|", " ").split()) + 3


tot = sum(map(w, o))
chunks, cur, acc, prev = [], [], 0, None
for x in o:
    if acc >= tot / N and x["src"] != prev and len(chunks) < N - 1:
        chunks.append(cur)
        cur, acc = [], 0
    cur.append(x)
    acc += w(x)
    prev = x["src"]
chunks.append(cur)
for k, c in enumerate(chunks):
    with open(f"text/chunk_{k:02d}.json", "w", encoding="utf8") as f:
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in c) + "\n]\n")
    print(k, len(c), c[0]["src"], c[-1]["src"], sum(map(w, c)))
