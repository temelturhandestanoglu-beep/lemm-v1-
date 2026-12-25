"""tablo.py KUME AD.. : sinav_h2'nin olcusuyle (degistirilmeden) her sahnede pay / basamak, V3'e gore; sinir 2'yi asanda *"""
import sys,os,json,runpy,numpy as np
km,*AD=sys.argv[1:]; sys.path.insert(0,'/home/claude/hayalet'); os.chdir('/home/claude/hayalet'); D='/dev/shm/h/olcu'; os.makedirs(D,exist_ok=True)
def olc(ad):
    d=f'{D}/{km}-{ad}.json'
    if not os.path.exists(d) or os.path.getmtime(d)<os.path.getmtime(f'/dev/shm/h/{km}-{ad}-S3.raw'):
        sys.argv=['sinav_h2.py',km,ad]; m=runpy.run_path('sinav_h2.py',run_name='olcum'); m['is_'].__globals__['YN']=ad; n=len(m['AD']); T=[]
        for g in '23':
            for i in range(0,n,2):
                a,g_,i_,r=m['is_'](('Y',g,i)); T.append([g,m['AD'][i],r])
        json.dump(T,open(d,'w'))
    return {(g,s):r for g,s,r in json.load(open(d))}
V=olc('V3'); T={a:olc(a) for a in AD}; print(f"{'':12s}{'V3':>14s}"+''.join(f'{a:>17s}' for a in AD))
for k in V:
    print(f'{k[1]:9s}{k[0]:>3s}{V[k]["pay"]:7.2f}{V[k]["bas"]:7.3f}'+''.join((lambda r:f"{r['pay']:8.2f}{r['bas']:7.3f}{'*' if r['pay']>V[k]['pay']+.2 or r['bas']>V[k]['bas']+.05 else ' '} ")(T[a][k]) for a in AD))
