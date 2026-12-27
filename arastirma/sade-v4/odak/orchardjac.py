"""Separate joint integer phase, common brightness, RGB bounds, FP16 and byte rounding."""
from summary import D,read,write,sha
import orchardprobe as gp
from orchardprobe import model as m,bank
from nullprobe import opp,delta,quant,v3
import numpy as np
import sys

def nearest(x):
    return np.floor(x+.5).astype(np.int32)

def safe(h,d):
    return (np.abs(h)<=1.)&(np.abs(h+d)<=1.)

def output(key,x,p,q):
    d=m.centres(x,p,q)[key]
    y=q+m.ops['protect'](q,d)
    e=m.signed(p-x,m.W[key][16:22])
    if key=='fork':e-=m.signed((p-x)+(q-x),m.W[key][22:])
    z=255.*(q+e)
    i=np.rint(z*32768.).astype(np.int64)
    # On the quarter-code bank, all knots are integers, all slopes k/8192.
    np.testing.assert_allclose(i/32768.,z,atol=1.e-11,rtol=0.)
    c=(i+16384)//32768
    shift=(255.*(q+d)-c).mean(-1)
    ideal=c+nearest(shift)[:,None]
    return dict(c=c,h=shift,joint=ideal,raw=255.*(q+d),box=255.*y,
                half=255.*y.astype(np.float16).astype(float),byte=quant(y))

def compare(a,b):
    changed=b['c']-a['c']
    d=changed.sum(-1)
    assert (abs(changed).sum(-1)<=1).all()
    h=b['h']-a['h']
    def peak(k):return abs(b[k]-a[k]).max(-1)
    def colour(k):return delta(b[k],a[k])>1.+1.e-10
    result={'safe':safe(h,d),'ideal_colour':colour('joint'),'ideal_rgb':peak('joint')>1}
    assert not result['ideal_colour'].any()
    assert not np.any(result['ideal_rgb']&result['safe'])
    for k in ('raw','box','half','byte'):
        result[k+'_rgb']=peak(k)>1.+1.e-10
        result[k+'_colour']=colour(k)
    result['opposing']=result['byte_colour']&~result['byte_rgb']
    result['both']=result['byte_colour']&result['byte_rgb']
    result['saved']=result['byte_rgb']&~result['ideal_rgb']
    result['created']=~result['byte_rgb']&result['ideal_rgb']
    result['same_direction']=result['ideal_rgb']&(d*h>0.)
    return result

def pins():
    return {**gp.sources(),**{k:sha(D/k) for k in ('orchardjac.py','test_orchardjac.py','nullprobe.py')}}

def run():
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    x,p,q=patches[:,:,1,1].astype(float).transpose(1,0,2)/1020.
    base=quant(v3(patches/1020.))
    out={}
    original={key:output(key,x,p,q) for key in m.W}
    for label,moves in zip(('P','Q','opposite'),bank.MOVES,strict=True):
        rows=out[label]={k:{}for k in original}
        for move in moves:
            trial=patches.copy()
            trial[:,1:,1,1]+=move
            second=quant(v3(trial/1020.))
            masks=dict(all=np.ones(len(p),bool),colour=delta(base,second)==0,rgb=(base==second).all(-1))
            for key,a in original.items():
                b=output(key,x,trial[:,1,1,1]/1020.,trial[:,2,1,1]/1020.)
                result=compare(a,b)
                for mask,sel in masks.items():
                    r=rows[key].setdefault(mask,dict(n=0,worst=None))
                    r['n']+=int(sel.sum())
                    for metric,v in result.items():r[metric]=r.get(metric,0)+int(v[sel].sum())
                    err=abs(b['joint']-a['joint']).max(-1)*sel
                    j=int(err.argmax())
                    if r['worst'] is None or err[j]>r['worst']['value']:
                        r['worst']=dict(index=j,value=int(err[j]),move=move.tolist(),
                            before={k:s[j].tolist()for k,s in a.items()},after={k:s[j].tolist()for k,s in b.items()})
    return dict(inputs=pins(),rows=out,bank=bank.PIN)

def verify(data,probe):
    assert data==run()
    for tag,rows in data['rows'].items():
        ref=probe['ordinary']['results'][tag]['100']['0']['all']
        for n,key in m.SELECT.items():
            j=gp.NAMES.index(n)
            row=rows[key]['colour']
            assert row['n']==ref['stable'] and rows[key]['rgb']['n']==ref['rgb_stable']
            assert row['byte_colour']==row['opposing']+row['both']==ref['new'][j]
            assert row['box_colour']==ref['raw_over'][j]
            assert not row['ideal_colour']
            for sub in rows[key].values():
                assert sub['byte_rgb']-sub['saved']+sub['created']==sub['ideal_rgb']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun'in sys.argv:write('orchardjac',run())
    data=read('orchardjac')
    if '--check'in sys.argv:verify(data,read('orchardprobe'))
    for tag,rows in data['rows'].items():
        for key,r in rows.items():
            print(tag,key,*(r['colour'][x]for x in ('raw_colour','box_colour','half_colour','byte_colour','opposing')),
                  *(r['rgb'][x]for x in ('byte_rgb','ideal_rgb','saved','created','same_direction')))
