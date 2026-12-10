"""Rebuild a filename-mode CPK with files added / replaced (new files are stored uncompressed or CRILAYLA)."""
import struct
import sys

sys.path.insert(0, "tools")
from cpk import CPK, T

ALIGN = 2048


def utf_build(name, cols, rows):
    """cols: [(name, storage, type, const)] as returned by cpk.utf()"""
    pool, idx = bytearray(), {}

    def st(s):
        if s not in idx:
            idx[s] = len(pool)
            pool.extend(s.encode("utf8") + b"\0")
        return idx[s]

    st("<NULL>")
    st(name)
    for c in cols:
        st(c[0])

    def val(t, v):
        if t in T:
            return struct.pack(">" + T[t][0], v)
        if t == 10:
            return struct.pack(">I", st(v))
        if t == 11:
            assert not v
            return struct.pack(">II", 0, 0)
        raise ValueError(t)

    sch = bytearray()
    for n, s, t, c in cols:
        sch += bytes([s << 4 | t]) + struct.pack(">I", st(n))
        if s == 3:
            sch += val(t, c)
    body = bytearray()
    rl = 0
    for r in rows:
        a = len(body)
        for n, s, t, c in cols:
            if s == 5:
                body += val(t, r[n])
        rl = len(body) - a
    ro = 24 + len(sch)
    so = ro + len(body)
    tot = so + len(pool)
    end = (tot + 7) & ~7
    out = b"@UTF" + struct.pack(">IIII", end, ro, so, end) + struct.pack(">I", idx[name]) + struct.pack(">HHI", len(cols), rl, len(rows))
    return out + bytes(sch) + bytes(body) + bytes(pool) + b"\0" * (end - tot)


def chunk(magic, utf):
    return magic + b"\xff\0\0\0" + struct.pack("<Q", len(utf)) + utf


def pad(n, a=ALIGN):
    return (n + a - 1) // a * a


def build(src, dst, new):
    """new: {path: (stored_bytes, extract_size)}"""
    c = CPK(src)
    h = dict(c.hdr)
    _, hcols, _ = c.chunk(0, b"CPK ")
    tname, tcols, trows = c.chunk(h["TocOffset"], b"TOC ")
    ename, ecols, erows = c.chunk(h["EtocOffset"], b"ETOC")
    base = min(h["TocOffset"], h["ContentOffset"])
    times = {}
    files = {}
    for r in trows:
        p = (r["DirName"] + "/" if r["DirName"] else "") + r["FileName"]
        files[p] = ("old", base + r["FileOffset"], r["FileSize"], r["ExtractSize"])
        times[p] = erows[r["ID"]]["UpdateDateTime"]
    t0 = max(times.values())
    for p, (b, ex) in new.items():
        files[p] = ("new", b, len(b), ex)
        times.setdefault(p, t0)
    names = sorted(files, key=str.lower)

    def toc(offs):
        rows = []
        for i, p in enumerate(names):
            d, _, f = p.rpartition("/")
            rows.append(dict(DirName=d, FileName=f, FileSize=files[p][2], ExtractSize=files[p][3], FileOffset=offs[i], ID=i, UserString="<NULL>"))
        return chunk(b"TOC ", utf_build(tname, tcols, rows))

    content = pad(ALIGN + len(toc([0] * len(names))))
    offs, o = [], content
    for p in names:
        offs.append(o - base)
        o = pad(o + files[p][2])
    etoc_off = o
    tb = toc(offs)
    er = [dict(UpdateDateTime=times[p], LocalDir=p.rpartition("/")[0]) for p in names] + [dict(UpdateDateTime=0, LocalDir="")]
    eb = chunk(b"ETOC", utf_build(ename, ecols, er))
    h.update(
        ContentOffset=content, ContentSize=etoc_off - content, TocSize=len(tb), EtocOffset=etoc_off, EtocSize=len(eb), Files=len(names),
        EnabledPackedSize=sum(f[2] for f in files.values()) * 2, EnabledDataSize=sum(f[3] for f in files.values()),
    )
    hb = chunk(b"CPK ", utf_build("CpkHeader", hcols, [h]))
    with open(dst, "wb") as f:
        f.write(hb.ljust(ALIGN - 6, b"\0") + b"(c)CRI")
        f.write(tb)
        for i, p in enumerate(names):
            f.seek(base + offs[i])
            k = files[p]
            if k[0] == "old":
                c.f.seek(k[1])
                f.write(c.f.read(k[2]))
            else:
                f.write(k[1])
        f.seek(etoc_off)
        f.write(eb)
    return len(names)


if __name__ == "__main__":  # self-test: identity rebuild
    build(sys.argv[1], sys.argv[2], {})
    a, b = CPK(sys.argv[1]), CPK(sys.argv[2])
    assert list(a.files) == list(b.files)
    assert all(a.raw(n) == b.raw(n) and a.files[n][2] == b.files[n][2] for n in a.files)
    print("identity rebuild OK", len(b.files))
