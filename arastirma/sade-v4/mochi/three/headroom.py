"""Safety study of a channelwise, smooth gamut limit on learned third-pass increments."""
from pathlib import Path
import sys
import json
import numpy as np
from secant import check,read,sha,ROOT,l2,summary,PIN
from fit import arrays,design,training,STYLES,evaluate

HERE=Path(__file__).resolve().parent

def apply(q,c):
    room=np.where(c>0,255.-q,q)
    den=np.sqrt(np.maximum(room**2+c**2,1.e-20))
    return q+c*(room/den)

def test(data):
    fit=HERE/'fit.json'
    check(sha(fit)=='d71970973a732cffd59605cc633b887f079e6f4bc062f44f4493e54fdf224de0')
    weights={k:np.array(v) for k,v in json.loads(fit.read_text())['coefficients'].items()}
    manifest=ROOT/'koruma/pins.json'
    check(sha(manifest)==PIN)
    all_rows=[]
    for style in STYLES:
        imgs=read(data,style,json.loads(manifest.read_text()))
        for y in range(8):
            for x in range(16):
                if training(y,x):continue
                X,p,q,a3,n3=arrays(imgs,y,x)
                f=design(X,p-X,q-p)
                base=evaluate(X,p,q,a3,n3,{})
                i=np.s_[1:-1,1:-1]
                for k,w in weights.items():
                    z=apply(q,f@w)[i]
                    check(np.all((z>=0.)&(z<=255.)))
                    d=z-n3[i]
                    reverse=apply(q,(f@w)-2.*(f[...,8:]@w[8:]))[i]
                    r={'n3_mse':l2(d),'n3_mae':float(np.mean(np.abs(d))),'a3_mse':l2(z-a3[i]),
                       'effect_mse':l2(z-X[i]),'chroma_mse':l2(d[...,(0,2)]-d[...,1,None]),
                       'grad_mse':.5*(l2(np.diff(d,axis=0))+l2(np.diff(d,axis=1))),
                       'worst_abs':float(np.max(np.abs(d))),'swap_mse':l2(z-reverse),'clip':0}
                    base[k]=r
                all_rows.append([f'{style}/{y}/{x}',base])
    return {'source':sha(Path(__file__)),'fit':sha(fit),'overall':summary(all_rows),'tiles':all_rows}

if __name__=='__main__':
    report=test(Path(sys.argv[1]))
    text=json.dumps(report,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n'
    out=Path(sys.argv[2])
    if out.exists():check(out.read_text()==text)
    else:out.write_text(text)
    for k,m in report['overall'].items():
        print(k,m['n3_rms'],m['a3_rms'],m['effect_rms'],m['grad_rms'],m['worse_n3'],m.get('swap_rms'))
