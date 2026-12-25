"""uclu.py ESKI.json YENI.json : yayimlanan Sade (V3), bugunku secenek (u1) ve aday (u2); oranlar V3'e gore, ON-KAYIT'in sahne sinirlari"""
import json,sys
A,B=[{(a,g,s):r for a,g,s,r in json.load(open(p))} for p in sys.argv[1:3]]; S=[]; [S.append(k[2]) for k in A if k[2] not in S]
def kal(v,y):
    k=[]
    if y['pay']>v['pay']+.2 or y['bas']>v['bas']+.05: k.append('hayalet')
    if max(y[a]/v[a] for a in('tit_y','tit_u','tit_b'))>1.03: k.append('titreme')
    if y['det']<.98*v['det'] or y['fig']<.98*v['fig']: k.append('ayrinti')
    if abs(y['ton']-v['ton'])>.6 or abs(y['ton_b']-v['ton_b'])>.15: k.append('ton')
    if any(y[a]<.97*v[a] and v[a]-y[a]>.1 for a in('etki','etki_b')): k.append('etki')
    return ', '.join(k) or '-'
print('sahne            pay: V3   u1   u2 |  basamak: V3   u1   u2 | fig u1   u2 | duvar u1  u2 | tit_y u1  u2 | tit_u u1  u2 | etki u1  u2 | ton u1    u2 | tutmayan u1 / u2')
for g in '23':
    for s in S:
        if ('Y',g,s) not in B: continue
        v,a,b=A['V3',g,s],A['Y',g,s],B['Y',g,s]; o=lambda q:f"{a[q]/v[q]:.3f} {b[q]/v[q]:.3f}"
        print(f"{g} {s:10s} {v['pay']:7.2f} {a['pay']:6.2f} {b['pay']:6.2f} | {v['bas']:6.2f} {a['bas']:5.2f} {b['bas']:5.2f} | {o('fig')} | {o('det')} | {o('tit_y')} | {o('tit_u')} | {o('etki')} | {a['ton']-v['ton']:+.2f} {b['ton']-v['ton']:+.2f} | {kal(v,a)} / {kal(v,b)}")
