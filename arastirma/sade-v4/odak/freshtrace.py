"""21. seri öncesi. Occupancy ortak histogramlarını yeni ölçüm yapmadan çöz."""
from pathlib import Path
import argparse
from collections import Counter
import hashlib
import json
from math import prod

D=Path(__file__).resolve().parent
E=D/'evidence'
OUT=E/'freshtrace.json'
SHA={
 'occupancy.json':'bb716445c67b67257364fffad0c00de9c872af2700846a937547df9f4954fbef',
 'parity_grove.json':'1b40d2b9780ccf6dbd27a21695a64f3efa0025583b7dd6a1eadbc20d7f1ffe20',
 'parity_crown.json':'2eefa6b2c66f4c4c68406cc692e6ce9beff2f770e762ff3dc274a9209deb8a45',
}
COMMON='31ef4afdf98356a71485a322aea151486741e010d52d71d08c0fe1204d310d9c'
SLICES={'uncover':('walk30','walk60'),'light':('rise','fall','flash5'),'late_flash':('flash6',)}
NETS=('base','alt')
SURFACES=('dark','mid','colour')
ROLES=('scene','wall')
CLASSES=['0','(0,.25]','(.25,.5]','(.5,.75]','(.75,1)','1']
BINS=dict(gap=6,age=6,usable=2,slot=2,aux=6,raw=5,colour=5,colour_delta=5,trust=3,
          used=3,late=3,motion=2,sum_colour=2)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def verify_code(paths,clean):
    # İki tam ve temiz kaynağı önce arşivdeki imzalara bağla.
    common=[]
    old='if (fits >= 1.0) return old_share;'
    new='if (fits >= 1.0) { v4_change=0.; return old_share; }'
    for name,path in zip(('larch','cedar'),paths,strict=True):
        assert sha(path)==clean[name]
        before,body=path.read_text().split('vec3 v4_picture(vec3 x,vec3 p,vec3 q){')
        picture,end=body.split('// END_PICTURE')
        assert 'float gap=v4_gap;' in picture and 'v4_valid' in picture
        assert end.count(new)==int(name=='cedar') and end.count(old)==int(name=='larch')
        if name=='cedar':
            assert 'addedC=(clamp(g_new,0.,1.)*(1.-gap))*(sqH/(sqH+varH));' in picture
        common.append(before+end.replace(new,old))
    assert common[0]==common[1] and digest(common[0].encode())==COMMON


