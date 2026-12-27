"""Historical single-pass AMD and NGX output files, read-only. Never invokes an inference engine."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
import PIL
import scipy
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent
REF = HERE.parents[1]/'reference'
CODE = '65ccf993f58dd31c18246d84fb7051387eab0311ac55d39f9eb986a0c63898f0'
OLD = '97895165a209c824ccf38bd9cce5a8e63dcf896953b70861745eb405ec2b25df'
WEIGHTS = (.0448,.2856,.3001,.2363,.1333)
C1, C2 = (255*.01)**2, (255*.03)**2
S = np.arange(256,dtype=np.float64)/255
LUT = np.where(S<=.04045, S/12.92, ((S+.055)/1.055)**2.4)


def require(ok,why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference():
    path=REF/'compare.py'
    require(sha(path)==CODE and sha(REF/'baseline.json')==OLD,'reference code or baseline')
    spec=importlib.util.spec_from_file_location('single_reference',path)
    ref=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)
    return ref,json.loads((REF/'baseline.json').read_text())


def num(v):
    return round(float(v),9)


def lab(rgb):
    """SDR sRGB code assumption. D65 reference white, 2-degree observer."""
    r,g,b = (LUT[rgb[...,i]] for i in range(3))
    def f(a):
        d=6/29
        return np.where(a>d**3,np.cbrt(a),a/(3*d*d)+4/29)
    x=f((.4124564*r+.3575761*g+.1804375*b)/.95047)
    y=f(.2126729*r+.7151521*g+.0721750*b)
    z=f((.0193339*r+.1191920*g+.9503041*b)/1.08883)
    return 116*y-16,500*(x-y),200*(y-z)


def cie00(ref, test):
    """CIEDE2000. Weights kL=kC=kH=1. Array inputs (L*,a*,b*)."""
    l,a,b=ref
    m,u,v=test
    power=((np.hypot(a,b)+np.hypot(u,v))/50)**7
    factor=1.5-.5*np.sqrt(power/(power+1))
    a=a*factor
    u=u*factor
    ca,cb=np.hypot(a,b),np.hypot(u,v)
    ha=np.mod(np.degrees(np.arctan2(b,a)),360)
    hb=np.mod(np.degrees(np.arctan2(v,u)),360)
    achromatic=(ca*cb)==0
    diff=hb-ha
    far=np.abs(diff)>180
    angle=np.where(achromatic,0,np.where(far,diff-360*np.sign(diff),diff))
    dh=2*np.sqrt(ca*cb)*np.sin(np.radians(angle/2))
    total=ha+hb
    h=np.where(achromatic,total,
               np.where(far,total+np.where(total<360,360,-360),total)/2)
    t=(1-.17*np.cos(np.radians(h-30))+.24*np.cos(np.radians(2*h))
       +.32*np.cos(np.radians(3*h+6))-.20*np.cos(np.radians(4*h-63)))
    cc=(ca+cb)/2
    p=(cc/25)**7
    rt=-2*np.sqrt(p/(1+p))*np.sin(np.radians(60*np.exp(-((h-275)/25)**2)))
    q=((l+m)/2-50)**2
    dl=(m-l)/(1+.015*q/np.sqrt(20+q))
    dc=(cb-ca)/(1+.045*cc)
    dh=dh/(1+.015*cc*t)
    return np.sqrt(np.maximum(0,dl**2+dc**2+dh**2+rt*dc*dh))


def colours(a,b):
    de=np.empty(a.shape[:2],dtype=np.float64)
    totals=np.zeros(5)
    for y in range(0,len(a),48):
        part=slice(y,y+48)
        av,bv=lab(a[part]),lab(b[part])
        de[part]=cie00(av,bv)
        dl,da,db=(v-u for u,v in zip(av,bv))
        dc=np.hypot(*bv[1:])-np.hypot(*av[1:])
        totals+=np.array([np.abs(dl).sum(),dl.sum(),np.abs(dc).sum(),dc.sum(),
                          np.sqrt(dl*dl+da*da+db*db).sum()])
    fields=('lightness_mae','lightness_bias','chroma_mae','chroma_bias','de76_mean')
    info=dict(zip(fields,map(num,totals/de.size)))
    py,px=np.unravel_index(de.argmax(),de.shape)
    info.update(de00_mean=num(de.mean()),de00_p95=num(np.percentile(de,95)),
                de00_p99=num(np.percentile(de,99)),de00_peak=num(de[py,px]),
                peak_xy=[int(px),int(py)], peak_ngx=a[py,px].tolist(), peak_amd=b[py,px].tolist())
    return info,de


def luma(a):
    return .2126*a[...,0]+.7152*a[...,1]+.0722*a[...,2]


def windows(a,b,details=False):
    """11x11 Gaussian, valid window centres only. Population moments."""
    require(a.shape==b.shape and min(a.shape)>=11 and a.ndim==2,'SSIM geometry')
    h,w=a.shape
    def kernel(v):
        return gaussian_filter(v,1.5,radius=5,output=np.float64)[5:-5,5:-5]
    if details:
        maps=tuple(np.empty((h-10,w-10)) for _ in range(3))
    else:
        maps=None
    ss,cc=0.,0.
    for y in range(0,h-10,96):
        raw=slice(y,y+106)
        x,z=a[raw].astype(np.float64,copy=False),b[raw].astype(np.float64,copy=False)
        m,n=kernel(x),kernel(z)
        sx=np.maximum(0,kernel(x*x)-m*m)
        sz=np.maximum(0,kernel(z*z)-n*n)
        cov=kernel(x*z)-m*n
        cs=np.clip((2*cov+C2)/(sx+sz+C2),-1,1)
        score=cs*((2*m*n+C1)/(m*m+n*n+C1))
        ss+=score.sum()
        cc+=cs.sum()
        if details:
            for dest,val in zip(maps,(score,np.sqrt(sx),np.sqrt(sz))):
                dest[y:y+96]=val
    size=(h-10)*(w-10)
    return {'ssim':ss/size,'cs':cc/size,'centres':size,'shape':[h,w]},maps


def shrink(x):
    h,w=x.shape
    return x[:h//2*2,:w//2*2].reshape(h//2,2,w//2,2).mean(axis=(1,3))


def multi(a,b):
    levels=[]
    for k in range(5):
        if k:
            a,b=shrink(a),shrink(b)
        item,data=windows(a,b,k==0)
        levels.append(item)
        if data is not None:
            detail=data
    factors=[s['cs'] for s in levels[:-1]]+[levels[-1]['ssim']]
    ms=math.prod(max(x,0)**w for x,w in zip(factors,WEIGHTS))
    for level in levels:
        for name in ('ssim','cs'):
            level[name]=num(level[name])
    return {'ssim':levels[0]['ssim'],'ms_ssim':num(ms),'levels':levels},detail


def edges(a,b):
    abs_a=abs_b=err=0.
    count=strong=weak=rev=0
    for axis in (0,1):
        for y in range(0,len(a)-(axis==0),128):
            strip=slice(y,y+128+(axis==0))
            x,z=np.diff(a[strip],axis=axis),np.diff(b[strip],axis=axis)
            aa,bb=np.abs(x),np.abs(z)
            abs_a+=aa.sum()
            abs_b+=bb.sum()
            err+=abs(x-z).sum()
            count+=x.size
            sel=aa>=8
            strong+=int(sel.sum())
            weak+=int((sel&(bb<aa)).sum())
            rev+=int((sel&(x*z<0)).sum())
    return dict(pairs=count,ngx_mean=num(abs_a/count),amd_mean=num(abs_b/count),
                gradient_mae=num(err/count),strong=strong,weak=weak,reversed=rev)


def describe(ref,a,b,ya,yb,delta,maps,xywh,previous=None):
    x,y,w,h=xywh
    require(min(h,w)>=11,'short region')
    r=np.s_[y:y+h,x:x+w]
    sums=[0,0]
    for j in range(y,y+h,128):
        sl=np.s_[j:min(j+128,y+h),x:x+w]
        d=b[sl].astype(np.int16)-a[sl]
        sums[0]+=int(abs(d).sum(dtype=np.int64))
        sums[1]+=int(np.square(d,dtype=np.int32).sum(dtype=np.int64))
    mae=sums[0]/(3*h*w)
    psnr=10*math.log10(255**2*3*h*w/sums[1]) if sums[1] else None
    if previous is not None:
        require(ref.num(mae)==previous['mae'] and ref.num(psnr)==previous['psnr_db'],
                'MAE/PSNR differ from baseline')
    # Keep windows entirely inside the selected rectangle.
    ss,sa,sb=(v[y:y+h-10,x:x+w-10] for v in maps)
    ydiff=yb[r]-ya[r]
    return dict(xywh=list(xywh),mae=num(mae),psnr_db=None if psnr is None else num(psnr),
                absolute_sum=sums[0],squared_sum=sums[1],de00_mean=num(delta[r].mean()),
                y_ngx=num(ya[r].mean()),y_amd=num(yb[r].mean()),
                y_bias=num(ydiff.mean()),y_mae=num(np.abs(ydiff).mean()),
                ssim=num(ss.mean()),contrast_ngx=num(sa.mean()),contrast_amd=num(sb.mean()),
                contrast_mae=num(abs(sb-sa).mean()),edges=edges(ya[r],yb[r]))


def tiled(field,side):
    h,w=field.shape
    require(h%side==w%side==0,'whole tiles required')
    return field.reshape(h//side,side,w//side,side).mean(axis=(1,3))


def worst_tiles(ref,a,b,ya,yb,delta,maps,prev):
    side=prev['side']
    tile=ref.tiles(a,b,side)
    require(tile==prev,'tile count, p95, peak or location')
    def corner(field):
        r,c=np.unravel_index(field.argmax(),field.shape)
        return [int(c)*side,int(r)*side]
    # Complete windows per tile. No bleed from the next tile.
    h,w=ya.shape
    def valid_tiles(data):
        blocks=np.lib.stride_tricks.sliding_window_view(data,(side-10,side-10))[::side,::side]
        require(blocks.shape[:2]==(h//side,w//side),'tile grid')
        return blocks.mean(axis=(2,3))
    grid={'mae':tile['max_xy'],'colour':corner(tiled(delta,side)),
          'ssim':corner(-valid_tiles(maps[0])),
          'contrast':corner(valid_tiles(abs(maps[1]-maps[2])))}
    return dict(previous=tile,extremes={k:describe(ref,a,b,ya,yb,delta,maps,(*xy,side,side))
                                        for k,xy in grid.items()})


def pair(ref,old,a,b):
    ref.registration(a,b)
    h,w=a.shape[:2]
    info,delta=colours(a,b)
    ya,yb=luma(a),luma(b)
    scores,maps=multi(ya,yb)
    full=describe(ref,a,b,ya,yb,delta,maps,(0,0,w,h),old['full'])
    require(full['ssim']==scores['ssim'],'inconsistent SSIM')
    regions={}
    for key,rect in ref.REGIONS.items():
        xywh=[v*w//2560 for v in rect]
        require(xywh==old[key]['xywh'],'different region')
        regions[key]=describe(ref,a,b,ya,yb,delta,maps,xywh,old[key])
    return dict(full=full,colour=info,structure=scores,regions=regions,
                tiles=worst_tiles(ref,a,b,ya,yb,delta,maps,old['tiles']))


def run(root):
    ref,baseline=reference()
    files={k:root/(k+'.png') for k in ref.PINS}
    require(len(files)==8 and all(sha(p)==ref.PINS[k] for k,p in files.items()),'PNG identity')
    data=dict(scene=baseline['scene'],method='single',reference=baseline['reference'],
              candidate=baseline['candidate'],source=baseline['source'],versions=ref.VERSIONS,
              inputs=ref.PINS, sources={'compare.py':CODE,'baseline.json':OLD,
                  'historical.py':sha(HERE/'historical.py')},
              environment={'numpy':np.__version__,'scipy':scipy.__version__,'Pillow':PIL.__version__},
              pairs={})
    for prefix,w,h in (('HD',1920,1080),('',2560,1440)):
        for family in ('Small','Silver'):
            key=family+str(h)
            def read(side):
                name=prefix+family+side
                return ref.read_png(files[name],(w,h),ref.PINS[name])
            print('Checking',key,file=sys.stderr,flush=True)
            data['pairs'][key]=pair(ref,baseline['pairs'][key],read('NV'),read('AMD'))
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    result=run(args.root)
    text=json.dumps(result,sort_keys=True,allow_nan=False,indent=2)+'\n'
    target=HERE/'historical.json'
    if args.verify:
        require(target.read_text()==text,'different record')
    else:
        target.write_text(text)
    print(sha(target))


if __name__=='__main__':
    main()
