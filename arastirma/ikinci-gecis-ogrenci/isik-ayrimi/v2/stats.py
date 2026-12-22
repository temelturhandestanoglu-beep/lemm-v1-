"""Standard library only. Build pooled machine-readable tables and audit the protocol."""
from statistics import mean
from pathlib import Path
import csv,math,sys
V=Path('v2')
METHODS={'Sade':'Sade','Komsu':'Komşu','Motion':'Yalnız hareket','V2':'Komşu 2','Extra':'Ekstrapolasyon'}
ROOTS=('err','flick','chroma','edge','local1','local2')
def read(p):
    with Path(p).open() as f:return list(csv.DictReader(f))
def combine(group):
    data=[r for f in sorted((V/'rows').glob(group+'[0-9][0-9].csv')) for r in read(f)]
    with (V/(group+'.csv')).open('w') as file:
        out=csv.DictWriter(file,fieldnames=data[0],lineterminator='\n')
        out.writeheader()
        for v in data:out.writerow({k:val if k in ('case','method') else format(float(val),'.11g') for k,val in v.items()})
def value(d,m,key,k=None,ph=None):
    val=mean(float(z[key]) for z in d if z['method']==m and (k is None or int(z['scene'])==k) and (ph is None or int(z['phase'])==ph))
    return math.sqrt(val) if key in ROOTS and val>0 else val
def impact(d,m,key,ref='Sade'):
    return (value(d,m,key)/value(d,ref,key)-1)*100
def wins(d,m,key,ref='Sade'):
    t=[value(d,m,key,k)-value(d,ref,key,k) for k in sorted(set(int(z['scene'])for z in d))]
    return sum(q<0 for q in t)
def checks(d):
    q=lambda key: value(d,'V2',key)
    ok=lambda key,ref='Sade': q(key)<=value(d,ref,key)
    c1=impact(d,'V2','dir_early')<=-10 and wins(d,'V2','dir_early')>=6 and all(value(d,'V2','dir_early',ph=j)<value(d,'Sade','dir_early',ph=j) for j in (0,1))
    c2=all(ok(k) for k in ('strength_early','dir_late','power','cpower')) and q('inv_early')<=1+value(d,'Sade','inv_early') and q('light')==0
    c3=all(impact(d,'V2',key)<=tol for key,tol in [('err',2),('chroma',2),('flick',5),('edge',5)])
    c4=all(ok(key,'Komsu') for key in ('dir_early','strength_early'))
    c5=all(q(key)<value(d,'Extra',key) for key in ('dir_early','strength_early','dir_all','strength_all')) and wins(d,'V2','strength_early','Extra')>=5
    return c1,c2,c3,c4,c5

def audit(d,group):
    ids={'dev':[*range(20,30),*range(40,48)],'test':list(range(60,68)),'stress':[60,61,64,65]}
    assert len(d)==len(ids[group])*(8 if group=='dev' else 9)
    for k in ids[group]:
        sub=[v for v in d if int(v['scene'])==k]
        assert len(set(z['same']for z in sub))==1 and int(sub[0]['same'])>0
        assert all(z['case']==('exact' if group!='stress' else 'noise' if k<62 else 'half') for z in sub)
        for method in METHODS:
            phases=sorted(int(z['phase'])for z in sub if z['method']==method)
            assert phases==([0,1] if method!='Extra' else [] if group=='dev' else [-1])
    for r in d:
        q=lambda col:float(r[col])
        assert abs(q('power')-q('cpower')-q('intensity'))<1e-7
        for ty in ['dir','inv','strength','area']:
            assert abs(q(ty+'_early')-(q(ty+'1')+q(ty+'2'))/2)<1e-7
            assert abs(q(ty+'_all')-(q(ty+'_early')*2+q(ty+'_late')*5)/7)<1e-7
        for j in range(1,8):
            assert q(f'dir{j}')+q(f'inv{j}')<=q(f'area{j}')+1e-7
        if group!='stress' and r['method']=='Sade':assert q('empty_changed')==q('light')==0
    if group=='dev':
        before=read('veri/dev.csv')+read('veri/fast.csv')
        for v in d:
            if v['method']not in ('Sade','Komsu'):continue
            r=next(x for x in before if all(x[k]==v[k] for k in ['scene','phase','method']))
            for k,f in [('err','obj_err'),('power','power'),('cpower','cpower'),('dir1','twin_toward1'),('strength2','twin_power2')]:
                assert abs(float(v[k])-float(r[f]))<1e-6,(v['scene'],v['method'],k)
def fmt(x):return f'{x:.3f}'.replace('.',',') if isinstance(x,float) else str(x)
def table(cols,body):
    def line(q):return '| '+' | '.join(map(fmt,q))+' |\n'
    return line(cols)+line(['---']+['---:']*(len(cols)-1))+''.join(line(row)for row in body)+'\n'
def panel(d,title,labels,keys):
    return '### '+title+'\n\n'+table(['Yöntem']+labels,[[name]+[value(d,m,key)for key in keys]for m,name in METHODS.items() if any(z['method']==m for z in d)])
