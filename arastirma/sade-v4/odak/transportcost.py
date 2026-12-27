"""Adım 0 → 1 için R16F güven kanalını incele. Yalnız kaynak ve CPU aritmetiği."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

D=Path(__file__).resolve().parent
OUT=D/'evidence/transportcost.json'
PREFIX='../../../third_party/mochizuki/windows/'
IL=PREFIX+'shaders/renodx-fast/il.comp'
HOST=PREFIX+'src/core/nr_renodx.cpp'
PINS={
    IL:'1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053',
    HOST:'76901f318587b1c09249b25760cd054b3e9e83134543ac9a65974a5f477e8594',
    '../bagimsiz/make.py':'4c82c4bad4776b7675518426dfe0585a4f358aa949297d3ff5e374bb2b1538c1',
    'jointshader.py':'e675eddc3477906e95d6f1404ffaf5cd0319284807835837a6a0e25378880fc3',
}
F=np.float32


def sources():
    files={name:hashlib.sha256((D/name).read_bytes()).hexdigest()
           for name in (*PINS,'transportcost.py','test_transportcost.py')}
    for k,v in PINS.items():
        assert files[k]==v,k
    return files


def sites():
    # Bunlar metindeki erişimler. Derlenmiş ikilide veya her çağrıda gerçekleşen okuma sayısı değiller.
    lines=(D/IL).read_text().splitlines()
    def places(word):
        return [i for i,s in enumerate(lines,1) for _ in range(s.count(word))]
    loads=places('imageLoad(Trust,')
    stores=places('imageStore(Trust,')
    assert stores==[1907] and loads==[368,506,676,676,676,680,722,881,1363,1663,1998,2010,2118]
    evidence={78:'binding = 22, r16f',137:'0xFFFFE000u',662:'sure = s_flag[1] == 0u',
              676:'if (!sure)',680:'if (!sure)',747:'now_at(g_place[0]).a >= 0.999',
              1198:'if (a4 < 1.0)',1363:'if (holes)',1504:'g_moved[0].a',
              1690:'mix(fill[i], old.rgb, trust)',1782:'around(ip, q, l, em, es, lo, hi, pq)',
              1899:'smoothstep(0.05, 0.2, r)',1907:'pc.flags & 652u',1998:'pc.flags & 64u',
              2120:'vec4(fresh, g_here)'}
    for line,term in evidence.items():
        assert term in lines[line-1],line
    return dict(text_load_lines=loads,text_store_lines=stores)


def smooth(a,b,z):
    t=np.clip((z-F(a))/(F(b)-F(a)),F(0),F(1))
    return t*t*(F(3)-F(2)*t)


def colour(delta):
    # Sabit hareket, düz alanlar. Taşınan ve aynı konumdaki önceki renk eşit.
    # Kutu eşiği varsayılan. Diğer güvenler bir. t_d gerekirse daha sonra uygulanır.
    x=np.full(3,.5,F)
    previous=x.copy()
    previous[0]+=F(delta)
    luma=np.array([.2126,.7152,.0722],F)
    em=es=abs((x-previous)@luma)
    stay=smooth(0.,.03,em-es)
    change=abs(x-previous).max()
    bad=max(smooth(.025,.10,min(em,es)),smooth(.04,.15,change))
    trust=min(1.-bad,1.-smooth(.015,.05,min(em,es)),1.-smooth(.02,.06,change))
    assert stay==0.
    return dict(x=x.tolist(),pq=previous.tolist(),speed=4.,max_codes=float(change)*255.,
                mean_luma_error=float(em),stay=float(stay),non_depth_trust=float(trust))


def depth(previous):
    # 2 × 2 alan aynı değerde. min işleminin diğer girdileri 1, stay 0.
    r=(previous-F(.5))/F(.5)
    return F(1)-smooth(.05,.2,r)


def words(v):
    assert v.dtype==F and np.all((0.<=v)&(v<=1.))
    # Bağımsız iki sayısal varsayım. as_stored piramit için keser.
    # Gerçek imageStore'un sürücüye bağlı davranışını burada ölçmüyoruz.
    cut=np.where(v<F(2.**-14),np.trunc(v*F(2.**24))/F(2.**24),
                 (v.view(np.uint32)&np.uint32(0xffffe000)).view(F))
    return tuple(x.astype(np.float16).view(np.uint16) for x in (v,cut))


def sweep():
    current=.5
    prev=np.arange(2**19,2**19+2**17+1,dtype=F)/F(2**20)
    t=depth(prev)
    nearest,cut=words(t)
    agreed=np.unique(nearest[nearest==cut])
    normals=agreed[agreed>=0x400]
    # R16F alt normallerini çıkarsak da iki ayrı durum için [0,1] yetmez.
    assert len(normals)*2>0x3c02
    values={}
    for word in (0x0000,0x0001,0x37ff,0x3800,0x3801,0x3bff,0x3c00):
        ids=np.flatnonzero((nearest==word)&(cut==word))
        i=int(ids[len(ids)//2])
        if word==0x3800:
            i=int((.5625-current)*2**20)
            assert nearest[i]==cut[i]==word
        values[f'{word:04x}']=dict(previous=float(prev[i]),computed=float(t[i]),
                                  stored=float(nearest[i].view(np.float16)))
    return dict(current=current,previous_min=float(prev[0]),previous_max=float(prev[-1]),
                step=2.**-20,points=len(t),nearest=len(np.unique(nearest)),cut=len(np.unique(cut)),
                agreed_codes=len(agreed),agreed_positive_normal=len(normals),
                agreed_subnormal=int(((agreed>0)&(agreed<1024)).sum()),witnesses=values)


def capacity():
    u=np.arange(65536,dtype=np.uint16)
    h=u.view(np.float16)
    finite=np.isfinite(h)
    ok=finite&(h>=0.)&(h<=1.)
    vals,counts=np.unique(h[ok],return_counts=True)
    assert np.all(counts[vals>0.]==1) and counts[0]==2
    positive=int((vals>0.).sum())
    normal=(u&0x7c00)!=0
    sub=(u&0x7fff)<0x400
    assert np.array_equal(u[ok&~sub],np.arange(0x400,0x3c01,dtype=np.uint16))
    # İşaret bitini negatif sıfır ile kaydetsen bile <0 bunu ayırmaz.
    z=np.array([0x0000,0x8000],np.uint16).view(np.float16)
    assert z[0]==z[1] and not (z<0.).any() and np.signbit(z[1])
    return dict(interval_codes=int(ok.sum()),numeric_values=len(vals),single_encoding_positive=positive,
                positive_subnormal=int((ok&sub&(h>0.)).sum()),normal_signed=int((normal&finite).sum()),
                zero_words=['0000','8000'],negative_zero_less_than_zero=bool(z[1]<0.),
                two_states_needed=2*len(vals))


def consume(w):
    # Adım 4'te bir kanalda fill=0, old=1/8 olan yerel karışımın cebiri.
    value=float(np.uint16(w).view(np.float16))
    return dict(word=f'{w:04x}',weight=value,clamped=min(1.,max(0.,value)),
                skip_fill=value>=1.,mix=None if value>=1. else .125*value)


def run():
    files=sources()
    examples=[colour(x) for x in (0.,1./64.)]
    assert all(x['non_depth_trust']==1. for x in examples)
    a=sweep()
    b=capacity()
    return dict(inputs=files,access=sites(),flat=examples,depth=a,binary16=b,
                direct=[consume(v) for v in (0x3800,0xb800,0x3801,0x3c00,0xbc00)],
                normal_pairs=2*a['agreed_positive_normal'],
                shortage=2*a['agreed_positive_normal']-b['interval_codes'])


def verify(doc):
    if not __debug__:
        raise RuntimeError('Denetimleri açık çalıştırın.')
    assert doc==run()
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if args.write:
        result=run()
        verify(result)
        OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    verify(json.loads(OUT.read_text()))
