"""Direct trained output is the reference here, not NVIDIA. Compare per-frame colour, structure and motion."""
import argparse,math,sys
import numpy as np
import native as n
from native import c,check,w,g,b,s,stripe
sys.path.insert(0,str(c.D.parent/'nvidia'))
import historical as h
import matched

def frame(a,z):
    check(a.shape==z.shape and a.dtype==z.dtype==np.uint8,'paired RGB8')
    delta=z.astype('i4')-a.astype('i4')
    rmse=n.rms(delta)
    colour,_=h.colours(a,z)
    la,lz=h.luma(a),h.luma(z)
    struct,(_,ca,cz)=h.multi(la,lz)
    edge=h.edges(la,lz)
    pix=np.abs(delta).max(-1)
    return dict(mae=float(abs(delta).mean()),rmse=rmse,exact=not bool(pix.any()),
                psnr_db=20*math.log10(255/rmse) if rmse else None,
                peak=int(pix.max()),peak_yx=list(map(int,np.unravel_index(pix.argmax(),pix.shape))) if rmse else None,
                de00=colour['de00_mean'],de00_peak=colour['de00_peak'],de00_xy=colour['peak_xy'],
                chroma_bias=colour['chroma_bias'],lightness_bias=colour['lightness_bias'],
                ssim=struct['ssim'],ms_ssim=struct['ms_ssim'],local_contrast_mae=float(abs(ca-cz).mean()),
                edge_mae=edge['gradient_mae'],strong=edge['strong'],weaker=edge['weak'],reversed=edge['reversed'])

def measure(ref,test):
    check(ref.shape==test.shape==(8,320,320,3),'clip')
    rows=[frame(a,z) for a,z in zip(ref,test,strict=True)]
    d=test.astype('i4')-ref.astype('i4')
    motion=np.diff(d,axis=0)
    src,fg=matched.pattern()
    static=~fg.any(0)
    obj=(d[1:]-np.roll(d[:-1],8,axis=2))[fg[1:]]
    reveal=fg[:-1]&~fg[1:]
    rmse=n.rms(d)
    return dict(rmse=rmse,psnr_db=20*math.log10(255/rmse) if rmse else None,
                exact_frames=sum(x['exact'] for x in rows),frames=rows,
                moving_object_step_error=n.rms(obj),static_step_error=n.rms(motion[:,static]),
                opening_error=n.rms(d[1:][reveal]),effect_rms=n.rms(test.astype('i4')-src),
                metrics={k:float(np.mean([r[k] for r in rows])) for k in
                         ('mae','de00','ssim','ms_ssim','chroma_bias','lightness_bias','local_contrast_mae','edge_mae')},
                totals={k:sum(r[k] for r in rows) for k in ('strong','weaker','reversed')})

def run(model,first):
    key=model+('-first' if first else '-paired')
    score=g.load(c.D/(key+'.json'))
    check(n.report(model,first)==score,'clock record changed')
    folder=c.LAB/('batch/clock42_'+model+'a')
    direct=stripe.read_rgba(c.LAB/'direct41'/(model+'-stripe-a')/'colour.rgba')[0]
    controls=g.load(c.D.parent/'evidence/real'/(model+'-1-v3-chime-event.json'))
    allruns={}
    for label in ('v3','chime','two','one'):
        if label in ('v3','chime'):
            rgb,refs=matched.read(c.LAB,model,'1',label)
            check(controls['methods'][label]['records']==refs,'baseline changed')
            test=rgb.astype('u1')
        else:test=stripe.read_rgba(folder/(label+'_stripe.rgba'))[0]
        val=measure(direct,test)
        allruns[label]=val
        print(label,val['exact_frames'],val['rmse'],val['static_step_error'],val['metrics']['de00'])
    w.save(c.D/(key+'-quality.json'),dict(model=model,power=1,status=score['status'],reference='native Mochi one pass',
             control=b.sha(c.D/(key+'.json')),direct_effect=n.rms(direct.astype('i4')-matched.pattern()[0]),
             colour_assumption='sRGB D65; PSNR null means exact',scripts={n.name:b.sha(n) for n in
             [c.D/'quality.py',c.Path(h.__file__),c.Path(matched.__file__)]},methods=allruns))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('--first',action='store_true')
    a=p.parse_args()
    run(a.model,a.first)
