"""blokoz.py y1.raw yeni.raw W H L : farkin 16 piksellik kenar parcalari boyunca tutarli sicramasi; %99,9 ucu, blok sinirinda / blok ortasinda (kareler ortalamasi)"""
import sys,numpy as np
A,B=sys.argv[1:3]; W,H,L=map(int,sys.argv[3:6]); n=W*H*3; fa,fb=open(A,'rb'),open(B,'rb'); R={'dikey':[],'yatay':[]}; buyuk=0
for t in range(L):
    a=np.frombuffer(fa.read(n),'u1').reshape(H,W,3).astype('f4'); b=np.frombuffer(fb.read(n),'u1').reshape(H,W,3).astype('f4')
    if t<2: continue
    d=((b-a)@np.float32((.2126,.7152,.0722)))[:H//16*16,:W//16*16]; kay=np.abs((b-a).reshape(-1,3).mean(0)).max(); R.setdefault('kay',[]).append(kay)
    for ad,D in (('dikey',d),('yatay',d.T)):
        h,w=D.shape; s=np.abs((D[:,1:]-D[:,:-1]).reshape(h//16,16,w-1).mean(1)); i=np.arange(1,w)%16
        R[ad].append([np.percentile(s[:,i==0],99.9),np.percentile(s[:,i==8],99.9),s[:,i==0].max(),s[:,i==8].max()])
for ad in('dikey','yatay'):
    q=np.array(R[ad]).mean(0); m=np.array(R[ad]).max(0); print('  %s: %%99,9 sinir %.2f / orta %.2f = oran %.2f | en buyuk %.2f / %.2f'%(ad,q[0],q[1],q[0]/max(q[1],1e-9),m[2],m[3]))
print('  kanal kaymasi en cok %.3f'%max(R['kay']))
