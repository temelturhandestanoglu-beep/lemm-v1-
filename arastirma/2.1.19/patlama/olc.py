import sys,os,numpy as np,cv2
W,H,L=640,384,30; k=sys.argv[1]; P='/dev/shm/'; oz=lambda a:cv2.GaussianBlur(a,(0,0),2.)
g=np.memmap(P+k+'.bin','u1','r').reshape(2,L,4,H,W,4)
ok=lambda n,s,l:(np.fromfile(P+'h/'+n,'u1').reshape(s,l,H,W,3) if os.path.exists(P+'h/'+n) else None)
print('NR mudahalesi (|cikti-girdi| ort, kod) ve ince ayrinti kazanci; sonra: ayni girdide patlamali - patlamasiz fark')
for m in ('S2','S3','G2'):
    o=ok('%s-%s.raw'%(k,m),2,L); r=ok('%s-k-%s.raw'%(k,m),1,12)
    if o is None: print(m,'yok'); continue
    e=np.zeros((2,L)); d=np.zeros((2,L)); 
    for s in (0,1):
        for t in range(L):
            i=g[s,t,0,...,:3].astype('f4'); c=o[s,t].astype('f4'); e[s,t]=np.abs(c-i).mean(); hi,hc=i-oz(i),c-oz(c); d[s,t]=np.sqrt((hc**2).mean()/(hi**2).mean())
    print(m,'mudahale kontrol',' '.join('%.1f'%x for x in e[0,8:])); print('  ','       patlama',' '.join('%.1f'%x for x in e[1,8:]))
    print('  ','ayrinti kontrol',' '.join('%.2f'%x for x in d[0,8:])); print('  ','        patlama',' '.join('%.2f'%x for x in d[1,8:]))
    f=[np.abs(o[1,t].astype('f4')-o[0,t]).mean() for t in range(18,L)]; b=[np.abs(oz(o[1,t].astype('f4')-o[0,t])).mean() for t in range(18,L)]
    print('   patlamadan sonra fark, kare 18..29:',' '.join('%.2f'%x for x in f)); print('   (yalniz genis ton)                :',' '.join('%.2f'%x for x in b))
    if r is not None: print('   18de gecmis SIFIRLANSA fark       :',' '.join('%.2f'%np.abs(r[0,t].astype('f4')-o[0,18+t]).mean() for t in range(12)))
    print('   kontrolde kareden kareye oynama (ayni olcu, hizalanmamis degil, tekrar gurultusu yok)')
