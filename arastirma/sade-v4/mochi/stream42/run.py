"""Trace two native inputs per reset and one measurement per normal frame. Fixed power 1."""
from pathlib import Path
import argparse,sys
import numpy as np
import build_stream as s
sys.path.insert(0,str(s.D.parent/'stages42'))
import observe as o
from observe import check,w,g,b
import matched

def configure():
    record=g.load(s.D/'build.json')
    check(g.load(s.OUT/'build.json')==record and
          record["source"]==s.sha(s.OUT/'tekakis.comp') and
          record["program"]==s.sha(s.D/'build_stream.py') and
          record["sill"]==s.sha(s.SILL) and
          s.generate(s.SILL.read_text())==(s.OUT/'tekakis.comp').read_text(),'stream inputs')
    check({key:s.sha(s.OUT/key) for key in s.NAMES}==record['bindings'],'stream binaries')
    extra=dict(path='stream42',bindings=record['bindings'],strength='1')
    check(g.EXTRA.setdefault('tekakis',extra)==extra,'conflicting method')

def once(model,trial,execute):
    check(model in ('small','silver') and trial in ('a','b'),'unsupported trial')
    configure()
    return o.examine(s.LAB,'trace42_stream_'+model+trial,model,o.spec('tekakis','1',True),execute)

def errors(a,b):
    d=(a.astype('f4')-b.astype('f4'))*255
    return dict(changed=int((d!=0).any(-1).sum()),peak=float(np.abs(d).max()),
                rms=float(np.sqrt(np.mean(d*d,dtype='f8'))))

def inspect(x,scene):
    check(scene in ('clean','event') and x.shape==(9,3,320,320,4),'capture shape or scene')
    src,mask=matched.pattern()
    if scene=='clean':
        y,z=np.indices((320,320))
        src[:]=np.stack([32+z%32,32+y%32,32+(z^y)%32],-1)
    out=[]
    for j in range(9):
        t=max(0,j-1)
        p,h,n=x[j,:,:,:,:3]
        target=src[t]/255
        row=dict(t=t,slot=j if j<2 else t%2,input_vs_unprocessed=errors(p,target),
                 input_diff_rgb8=int((np.rint(p.astype('f4')*255)!=src[t]).any(-1).sum()))
        if j>=2:
            row['history_vs_previous_answer']=errors(h,x[j-1,2,:,:,:3])
        if j==1:
            row['same_frame_response_gap']=errors(n,x[0,2,:,:,:3])
        out.append(row)
    return out

def verify(model):
    a,x=once(model,'a',False)
    b,y=once(model,'b',False)
    check(a['rows']==b['rows'] and set(x)==set(y)=={'clean','event'},'trace mismatch')
    for k in x:
        check(not Path(x[k].filename).samefile(y[k].filename) and np.array_equal(x[k],y[k]),'not repeated')
    rec=dict(model=model,strength=1,trials=[a,b],code=s.sha(Path(__file__)),
             trace={k:inspect(z,k) for k,z in x.items()})
    w.save(s.D/(model+'-stream.json'),rec)
    for row in rec['trace']['event']:print(row)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    parser.add_argument('trial',choices=('a','b','verify'))
    parser.add_argument('--execute',action='store_true')
    a=parser.parse_args()
    if a.trial=='verify':
        check(not a.execute,'no automatic launch')
        verify(a.model)
    else:once(a.model,a.trial,a.execute)
