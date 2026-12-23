"""titre.py KUME AD.. : titreme (sinav8_olc'taki olcu) ve ince ayrinti, sahne sahne"""
import sys
KM=sys.argv[1]; AL=sys.argv[2:]; sys.argv=['x',KM]; exec(open('/home/claude/leke/leke_olc.py').read().split("if __name__=='__main__':")[0])
xx,yy=np.meshgrid(np.arange(W,dtype='f4'),np.arange(H,dtype='f4'))
def tit(x):
    a,i=x; O=np.memmap(f'cik/{KM}-{a}.raw','u1','r').reshape(-1,L,H,W,3); once=None; r=[]
    if i>=O.shape[0]: return a,i,None
    for t in range(1,L):
        e=cv2.GaussianBlur(O[i,t].astype('f4')-G[i,t].astype('f4'),(0,0),2.); mv=np.frombuffer(m[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4'); w=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((9,9),'u1'))==0
        if once is not None: q=cv2.remap(once,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); w[:,:50]=w[:,-50:]=0; r.append(float(np.abs(e-q)[w].mean()))
        once=e
    return a,i,r
if __name__=='__main__':
    with get_context('fork').Pool(2) as p: T={(a,i):r for a,i,r in p.imap_unordered(tit,[(a,i) for a in AL for i in range(n)])}
    print(f"{'':12s}"+''.join(f'{a:>9s}' for a in AL))
    for i in range(n): print(f"{j['ad'][i]:12s}"+''.join('     -   ' if T[a,i] is None else f'{np.mean(T[a,i]):9.3f}' for a in AL))
    print(f"{'ORTALAMA':12s}"+''.join(f'{np.mean([np.mean(T[a,i]) for i in range(n) if T[a,i] is not None]):9.3f}' for a in AL))
