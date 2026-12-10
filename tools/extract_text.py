"""US .mes -> text/en.json : unique display segments with context"""
import sys,glob,os,json,hashlib; sys.path.insert(0,'tools'); from mes import *; from bntx import *
LOC={(8,20):'"',(25,32):'…',(18,29):'□',(21,29):'∞',(21,32):'+',(5,18):"'",(17,26):'—'}
def localmap(d):
    F=font(d); return {0x1000+i:(' ' if i==0 and m[2]==10 else LOC[(int(m[2]),int(m[3]))]) for i,m in enumerate(F['met'])}
def segs(d):
    """yield (msg_index, [ (prefix_controls, text) ...])"""
    lm=localmap(d); _,_,ms=parse(d)
    for a,w in ms:
        out=[];pre=[];t='';started=False
        for k,v in tokens(w):
            if k=='x':
                c=v[0]
                if c==0x8002: out.append((pre,t,True)); pre=[];t='';started=False
                elif c in(0x8f00,0x8f01,0x8f02): pre.append(v)
                elif c==0x8000: 
                    if started: t+='|'
                    else: pre.append(v)
                else: t+='['+'.'.join('%x'%x for x in v)+']'; started=True
            else:
                t+=lm.get(v) or GLOBAL.get(v) or f'<{v:x}>'; started=True
        if pre or t: out.append((pre,t,False))
        yield a,out
if __name__=='__main__':
    U={}; order=[]
    fs=sorted(glob.glob('work/x/mess/us/*.mes'),key=lambda f:('_jp' in f,f))
    for f in fs:
        b=os.path.basename(f)[:-4]
        for a,o in segs(open(f,'rb').read()):
            for p,t,e in o:
                s=t.strip()
                if not s or s in U: continue
                U[s]=(b,a); order.append(dict(id=len(order),src=f'{b}#{a}',en=s))
    os.makedirs('text',exist_ok=True); json.dump(order,open('text/en.json','w',encoding='utf8'),ensure_ascii=False,indent=0)
    import re; print(len(order),sum(len(re.sub(r'\[[^\]]*\]','',x['en']).replace('|',' ').split()) for x in order)); print([x for x in order if '<' in x['en']][:20]); print(sorted({c for x in order for c in re.sub(r'\[[^\]]*\]','',x['en'])})); print(sorted({m for x in order for m in re.findall(r'\[[^\]]*\]',x['en'])}))
