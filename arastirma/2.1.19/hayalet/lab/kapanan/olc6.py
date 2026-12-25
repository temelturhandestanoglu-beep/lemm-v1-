"""olc6.py KUME AD [K0] : sinav_h2'nin olcusu (degistirilmeden), iki guc. Bir sahnenin figurlu ve figursuz butun kareleri K0'inkiyle (her zaman kapali ayni program) bit bit ayniysa
secenek orada hicbir sey yapmamistir: olcusu yayimlanan Sade'nin olcusudur, 'kapali' diye yazilir. Cikti: /dev/shm/h/olcu/KUME-AD-6.json (sinav_h2.py - AD dosya.. ile puanlanir)."""
import sys,os,json,runpy,numpy as np
km,ad=sys.argv[1:3]; k0=sys.argv[3] if len(sys.argv)>3 else 'k0'; D='/dev/shm/h/olcu'; os.makedirs(D,exist_ok=True); os.chdir('/home/claude/hayalet')
sys.argv=['sinav_h2.py',km,ad]; m=runpy.run_path('sinav_h2.py',run_name='olcum'); W,H,L,AD=m['W'],m['H'],m['L'],m['AD']; ac=lambda a,g:np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3)
VAR=os.path.exists(f'/dev/shm/h/{km}-{k0}-S2.raw'); T=[]; S=[]
eski={}   # yayimlananin olcusu daha once alinmissa (h1, h2) oradan
E=os.environ.get('ESKIJSON')
if E: eski={(g,s):r for a,g,s,r in json.load(open(E)) if a=='V3'}
for i in range(0,len(AD),2):
    kap=VAR and all(np.array_equal(ac(ad,g)[j],ac(k0,g)[j]) for g in '23' for j in(i,i+1)); S.append((AD[i],kap)); ks=[]
    if VAR and not kap: ks=[t for t in range(L) if not np.array_equal(ac(ad,'2')[i,t],ac(k0,'2')[i,t])]
    for g in '23':
        v=eski.get((g,AD[i]))
        if v is None:   # yayimlananin kendisi bu kumede kosmadiysa dayanak, ayni programin kapali hali (Ek 6)
            if os.path.exists(f'/dev/shm/h/{km}-V3-S{g}.raw'): v=m['is_'](('V3',g,i))[3]
            else: k=m['is_'].__globals__; o=k['YN']; k['YN']=k0; v=m['is_'](('Y',g,i))[3]; k['YN']=o
        y=v if kap else m['is_'](('Y',g,i))[3]; T+=[['V3',g,AD[i],v],['Y',g,AD[i],y]]
        k=m['is_'].__globals__; q=''
        if VAR:
            o=k['YN']; k['YN']=k0; z=m['is_'](('Y',g,i))[3]; k['YN']=o; T.append(['K0',g,AD[i],z]); q=f"   kapali program {z['pay']:6.2f} {z['bas']:.3f}"
        n='*' if y['pay']>v['pay']+.2 or y['bas']>v['bas']+.05 else ' '
        print(f"{AD[i]:9s} {g},00  yayimlanan {v['pay']:6.2f} {v['bas']:.3f}   secenek {y['pay']:6.2f} {y['bas']:.3f}{n}{q}   "+('kapali (bit bit)' if kap else f'acildi, ilk fark kare {ks[0]}' if ks else ''),flush=True)
json.dump([x for x in T if x[0]!='K0'],open(f'{D}/{km}-{ad}-6.json','w')); json.dump(T,open(f'{D}/{km}-{ad}-6tam.json','w'))
