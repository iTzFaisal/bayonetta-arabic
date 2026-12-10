"""Bayonetta .mes parser: text block (u16 codes) + embedded glyph font."""
import struct
def parse(d):
    fo,n,m1=struct.unpack_from('<2Ii',d); r=[]
    for i in range(n):
        a,o,s=struct.unpack_from('<3I',d,12+12*i)
        r.append((a,list(struct.unpack_from(f'<{s//2}H',d,4+o))))
    return fo,m1,r
def font(d):
    fo,=struct.unpack_from('<I',d); m,t,n=struct.unpack_from('<3I',d,fo)
    uv=[struct.unpack_from('<I4f',d,fo+12+20*i) for i in range(n)]
    c,a,b=struct.unpack_from('<3I',d,fo+m)
    met=[struct.unpack_from('<2I2f',d,fo+m+12+16*i) for i in range(c)]
    return dict(fo=fo,m=m,tex=fo+t,n=n,uv=uv,cnt=c,a=a,b=b,met=met,tail=d[fo+m+12+16*c:fo+m+12+16*c+16])

# ---- text <-> codes -------------------------------------------------------
ARGS={0x8f00:1,0x8f01:2,0x8010:1,0x8071:1}
GLOBAL={0x151:'&',0x152:"'",0x153:'(',0x154:')',0x155:'*',0x156:',',0x157:'-',0x158:'.',0x159:'/',0x164:':',0x165:';',0x166:'?',0x1a5:'¡',0x1a6:'!',0x1a7:'¿',0x1d2:'ü'}
GLOBAL.update({0x15a+i:str(i) for i in range(10)})
GLOBAL.update({0x167+i:chr(65+i) for i in range(26)}); GLOBAL.update({0x187+i:chr(97+i) for i in range(26)})
def tokens(w):
    """split code list into ('c',code) glyphs and ('x',(code,args...)) controls"""
    i=0
    while i<len(w):
        c=w[i]
        if c>=0x8000:
            n=ARGS.get(c,0); yield 'x',tuple(w[i:i+1+n]); i+=1+n
        else: yield 'c',c; i+=1
