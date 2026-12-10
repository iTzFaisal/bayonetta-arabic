"""Build the LayeredFS mod: dist/iTzFaisal-Arabic/romfs/{mess,id}/sp/*
usage: build_mod.py [mes] [ui] [pack] [release]   (default: mes ui pack; release zips the packed mod)"""
import glob
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, "tools")
OUT = "work/out"
MOD = "dist/iTzFaisal-Arabic/romfs"


def alignment(name):
    """the game centres the text block and left-aligns its lines: centre dialogue lines, right-align everything else"""
    return "c" if name.startswith("ev") or name.replace("_jp", "").endswith("ev") else "r"


def one_mes(p):
    from mes_build import build_file, load_translation

    global _tr
    if "_tr" not in globals():
        _tr = load_translation()
    n = os.path.basename(p)
    d, info, miss, _ = build_file(p, _tr, alignment(n[:-4]))
    os.makedirs(f"{OUT}/mess/sp", exist_ok=True)
    open(f"{OUT}/mess/sp/{n}", "wb").write(d)
    return n, len(d), info, miss


def mes():
    fs = sorted(glob.glob("work/x/mess/us/*.mes"))
    tot, miss, big = 0, set(), []
    with ProcessPoolExecutor(8) as ex:
        for n, s, info, m in ex.map(one_mes, fs, chunksize=4):
            tot += s
            miss |= set(m)
            big.append((info[2], n, info))
    big.sort(reverse=True)
    print("mes files", len(fs), "bytes", tot, "missing strings", len(miss), list(miss)[:5])
    print("largest fonts", big[:5])


def ui():
    import ui_build

    ui_build.build_all(f"{OUT}/id/sp")


def pack():
    """the game looks for loose files in romfs before its CPK archives, so the mod is just loose files"""
    shutil.rmtree("dist", ignore_errors=True)
    shutil.copytree(OUT, MOD)
    n = sum(len(f) for _, _, f in os.walk(MOD))
    print("packed", n, "files,", sum(os.path.getsize(os.path.join(a, x)) for a, _, f in os.walk(MOD) for x in f) // 2**20, "MiB ->", MOD)


def release():
    """zip for a GitHub release: extracts to a single iTzFaisal-Arabic folder"""
    print("release", shutil.make_archive("dist/iTzFaisal-Arabic", "zip", "dist", "iTzFaisal-Arabic"))


if __name__ == "__main__":
    for s in sys.argv[1:] or ["mes", "ui", "pack"]:
        globals()[s]()