def decode(hist):
    # İlk üç alanı ve merkez güvenini tek bir ortak kelimeden ayır.
    divisor=prod(tuple(BINS.values())[3:])
    trust_step=prod(tuple(BINS.values())[9:])
    result=Counter()
    previous=-1
    for word,count in hist:
        assert type(word)==type(count)==int and previous<word<72*divisor and count>0
        previous=word
        b,tail=divmod(word//divisor,12)
        n,valid=divmod(tail,2)
        trust=(word//trust_step)%BINS['trust']
        result[b,n,valid,trust]+=count
    assert result
    return result


def check_decoder():
    # Her kombinasyonda geri kalan basamakları en küçük ve en büyük değere kur.
    for b in range(6):
        for n in range(6):
            for v in range(2):
                for t in range(3):
                    expected=dict(gap=b,age=n,usable=v,trust=t)
                    words=[]
                    for edge in (0,1):
                        word=0
                        for field,base in BINS.items():
                            word=base*word+expected.get(field,edge*(base-1))
                        words.append([word,1])
                    assert decode(words)==Counter({(b,n,v,t):2})


def score(table):
    def total(test):
        return sum(count for key,count in table.items() if test(*key))
    rows=dict(centres=sum(table.values()),
              b0_n0=[total(lambda b,n,v,t:b==n==0 and v==k)for k in range(2)],
              b0_nplus=[total(lambda b,n,v,t:b==0 and n>0 and v==k)for k in range(2)],
              b0_n1=[total(lambda b,n,v,t:b==0 and n==5 and v==k)for k in range(2)],
              b0_nplus_trust=[total(lambda b,n,v,t:b==0 and n>0 and t==k)for k in range(3)],
              bpartial_n0=total(lambda b,n,v,t:0<b<5 and n==0),
              bpartial_nplus=total(lambda b,n,v,t:0<b<5 and n>0),
              b1_n0=total(lambda b,n,v,t:b==5 and n==0),
              b1_nplus=total(lambda b,n,v,t:b==5 and n>0),
              valid_bplus=total(lambda b,n,v,t:v and b>0),
              cells=[[*key,count]for key,count in sorted(table.items())])
    assert rows['valid_bplus']==0 and total(lambda b,n,v,t:v and not t)==0
    assert sum(rows['b0_nplus_trust'])==sum(rows['b0_nplus'])
    assert rows['centres']==sum(rows['b0_n0']+rows['b0_nplus'])+sum(rows[k]for k in
           ('bpartial_n0','bpartial_nplus','b1_n0','b1_nplus'))
    return rows


def combine(cases,role,age):
    table=Counter()
    for case in cases:
        table.update({tuple(cell[:-1]):cell[-1] for cell in case[role][age]['cells']})
    return score(table)


def compute(paths=None):
    check_decoder()
    for name,h in SHA.items():
        assert sha(E/name)==h
    data,prior,new=(json.loads((E/name).read_text())for name in SHA)
    assert data['strength']==3. and data['source']==sha(D/'occupancy.py')
    assert list(data['bins'].items())==list(BINS.items())
    meta=data['capture']
    assert meta['inputs']['arastirma/sade-v4/odak/occupancy_capture.py']==sha(D/'occupancy_capture.py')
    clean={'larch':prior['results']['larch']['clean'],'cedar':new['results']['cedar']['clean']}
    assert clean['larch']==meta['generated']['larch/trace.comp']
    assert new['sha256']['shader']==sha(D/'crownshader.py')
    assert prior['sha256']['shader']==sha(D/'groveshader.py')
    if paths is not None:verify_code(paths,clean)
    devices={net['device'] for net in meta['networks'].values()}
    assert len(devices)==1
    events=sum(SLICES.values(),())
    assert set(data['cases'])=={f'{net}/{s}/{e}'for net in NETS for s in SURFACES for e in events}
    cases={}
    for key,roles in data['cases'].items():
        net,material,event=key.split('/')
        size=meta['networks'][net]['sizes'][material+'/'+event]
        assert tuple(roles)==ROLES
        cases[key]={}
        for role in ROLES:
            rows=cases[key][role]=[score(decode(h))for h in roles[role]['hist']]
            assert len(rows)==6 and all(row['centres']==size for row in rows)
            if role=='wall':
                assert all(row['b0_n0']==[0,size] for row in rows)
    for s in SURFACES:
        for e in events:
            assert cases[f'base/{s}/{e}']==cases[f'alt/{s}/{e}']
    groups={}
    for family,events in SLICES.items():
        selected=[v for k,v in cases.items()if k.split('/')[-1] in events]
        grouped=groups[family]={}
        for role in ROLES:
            rows=grouped[role]=[combine(selected,role,i)for i in range(6)]
            # Dört kenar toplamını arşivdeki asıl histogramlarla denetle.
            for r,q in zip(rows,data['summary'][family][role]['ages'],strict=True):
                assert r['centres']==q['n']
                for j,field in enumerate(('gap','age','usable','trust')):
                    counts=[sum(t[-1] for t in r['cells']if t[j]==i) for i in range(BINS[field])]
                    assert counts==q['bins'][field]
    return dict(phase='freshtrace',strength=3.,source=sha(Path(__file__)),archive=SHA,
                clean=clean,common=COMMON,model_measured='larch',device=devices.pop(),
                groups=groups,roles=list(ROLES),indices=['b','n','valid','trust','count'],
                bins=CLASSES,trust=['0','(0,1)','1'],valid_order=[False,True],cases=cases)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--clean',type=Path,nargs=2,metavar=('LARCH','CEDAR'))
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    if args.write and not args.clean:cli.error('İki temiz kaynak gerekli')
    doc=compute(args.clean)
    if args.write:OUT.write_text(json.dumps(doc,allow_nan=False,separators=(',',':'))+'\n')
    assert doc==json.loads(OUT.read_text())
    print('OK',doc['device'],sha(OUT))
