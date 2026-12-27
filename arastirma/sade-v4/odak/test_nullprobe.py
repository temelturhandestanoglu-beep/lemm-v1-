"""Bağımsız tanı girdileri. Hiçbir adayı ya da eğitim görüntüsünü açmaz."""
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import hashlib
import numpy as np

SEED=38116403
N=32768
CASES={"P":(1,0),"Q":(0,1),"opposite":(1,-1)}
# Çeyrek kod. Sıra kanal, işaret, P ve Q içinde değişecek kanal vektörleri.
MOVES=np.array([[np.eye(3,dtype=int)[c]*sign*4*np.array([dp,dq])[:,None]
                  for c in range(3) for sign in (-1,1)]for dp,dq in CASES.values()],dtype="<i2")


def samples():
    rng=np.random.default_rng(SEED)
    groups=[]
    for dark in (True,False):
        for size in (3,12,30,56):
            rows=[]
            while sum(len(a) for a in rows)<N//8:
                shape=(8192,3)
                x=rng.integers(0,46 if dark else 255,shape)*4+rng.choice([1,3],shape)
                p=x+rng.integers(-4*size,4*size+1,shape)
                q=p+rng.integers(-4*size,4*size+1,shape)
                y=x@np.array([.25,.5,.25])/4.
                keep=((y<=.105*255.)==dark)&(np.minimum(p,q)>=4).all(1)&(np.maximum(p,q)<=1016).all(1)
                rows.append(np.stack([x[keep],p[keep],q[keep]],axis=1))
            groups.append(np.concatenate(rows)[:N//8])
    values=np.concatenate(groups)
    patches=np.broadcast_to(values[:,:,None,None,:],(N,3,3,3,3)).copy()
    # Tek sıralarda X'in sağ ve sol komşusunu 32 kod aydınlat veya koyulaştır.
    centre=values[1::2,0]
    flank=np.clip(centre+np.where(centre.mean(1,keepdims=True)<510,128,-128),0,1020)
    for j in (0,2):
        patches[1::2,0,1,j]=flank
    return patches.astype("<i2")


def digest(a):
    return hashlib.sha256(a.tobytes(order="C")+MOVES.tobytes(order="C")).hexdigest()


def test_bank():
    a=samples()
    assert a.shape==(N,3,3,3,3)
    assert np.all(a[:,0,1,1]%2==1)
    assert len(np.unique(a[:,:,1,1].reshape(N,-1),axis=0))==N
    for series in MOVES:
        for move in series:
            b=a[:,1:,1,1]+move
            assert b.min()>=0 and b.max()<=1020
    assert digest(a)==PIN


PIN="fe78675138d240a3237ad6dd207160d4624d96c82b88f1084613b0300294f6a5"

if __name__=="__main__":
    test_bank()
    print(PIN)
