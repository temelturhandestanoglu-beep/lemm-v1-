"""Standard library only. Rebuild compact CSV files and exact protocol checks."""
from pathlib import Path
from statistics import mean
from math import sqrt
import csv,sys
ROOT=Path('lab')
OUT=Path('veri')
METHODS=['Ortak','Sade','Bolgesel','Kapili','Kisa','Komsu','CiftAkis','Extra','Gercek2']
NAME=dict(zip(METHODS,['Ortak Hızlı','Sade','Bölgesel','Kapılı','Kısa','Komşu','Çift akış','Ekstrapolasyon','Gerçek 2']))
def read(p):
    with open(p,encoding='utf-8') as f:
        return [{k:(v if k=='method' else float(v)) for k,v in row.items() if v!=''} for row in csv.DictReader(f)]
def combine(mode):
    rows=[z for p in sorted((ROOT/'rows').glob(mode+'[0-9][0-9].csv')) for z in read(p)]
    assert rows,mode
    OUT.mkdir(exist_ok=True)
    with (OUT/(mode+'.csv')).open('w',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows([{k:(v if k=='method' else format(v,'.12g')) for k,v in z.items()} for z in rows])
def val(row,key):
    if key in row:return row[key]
    stat,sel=key.split(':')
    return mean(row['twin_'+stat+str(t)] for t in {'early':(1,2),'late':range(3,8),'all':range(1,8)}[sel])
def agg(data,m,key,k=None,ph=None):
    x=mean(val(r,key) for r in data if r['method']==m and (k is None or r['scene']==k) and (ph is None or r['phase']==ph))
    return sqrt(x) if key in ('obj_err','obj_chroma','obj_flick','empty_err','empty_chroma','empty_flick','local_err','edges') and x>0 else x
def test(rows,m,keys):
    def q(key,ratio=1):
        return agg(rows,m,key)<=agg(rows,'Sade',key)*ratio
    def change(key,k=None,ph=None):
        return agg(rows,m,key,k,ph)-agg(rows,'Sade',key,k,ph)
    early='toward:early'
    n=sum(change(early,k)<0 for k in keys)
    score=[
       q(early,.90) and n>=6 and all(change(early,ph=ph)<0 for ph in (0,1)),
       q('power:early') and q('toward:late'),
       q('obj_err',1.02) and q('obj_chroma',1.02) and q('obj_flick',1.05),
       q('power') and q('cpower'),
       not any(v['light_changes'] for v in rows if v['method']==m)]
    vsE=all(agg(rows,m,key)<agg(rows,'Extra',key) for key in (early,'toward:all','power:early'))
    return score,n,vsE
def fmt(x):
    return f'{x:.3f}'.replace('.',',') if not isinstance(x,str) else x
def table(head,body):
    def line(cols):return '| '+' | '.join(fmt(v) for v in cols)+' |\n'
    return line(head)+line(['---']+['---:']*(len(head)-1))+''.join(line(values) for values in body)+'\n'
def catalog(folder=OUT):
    def load(name):return read(folder/(name+'.csv'))
    dev=load('dev')
    fast=load('fast')
    zero=load('zero')
    dual=load('dual')
    detail=load('detail_fast')+load('detail_zero')
    scores=fast+zero+[r for r in dual if r['method']=='CiftAkis']
    keys=range(40,48)
    for rows,methods,ks in [(dev,METHODS[:6],range(20,30)),(scores,METHODS,keys)]:
        assert len(rows)==len(ks)*sum(1 if m in METHODS[-2:] else 2 for m in methods)
        for k in ks:
            for name in methods:
                subset=[r for r in rows if r['scene']==k and r['method']==name]
                assert sorted(r['phase'] for r in subset)==([-1] if name in METHODS[-2:] else [0,1])
                for r in subset:
                    assert abs(r['opened']-r['control']-r['excess'])<1e-7
                    assert abs(r['power']-r['cpower']-r['intensity'])<1e-7
                    assert r['same']>0 and r['n']>0
                    if name in ('Kapili','Kisa','Komsu','CiftAkis'):
                        assert r['empty_changes']==r['light_changes']==0
                        assert r['empty_err']==agg(rows,'Sade','empty_err',k,r['phase'])**2 or abs(r['empty_err']-agg(rows,'Sade','empty_err',k,r['phase'])**2)<1e-8
    assert [v for v in dual if v['method']=='Sade']==[v for v in fast if v['method']=='Sade']
    assert len(detail)==2*(len(fast)+len(zero))
    for d in detail:
        r=next(v for v in scores if all(d[x]==v[x] for x in ('method','scene','phase')))
        assert abs(d['direct']-r['twin_toward'+str(int(d['age']))])<1e-7
        assert abs(d['norm']-r['twin_area'+str(int(d['age']))])<1e-7
    return scores,detail,dev

def report():
    s,d,dev=catalog()
    keys=range(40,48)
    text='# Sabit sınavın sayısal dökümü\n\n'
    text+='Tüm yüzdeler alan payı. İlk iki ve yedi kare eşit kare ağırlıklı. Her sahne eşit ağırlıkta, her geçiş sırası sahne içinde yarı ağırlıkta. A ve B sırası tek akışlı Ekstrapolasyon ve Gerçek 2 için uygulanmaz.\n\n'
    def panel(title,head,fields,data=s,names=METHODS):
        return '## '+title+'\n\n'+table(['Yöntem']+head,[[NAME[m]]+[agg(data,m,key) for key in fields] for m in names])
    text+=panel('Aynı görüntü, farklı geçmiş',['Eski renk 1–2 %','Şiddet 1–2','Eski renk 3–7 %','Eski renk 1–7 %','Şiddet 1–7'],['toward:early','power:early','toward:late','toward:all','power:all'])
    for field,title in [('toward','Eski nesnenin rengine doğru alan, %'),('power','Yönsüz şiddet'),('area','Yönsüz alan, %')]:
        text+=panel(title,[str(i) for i in range(1,8)],[f'twin_{field}{i}' for i in range(1,8)])
    text+=panel('Nesneli ve nesnesiz eşler',['Açılan %','Kontrol %','Fark, puan','Açılan şiddet','Kontrol şiddeti','Şiddet farkı'],['opened','control','excess','power','cpower','intensity'])
    text+=panel('Gerçek 2 ile karşılaştırma, kod',['Tam kare','Renk','Oynama','Nesnesiz','Nesnesiz renk','Nesnesiz oynama'],['obj_err','obj_chroma','obj_flick','empty_err','empty_chroma','empty_flick'])
    text+='Gerçek 2 satırı bağımsız tekrarın taban farkını gösterir. Oynama, referansa göre hareketle hizalanmış hata değişimidir.\n\n'
    text+='## Sıra etkisi ve ışık\n\n'
    text+=table(['Yöntem','A ilk, eski renk 1–2 %','B ilk, eski renk 1–2 %','Işıkta değişen / toplam','Nesnesiz tüm değişimler'],[[NAME[m],agg(s,m,'toward:early',ph=1),agg(s,m,'toward:early',ph=0),str(int(sum(r['light_changes'] for r in s if r['method']==m)))+' / '+str(int(sum(r['lights'] for r in s if r['method']==m))),str(int(sum(r['empty_changes'] for r in s if r['method']==m)))] for m in METHODS[:-2]])
    text+='Işık ve nesnesiz farkların dayanağı Sade. İki sıra aynı 27.000 ışık pikselini ayrı ayrı ölçer.\n\n'
    text+='## İlk ikide eski renge giden alan, dizi bazında %\n\n'
    text+=table(['Dizi','Sabit piksel']+[NAME[m] for m in METHODS],[[str(k),str(int(agg(s,'Sade','same',k)))]+[agg(s,m,'toward:early',k) for m in METHODS] for k in keys])
    text+='## Sade karşısında kazanılan sahne sayısı\n\n'
    fields=['toward:early','power:early','toward:all','power','obj_err','obj_chroma','obj_flick']
    text+=table(['Yöntem','Eski renk 1–2','Şiddet 1–2','Eski renk 1–7','Açılan şiddet','Tam kare','Renk','Oynama'],[[NAME[m]]+[str(sum(agg(s,m,f,k)<agg(s,'Sade',f,k) for k in keys))+'/8' for f in fields]for m in METHODS if m!='Sade'])
    text+='## Ön kayıt koşulları\n\n'
    body=[]
    for m in ['Komsu','CiftAkis']:
        accept,wins,vs=test(s,m,keys)
        body.append([NAME[m]]+['Geçti' if f else 'Kaldı' for f in accept]+['Evet' if vs else 'Hayır'])
    text+=table(['Yöntem','1','2','3','4','5','Ekstrapolasyon için ek üç ölçüt'],body)
    text+='Komşu tek ana adaydır. Çift akış sonradan tanımlanmış bir tanı deneyidir. Hiçbir kontrol onun yerine seçilmedi.\n\n'
    text+=panel('Ek tanı, ilk iki karede aynı kalan noktalar',['Eski renk %','Ters yön %','Toplam alan %','Yerel hata','Yatay fark hatası','Ortalama mutlak uygulama'],['direct','inverse','norm','local_err','edges','gain'],d,[m for m in METHODS if m!='CiftAkis'])
    text+='Ters yön, eski renk eksenine izdüşümün −2,3 ve altında olduğu alandır. Toplam alan her yönde ΔE ≥ 2,3. Yatay fark hatası yalnız yan yana iki sabit piksel için hesaplandı. Uygulama, ekran çıktısının kaynak RGB’den ortalama mutlak farkı (kod). Bu tanılar ön kayda dahil edilmedi.\n\n'
    text+=panel('Eski 20–29, geliştirme dizileri',['Eski renk 1–2 %','Şiddet 1–2','Eski renk 1–7 %','Tam kare','Renk','Oynama'],['toward:early','power:early','toward:all','obj_err','obj_chroma','obj_flick'],dev,METHODS[:6])
    text+='Bu 10 dizi daha önce incelendiği için sekiz yeni sınav dizisinin ortalamasına eklenmedi.\n'
    return text

if __name__=='__main__':
    if '--collect' in sys.argv:
        for mode in ('fast','dev','dual','zero','detail_fast','detail_zero'):combine(mode)
    out=report()
    if '--verify' in sys.argv:
        assert Path('TABLOLAR.md').read_text()==out
        print('OK')
    else:Path('TABLOLAR.md').write_text(out)
