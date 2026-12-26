"""No weighted score. Count separately the costs that preclude integration."""
from statistics import mean
from results import report,load,D
from records import combine,variants
import json,sys
def compare(phases=None):
    phases=phases or tuple(variants)
    stats=report(phases)
    wall=combine(phases)[-1]
    images=load('images')
    tiles=[group for style in images.values() for group in style.values()]
    noise=load('noise')
    data={}
    for m,v in wall.items():
        cases=[k for k in v if k[-1] in ('rise','fall','flash5')]
        assert len(cases)==18
        z=data[m]={}
        def check(a,b):return int(a-b>1.e-10)
        z['d18']=mean(v[k]['first6'] for k in cases)
        z['d18bad']=sum(check(v[k]['first6'],wall['V3'][k]['first6']) for k in cases)
        z['lightUnique']=dict()
        for key in ('age1','age2','first6','away','temporal','chroma'):
            z['lightUnique'][key]=[{'scene':list(k),'delta':v[k][key]-wall['V3'][k][key]} for k in cases if check(v[k][key],wall['V3'][k][key])]
        z['static']={c:sum(check(q[m][c],q['hybrid'][c]) for q in tiles) for c in ('N3','color','dark','edge','horizontal','N1')}
        z['worseTiles']=sum(q[m]['worse'] for q in tiles)
        z['light']={k:stats['light'][m][k]['V3']['worse'] for k in ('age1','age2','first6','temporal','away')}
        z['other']={g+'.'+k:stats[g][m][k]['V3']['worse'] for g,k in (
            ('effects','near1'),('effects','near2'),('dark','trail'),('dark','fluct'),('dark','control'),
            ('dark_walk','first6'),('dark_walk','away'),('dark_walk','temporal'),('tint_walk','first6'),
            ('tint_walk','away'),('pan','temporal'),('pan','stop'),('spill','rmse'),('intact','control'))}
        z['sparse']=noise['mean']['sparse']['out_step'][noise['names'].index(m)]
        z['failed']=sum(z['static'][k]>0 for k in ('N3','color','dark'))+sum(k>0 for k in z['light'].values())+sum(k>0 for k in z['other'].values())+int(z['sparse']>data['V3']['sparse']+1e-10)
    return data
if __name__=='__main__':
    new=compare(sys.argv[1:])
    print('method N3 colour dark badTiles light1 light2 first6 change away reducedMean reducedRegressions disqualifiers')
    for m,t in new.items():
        print(m, *list(t['static'].values())[:3], t['worseTiles'],*t['light'].values(),round(t['d18'],6),t['d18bad'],t['failed'])
    if len(sys.argv)==1:
        (D/'evidence/compare.json').write_text(json.dumps(new,indent=1,allow_nan=False)+'\n')
