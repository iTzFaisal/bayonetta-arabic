"""IDD UI bundle parser: sections + TUV sprite rects."""
import struct
def secs(d):
    return {bytes(d[b:b+3]).decode():b for a,b in (struct.unpack_from('<2I',d,8+8*i) for i in range(struct.unpack_from('<I',d,4)[0]+1)) if b}
def sprites(d):
    """-> list of (record_offset, group_id, sprite, tex, (u0,v0,u1,v1))"""
    s=secs(d); o=s['TUV']; r=[]
    if bytes(d[o:o+3])!=b'TUV': return r
    n,=struct.unpack_from('<I',d,o+4)
    for k in range(n):
        a,b=struct.unpack_from('<2I',d,o+8+8*k); p=o+b; g,=struct.unpack_from('<I',d,p)
        for j in range(g):
            gid,c,off=struct.unpack_from('<I2H',d,p+4+8*j)
            for i in range(c):
                q=p+4+off+20*i; sp,tx,*uv=struct.unpack_from('<2H4f',d,q); r.append((q,gid,sp,tx,tuple(uv)))
    return r
