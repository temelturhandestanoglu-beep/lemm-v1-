"""benek.py AD=DOSYA.. : yeni acilan seritte tek tek piksellerin sicramasi: (cikti-oyun) farkinin 3x3 ortancadan sapmasi. %99,9 ve en buyuk, 8 bit kod; yaninda ayni olcu uzak duvarda."""
import os,sys; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2])
def is_(x):
    a,y,i=x; O=np.memmap(y,'u1','r').reshape(-1,L,H,W,3); A,B=[],[]
    for t in range(2,L):
        b=m[i,t,0,:,:,:3].astype('f4'); d=(O[i,t].astype('f4')-b)@LU; q=np.abs(d-cv2.medianBlur(d,3)); du=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((9,9),'u1'))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yas(i,t); A.append(q[du&(ya<99)]); B.append(q[du&(ya==99)])
    A,B=np.concatenate(A),np.concatenate(B); return a,i,(np.percentile(A,99.9),A.max(),np.percentile(B,99.9),B.max())
if __name__=='__main__':
    F=[q.split('=') for q in sys.argv[1:]]; T={}
    with get_context('fork').Pool(2) as p:
        for a,i,r in p.imap_unordered(is_,[(a,y,i) for a,y in F for i in range(n)]): T[a,i]=r
    print(f"{'':8s}"+''.join(f'{x:>26s}' for x in j['ad'])+'   serit %99,9 en buyuk | uzak')
    for a,_ in F: print(f'{a:8s}'+''.join('   %5.2f %5.1f | %5.2f %5.1f'%T[a,i] for i in range(n)))
