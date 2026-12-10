import sys,os; sys.path.insert(0,'tools')
from cpk import CPK
pre=('mess/','id/','core.dat','hudtl.dat','mip_texture.wtb','MovieList.mld')
for c in ('data00','data13','data14'):
    k=CPK(f'work/romfs/{c}.cpk')
    for n in k.files:
        if n.startswith(pre):
            if c=='data14': p='work/x14/'+n
            else: p='work/x/'+n
            os.makedirs(os.path.dirname(p),exist_ok=True)
            d=k.read(n)
            if len(d)!=k.files[n][2]: print(n,len(d),k.files[n])
            open(p,'wb').write(d)
