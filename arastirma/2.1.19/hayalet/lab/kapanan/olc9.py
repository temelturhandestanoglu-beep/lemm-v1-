"""olc9.py KUME AD : sinav_h2'nin olcusu. Dayanak: onceki sinavin kaydi (yayimlanan Sade ve hep kapali program, tam hassasiyet) ya da ayni kosudaki k3k. Butun sayilar kapali programinkiyle birebir ayniysa sahne kapali."""
import sys,os,json,runpy,numpy as np
km,ad=sys.argv[1:3]; R='/home/claude/iz/dal/arastirma/2.1.19/hayalet/lab/kapanan/olcum/'; os.chdir('/home/claude/hayalet'); sys.argv=['sinav_h2.py',km,ad]; m=runpy.run_path('sinav_h2.py',run_name='olcum'); k=m['is_'].__globals__; AD=m['AD']; T=[]
E={(a,g,s):r for a,g,s,r in json.load(open(f'{R}{km}-k3-6tam.json'))} if os.path.exists(f'{R}{km}-k3-6tam.json') else {}
for i in range(0,len(AD),2):
    s=AD[i]; Y={g:m['is_'](('Y',g,i))[3] for g in '23'}
    if ('K0','2',s) in E: K={g:E['K0',g,s] for g in '23'}; V={g:E['V3',g,s] for g in '23'}
    else: k['YN']='k3k'; K={g:m['is_'](('Y',g,i))[3] for g in '23'}; k['YN']=ad; V=K
    kap=all(Y[g][q]==K[g][q] for g in '23' for q in Y[g])
    for g in '23':
        v,y=V[g],V[g] if kap else Y[g]; T+=[['V3',g,s,v],['Y',g,s,y],['K0',g,s,K[g]]]; n='*' if y['pay']>v['pay']+.2 or y['bas']>v['bas']+.05 else ' '
        print(f"{s:9s} {g},00  dayanak {v['pay']:6.2f} {v['bas']:.3f}   secenek {y['pay']:6.2f} {y['bas']:.3f}{n}  kapali program {K[g]['pay']:6.2f} {K[g]['bas']:.3f}  {'kapali' if kap else 'acildi'}",flush=True)
json.dump(T,open(f'/dev/shm/h/olcu/{km}-{ad}-6tam.json','w')); json.dump([x for x in T if x[0]!='K0'],open(f'/dev/shm/h/olcu/{km}-{ad}-6.json','w'))
