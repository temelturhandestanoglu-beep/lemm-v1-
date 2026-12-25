"""bak.py a.json.. : V3 ile adayi yan yana, sinirlarla"""
import json,sys
q='pay bas en tit_y tit_u tit_b gren ton etki ton_b etki_b det fig'.split(); T={}
for d in sys.argv[1:]:
    for a,g,s,r in json.load(open(d)): T[a,g,s]=r
S=[]; [S.append(k[2]) for k in T if k[2] not in S]
print(' '*13+' '.join(f'{k:>6s}' for k in q))
for g in '23':
    for s in S:
        v,y=T['V3',g,s],T['Y',g,s]
        for n,r in(('V3',v),('yeni',y)): print(f'{g} {s:7s}{n:4s}'+' '.join(f'{r[k]:6.2f}' if k in('en','gren','ton') else f'{r[k]:6.3f}' for k in q))
        k=[]
        if y['pay']>v['pay']+.2 or y['bas']>v['bas']+.05: k.append('hayalet')
        if max(y[a]/v[a] for a in('tit_y','tit_u','tit_b'))>1.03: k.append('titreme')
        if y['det']<.98*v['det']: k.append('duvar ayrintisi')
        if y['fig']<.98*v['fig']: k.append('figur ayrintisi')
        if abs(y['ton']-v['ton'])>.6: k.append('ton')
        if any(y[a]<.97*v[a] and v[a]-y[a]>.1 for a in('etki','etki_b')): k.append('etki')
        print(f"      oran: fig {y['fig']/v['fig']:.3f} det {y['det']/v['det']:.3f} titreme {y['tit_y']/v['tit_y']:.3f} {y['tit_u']/v['tit_u']:.3f} etki {y['etki']/v['etki']:.3f} {y['etki_b']/v['etki_b']:.3f} ton {y['ton']-v['ton']:+.2f} -> {'TUTMAYAN: '+', '.join(k) if k else 'hepsi tutuyor'}")
