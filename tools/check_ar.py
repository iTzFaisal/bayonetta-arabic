"""usage: check_ar.py text/ar_XX.json text/chunk_XX.json
Validates translated entries: tags, line count, line length, stray characters."""
import collections
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf8")
T = re.compile(r"\[[0-9a-f.]+\]")
BIDI = {0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A), 0x640}


def vis(line):
    line = T.sub(lambda m: "WW" if m[0][:4] in ("[805", "[806") else "", line)
    return len([c for c in line.strip() if not 0x64B <= ord(c) <= 0x652])


def main(ar_path, en_path):
    ar = json.load(open(ar_path, encoding="utf8"))
    en = json.load(open(en_path, encoding="utf8"))
    bad = 0
    for e in en:
        a = ar.get(str(e["id"]))
        errs = []
        if not isinstance(a, str) or not a.strip():
            errs.append("MISSING")
        else:
            if collections.Counter(T.findall(a)) != collections.Counter(T.findall(e["en"])):
                errs.append("TAGS differ")
            el, al = e["en"].split("|"), a.split("|")
            if len(al) > len(el):
                errs.append(f"LINES {len(al)}>{len(el)}")
            m, w = max([24] + [vis(x) for x in el]), max(vis(x) for x in al)
            if w > m:
                errs.append(f"LINE TOO LONG {w}>{m}")
            if any(ord(c) in BIDI for c in a):
                errs.append("BIDI MARK / KASHIDA")
            if re.search("[ء-ي]\\s*[,;?]", a):
                errs.append("LATIN PUNCTUATION after Arabic")
        if errs:
            bad += 1
            print(e["id"], errs, "\n   EN:", e["en"], "\n   AR:", a)
    print("entries", len(en), "problems", bad)


main(*sys.argv[1:3])
