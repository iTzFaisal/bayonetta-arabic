"""Minimal CriWare CPK reader (UTF tables, TOC, CRILAYLA)."""
import struct
import numpy as np
from numba import njit
def be(f,b,o): return struct.unpack_from('>'+f,b,o)
def decrypt_utf(d):
    if d[:4]==b'@UTF': return d
    out=bytearray(d); m=0x655f
    for i in range(len(out)):
        out[i]^=m&0xff; m=(m*0x4115)&0xffffffff
    return bytes(out)
T={0:('B',1),1:('b',1),2:('H',2),3:('h',2),4:('I',4),5:('i',4),6:('Q',8),7:('q',8),8:('f',4),9:('d',8)}
def utf(d):
    d=decrypt_utf(d); assert d[:4]==b'@UTF'
    ro,so,do,nm=be('IIII',d,8); ro&=0xffff
    ncol,rl,nrow=be('HHI',d,24); so+=8;do+=8;ro+=8
    def s(o):
        e=d.index(b'\0',so+o); return d[so+o:e].decode('utf8','replace')
    def val(t,p):
        if t in T:
            f,n=T[t]; return be(f,d,p)[0],p+n
        if t==10: return s(be('I',d,p)[0]),p+4
        if t==11:
            o,l=be('II',d,p); return d[do+o:do+o+l],p+8
        raise ValueError(t)
    p=32; cols=[]
    for _ in range(ncol):
        fl=d[p]; p+=1
        n=s(be('I',d,p)[0]); p+=4
        st=fl>>4; c=None
        if st==3: c,p=val(fl&15,p)
        cols.append((n,st,fl&15,c))
    rows=[]
    for r in range(nrow):
        p=ro+r*rl; row={}
        for n,st,t,c in cols:
            if st==5: row[n],p=val(t,p)
            else: row[n]=c if st==3 else 0
        rows.append(row)
    return s(nm),cols,rows
@njit(cache=True)
def _lay(src,uh,us,out):
    ip=0x10+uh-1; pool=0; left=0; op=0x100+us-1; n=0
    lens=(2,3,5,8)
    def_=0
    while n<us:
        while left<1:
            pool=((pool<<8)|src[ip])&0xffffffff; ip-=1; left+=8
        left-=1; bit=(pool>>left)&1
        if bit:
            while left<13:
                pool=((pool<<8)|src[ip])&0xffffffff; ip-=1; left+=8
            left-=13; q=op-n+((pool>>left)&0x1fff)+3; l=3; k=0
            while True:
                lv=lens[k] if k<4 else 8
                while left<lv:
                    pool=((pool<<8)|src[ip])&0xffffffff; ip-=1; left+=8
                left-=lv; v=(pool>>left)&((1<<lv)-1); l+=v; k+=1
                if v!=(1<<lv)-1: break
            for _ in range(l):
                out[op-n]=out[q]; q-=1; n+=1
        else:
            while left<8:
                pool=((pool<<8)|src[ip])&0xffffffff; ip-=1; left+=8
            left-=8; out[op-n]=(pool>>left)&255; n+=1
def crilayla(src):
    if src[:8]!=b'CRILAYLA': return src
    us,uh=struct.unpack_from('<II',src,8)
    out=np.zeros(0x100+us,np.uint8); out[:0x100]=np.frombuffer(src,np.uint8,0x100,0x10+uh)
    _lay(np.frombuffer(src,np.uint8).astype(np.int64),uh,us,out)
    return out.tobytes()
class CPK:
    def __init__(s,path):
        s.f=open(path,'rb'); s.hdr=s.chunk(0,b'CPK ')[2][0]
        h=s.hdr; s.files={}
        if h.get('TocOffset'):
            toc=s.chunk(h['TocOffset'],b'TOC ')[2]
            base=min(h['TocOffset'],h['ContentOffset'])
            for i,r in enumerate(toc):
                n=(r['DirName']+'/' if r['DirName'] else '')+r['FileName']
                s.files[n]=(base+r['FileOffset'],r['FileSize'],r['ExtractSize'],r.get('ID'),r.get('UserString'))
    def chunk(s,o,m):
        s.f.seek(o); t=s.f.read(16); assert t[:4]==m,t
        return utf(s.f.read(struct.unpack_from('<Q',t,8)[0]))
    def raw(s,n):
        o,z,e,*_=s.files[n]; s.f.seek(o); return s.f.read(z)
    def read(s,n): return crilayla(s.raw(n))