def write():
    dev,exact,stress=[read(V/(x+'.csv')) for x in ['dev','test','stress']]
    for d,g in zip([dev,exact,stress],['dev','test','stress']):audit(d,g)
    result='# Komşu 2 ölçümleri\n\nHer sahne eşit ağırlıklı. Her geçiş sırası sahnenin yarısı. Ekstrapolasyon tek sırayla ölçülür. Alanlar yüzde, şiddetler eşik üstü ortalama Lab farkı. Kod hataları iki ayrı referansla hesaplanır. Düşük değer daha iyi.\n\n'
    result+='## Yeni sekiz sahne\n\n'
    result+=panel(exact,'Farklı geçmişli eşler',['Eski renk 1–2','Ters renk 1–2','Şiddet 1–2','Eski renk 3–7','Eski renk 1–7','Şiddet 1–7'],['dir_early','inv_early','strength_early','dir_late','dir_all','strength_all'])
    for title,prefix in [('Eski renk yönünde alan','dir'),('Ters yönde alan','inv'),('Yönsüz alan','area'),('Yönsüz şiddet','strength')]:
        result+=panel(exact,title,list(range(1,8)),[prefix+str(j) for j in range(1,8)])
    result+=panel(exact,'Gerçek 2 ile fark, kod',['Tam kare','Renk','Oynama','Kenar','Yerel 1','Yerel 2'],['err','chroma','flick','edge','local1','local2'])
    result+=panel(exact,'Nesneli ve nesnesiz',['Açılan','Kontrol','Alan farkı','Açılan şiddet','Kontrol şiddeti','Şiddet farkı'],['opened','control','excess','power','cpower','intensity'])
    result+='### Geçiş sıraları ve ışık\n\n'+table(['Yöntem','B önce, eski renk 1–2','A önce, eski renk 1–2','Işıkta değişim','Nesnesiz tüm değişimler'],[[name]+[value(exact,m,'dir_early',ph=j)for j in [0,1]]+[sum(int(v[q]) for v in exact if v['method']==m) for q in ['light','empty_changed']]for m,name in METHODS.items() if m!='Extra'])
    result+='İki sıra toplamı 16.428 ışık olayı gözlemi. Değişimler Sade’ye göre sayılır.\n\n'
    for key,title in [('dir_early','İlk iki karede eski renk'),('strength_early','İlk iki karede şiddet'),('err','Tam kare hatası')]:
        result+='### '+title+'\n\n'+table(['Sahne','Sabit nokta']+list(METHODS.values()),[[k,int(value(exact,'Sade','same',k))]+[value(exact,m,key,k)for m in METHODS] for k in range(60,68)])
    fields=['dir_early','strength_early','dir_all','strength_all','err','chroma','flick','edge']
    result+='### Komşu 2 kaç sahnede daha iyi?\n\n'+table(['Karşılaştırma','Eski renk 1–2','Şiddet 1–2','Eski renk 1–7','Şiddet 1–7','Tam kare','Renk','Oynama','Kenar'],[[METHODS[m]]+[str(wins(exact,'V2',key,m))+'/8'for key in fields] for m in ['Sade','Komsu','Extra']])
    result+='### Ön kayıt denetimi\n\n'+table(['Koşul','Sonuç'],[[a,'Geçti' if ok else 'Kaldı']for a,ok in zip(['1. Erken alan ve tutarlılık','2. Şiddet, kontrol ve ters renk','3. Görüntü kalitesi','4. İlk Komşu','5. Ekstrapolasyon ek şartları'],checks(exact))])
    result+='## Önceki 18 sahne, geliştirme\n\n'
    result+=panel(dev,'Ortalama',['Eski renk 1–2','Ters renk 1–2','Şiddet 1–2','Tam kare','Renk','Oynama','Kenar'],['dir_early','inv_early','strength_early','err','chroma','flick','edge'])
    result+=table(['Sahne','Sade alan','Komşu alan','V2 alan','Sade şiddet','Komşu şiddet','V2 şiddet'],[[k]+[value(dev,m,y,k)for y in ('dir_early','strength_early')for m in ['Sade','Komsu','V2']]for k in [*range(20,30),*range(40,48)]])
    result+='## Hatalı vektörlerle yeniden hesaplanan sahneler\n\nBurada ağ ve shader aynı bozuk vektörleri aldı. Karşılaştırma hedefi temiz harekette Gerçek 2. Yalnız hareket satırı yeni tespit ve ilk Komşu kuralı ile hesaplandı.\n\n'
    for k in [60,61,64,65]:
        result+=panel([v for v in stress if int(v['scene'])==k],str(k)+(' · ±0,75 piksel gürültü' if k<62 else ' · yarım çözünürlük'),['Eski renk 1–2','Ters renk 1–2','Şiddet 1–2','Tam kare','Renk','Oynama','Kenar'],['dir_early','inv_early','strength_early','err','chroma','flick','edge'])
    return result
if __name__=='__main__':
    if '--collect' in sys.argv:
        for g in ['dev','test','stress']:combine(g)
    s=write()
    if '--verify' in sys.argv:assert (V/'TABLOLAR.md').read_text()==s
    else:(V/'TABLOLAR.md').write_text(s)
    print('OK',checks(read(V/'test.csv')))
