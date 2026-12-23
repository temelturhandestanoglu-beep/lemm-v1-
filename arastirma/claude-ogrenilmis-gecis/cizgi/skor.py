"""skor.py ONEK AD[,AD..] [sahneler] : dilimlenmis sahnelerde oynat (gerekirse) ve puanla. AD=s0 ilk paket."""
import sys,os,glob,subprocess,json,numpy as np
from multiprocessing import get_context
on,ad=sys.argv[1],sys.argv[2].split(','); sah=sorted(int(os.path.basename(x)[len(on):-6]) for x in glob.glob(f'/dev/shm/{on}[0-9]*.kayit')); sah=[int(x) for x in sys.argv[3].split(',')] if len(sys.argv)>3 else sah
def oyna(x):
    a,s=x; o=f'/dev/shm/v-{on}{s}-{a}'
    if os.path.exists(o+'-3.raw'): return
    Q,spv=('q2_640','/home/claude/sade/yeni_spv') if a=='s0' else ('q3_640' if a in('O','p7','p11','p15') else 'q4_640',f'../cizgi/spv/{a}')
    ek=dict(DERINLIKSIZ='1') if a.endswith('d') else {}; Q=('q6_640' if a=='s0d' else 'q5_640') if ek else Q; spv='/home/claude/sade/yeni_spv' if a=='s0d' else spv
    g='O2,O3' if a=='O' else 'S2,S3'; spv='../cizgi/spv/p7' if a=='O' else spv
    r=subprocess.run(['./oyna.sh',spv,o,'1',g],cwd='/home/claude/sade/kal',env=dict(os.environ,**ek,KAY=f'/dev/shm/{on}{s}.kayit',BIN=f'/dev/shm/{on}{s}.bin',Q=Q,L='10'),capture_output=True,text=True); assert 'BITTI' in r.stdout and 'girdisi=10' in r.stdout,(x,r.stdout,r.stderr)
    for k in '23': os.rename(f'{o}-{g[0]}{k}.raw',f'{o}-{k}.raw')
def puan(x):
    import olcgen as o
    a,g,s=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:f'/dev/shm/v-{on}{s}-{a}-{g}.raw'} if a!='G2' else {},C+'.g2'); return x,S.AD[0],S.olc(a)[0]
if __name__=='__main__':
    with get_context('fork').Pool(2) as p:
        p.map(oyna,[(a,s) for a in ad for s in sah],chunksize=1); C=f'/dev/shm/{on}-puan.json'; D=json.load(open(C)) if os.path.exists(C) else {}
        GG=os.environ.get('GUC','23'); is_=[(a,g,s) for a in ad for g in GG for s in sah]+[('G2','2',s) for s in sah]; yeni=[x for x in is_ if '%s|%s|%d'%x not in D]
        for x,n,r in p.imap_unordered(puan,yeni,chunksize=1): D['%s|%s|%d'%x]=[n,r]
    json.dump(D,open(C,'w')); al=lambda a,g,s,q:D[f'{a}|{g}|{s}'][1].get(q,np.nan); isim=[D[f'G2|2|{s}'][0] for s in sah]
    for g in GG:
        print(f"--- {g},00   "+''.join(f'{x:>8s}' for x in('hat','ton','rms','hf','dE','oyn','tc','L','a','b')))
        for a in ad+['G2']:
            gg=g if a!='G2' else '2'; print(f'{a:10s}'+''.join(f"{np.nanmean([al(a,gg,s,q) for s in sah]):8.3f}" for q in('hat','ton','rms','hf','dE','oyn','tc','L','a','b')))
    for q in ('hat','ton'):
        print(f'== {q} 3,00: '+' '.join(ad)+' | G2')
        for s,n in zip(sah,isim): print(f'   {n:14s}'+''.join(f"{al(a,'3',s,q):8.3f}" for a in ad)+f" |{al('G2','2',s,q):8.3f}")
