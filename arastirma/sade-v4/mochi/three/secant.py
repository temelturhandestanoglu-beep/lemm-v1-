"""Analytic prediction on pre-existing panels. No scene labels or fitted parameters."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'koruma'/'quiet'))
from quiet import boost

PIN='19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f'
def check(c):
    if not c:raise ValueError('Unexpected source or shape')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()

def rules(a,b):
    aa=np.sum(a*a,axis=-1,keepdims=True)
    ab=np.sum(a*b,axis=-1,keepdims=True)
    bb=np.sum(b*b,axis=-1,keepdims=True)
    j=b+(b-a)*ab/(aa+3.)
    r=(2.*ab*b-bb*a+3.*b)/(aa+3.)
    def bounded(c):
        length=np.sum(c*c,axis=-1,keepdims=True)
        return c*np.sqrt(np.minimum(1.,4.*bb/np.maximum(length,1.e-20)))
    return {'kiris':bounded(j),'yay':bounded(r),'ortak':(a+b)*.5,'linear_b':b}

def read(data,style,pins):
    images={}
    for k in (1,2,3):
        f=data/f'witcher3_{style}_{k}pass.jpg'
        check(sha(f)==pins[f.name])
        with Image.open(f) as im:
            check(im.mode=='RGB' and im.size==(5760,1170))
            x,p,q=np.split(np.asarray(im)[192:],3,axis=1)
            if k>1:check(np.array_equal(images['x'],x))
            else:images['x']=x.copy()
            images['a'+str(k)]=p.copy()
            if k==3:images['n3']=q.copy()
    return images

def l2(z):return float(np.mean(z*z))
def tile(x,p,q,a3,n3):
    raw={'v3_formula':q+255.*boost(x/255.,p/255.,q/255.),'a2':q,'a3':a3}
    raw.update({key:q+value for key,value in rules(p-x,q-p).items()})
    rows={}
    i=np.s_[1:-1,1:-1]
    for key,y in raw.items():
        z=np.clip(y,0.,255.)[i]
        c=z-n3[i]
        rc=c[...,(0,2)]-c[...,1,None]
        rows[key]={'n3_mse':l2(c),'n3_mae':float(np.abs(c).mean()),'a3_mse':l2(z-a3[i]),
                   'chroma_mse':l2(rc),'grad_mse':(l2(np.diff(c,axis=0))+l2(np.diff(c,axis=1)))/2,
                   'effect_mse':l2(z-x[i]),'clip':int(np.any(y[i]!=z,axis=-1).sum()),
                   'worst_abs':float(np.max(np.abs(c)))}
    return rows

def summary(rows):
    result={}
    for k in rows[0][1]:
        part={}
        for field in rows[0][1][k]:
            xs=np.array([r[k][field] for _,r in rows])
            val=int(xs.sum()) if field=='clip' else float(xs.max()) if field=='worst_abs' else float(xs.mean())
            if field.endswith('_mse'):field=field[:-4]+'_rms'; val=val**.5
            part[field]=round(val,8)
        part['worse_n3']=sum(r[k]['n3_mse']>r['v3_formula']['n3_mse'] for _,r in rows)
        part['worst_n3_tile']=max(rows,key=lambda r:r[1][k]['n3_mse'])[0]
        result[k]=part
    return result

def study(data):
    manifest=ROOT/'koruma/pins.json'
    check(sha(manifest)==PIN and sha(ROOT/'koruma/quiet/quiet.py')=='93c50133ee15dbc25963fd0f97ed52e8e721f2095c2eb486167ad6e7569f3558')
    pins=json.loads(manifest.read_text())
    all_rows=[]
    by_style={}
    for style in ('standard','natural','cinematic'):
        images=read(data,style,pins)
        rows=[]
        for y in range(8):
            for x in range(16):
                if (2*y+x)%4==0:continue
                window=np.s_[y*120+5:y*120+115,x*120+5:x*120+115]
                items=[images[k][window].astype(np.float64) for k in ('x','a1','a2','a3','n3')]
                rows.append([f'{style}/{y}/{x}',tile(*items)])
        by_style[style]=summary(rows)
        all_rows.extend(rows)
    return {'pins':PIN,'formula':sha(Path(__file__)),'panels':by_style,'overall':summary(all_rows),'tiles':all_rows}

if __name__=='__main__':
    result=study(Path(sys.argv[1]))
    out=Path(sys.argv[2])
    text=json.dumps(result,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n'
    if out.exists():check(out.read_text()==text)
    else:out.write_text(text)
    for k,x in result['overall'].items(): print(k,x['n3_rms'],x['a3_rms'],x['effect_rms'],x['worse_n3'])
