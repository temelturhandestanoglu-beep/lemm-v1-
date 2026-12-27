"""Portable 52-condition Turkish Pinion report with auditable per-condition denominators."""
import csv,io,sys
from pathlib import Path
from html import escape
from summary import D,sha,read
from matrix26 import require
from progress28 import num,stat,KEYS,steps,total

TITLE='Sade-V4-Pinion-31'
LINK='https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.19-sade-v4/arastirma/sade-v4/odak'
GROUPS=('Duvar ve doku','İki levha','Çift saçak','Parlama ve gölge','Hareketli kamera')
FILES=('pinion31_old','pinion31_camera','rb31a_score','fener31a_score','harbor31a_score')
NAMES=('V3','shuttle','pinion','spindle','capstan')

def pct(x,d=2):return '%'+num(x,d)
def rate(a,b):return 100*(1-b/a)
def summarize(rows):
    return [sum(p['n']for p in rows),*[rate(stat(rows,'V3',k),stat(rows,'pinion',k))for k in KEYS],
           steps(rows,'pinion'),total(rows,'pinion','halo'),sum(p['worse']for p in rows)]

def load():
    doc=read('pinion31_review')
    require(doc['selected']=='pinion' and all(sha(D/k)==v for k,v in doc['sources'].items()))
    rows=[]
    for label,file,g in zip(GROUPS,FILES,doc['groups'].values(),strict=True):
        raw=read(file)['records']
        require(raw.keys()==g['records'].keys())
        for tag,r in g['records'].items():
            s=raw[tag]
            q=s['contrasts']['V3/pinion']
            m=q['movement']
            n,w,b=[sum(m[k]) for k in ('n','worse','better')]
            require(n==5*r['n'] and b+w<=n and r['values']['pinion']['means']==s['means']['pinion'])
            peak=s['peaks']['pinion']['worst_step']['pixel']
            rows.append(dict(r,group=label,tag=tag,worse=w,better=b,same=n-w-b,peak=peak['delta'],
                here=peak['scores']['V3'],loss={k:v['delta']>0 for k,v in q['worst_step'].items()}))
    require(len(rows)==52 and sum(x['n']for x in rows)==613080)
    for n,v in doc['totals'].items():
        require(steps(rows,n)==v['steps'] and total(rows,n,'halo')==v['halo'])
        for k in KEYS:require(abs(stat(rows,n,k)-v['means'][k])<1e-12)
    require([sum(x[k]for x in rows)for k in ('better','same','worse')]==[1320160,1468054,277186])
    require([sum(x['loss'][k]for x in rows)for k in ('pixel','patch','frame')]==[52,52,40])
    return doc,rows

def export(rows):
    buf=io.StringIO()
    writer=csv.writer(buf,delimiter=';',lineterminator='\r\n')
    writer.writerow(['Grup','Ağ','Koşul','Merkez','Geçiş','İz V3','İz Pinion','Dalga V3','Dalga Pinion',
        'Renk RMS V3','Renk RMS Pinion','Daha iyi','Eşit','Daha kötü','Yeni renk adımı','Taşma işareti',
        'Pinion en yüksek adım kod²','V3 aynı yerde kod²','Kayıp piksel','Kayıp 5×5','Kayıp kare'])
    for x in rows:
        writer.writerow([x['group'],*x['tag'].split('/',1),x['n'],5*x['n'],
            *[str(x['values'][n]['means'][k]).replace('.',',')for k in KEYS for n in ('V3','pinion')],
            x['better'],x['same'],x['worse'],x['values']['pinion']['steps'],x['values']['pinion']['halo'],
            x['peak'],x['here'],*['Var'if x['loss'][k]else 'Yok'for k in ('pixel','patch','frame')]])
    return buf.getvalue()

def table(labels,rows):
    h=''.join('<th scope="col">'+escape(v)+'</th>'for v in labels)
    body=''
    for r in rows:
        require(len(r)==len(labels))
        body+='<tr><th scope="row">'+escape(r[0])+'</th>'+''.join('<td>'+escape(v)+'</td>'for v in r[1:])+'</tr>'
    return '<div class="scroll"><table><thead><tr>'+h+'</tr></thead><tbody>'+body+'</tbody></table></div>'

STYLE="""
*{box-sizing:border-box}body{margin:0;color:#132e38;background:#f3f4ef;font:16px/1.52 system-ui,Arial,sans-serif}main{max-width:1100px;margin:auto;padding:32px 4% 60px}header{padding:30px 5% 34px;background:#102f3c;color:#f5f8fa;border-radius:14px}small,b{font-weight:700}header small{letter-spacing:.1em;color:#90dfcd}h1{font-size:clamp(26px,4vw,45px);letter-spacing:-.035em;line-height:1.1;margin:20px 0}h2{margin:36px 0 8px;letter-spacing:-.03em;line-height:1.25}p{max-width:85ch;margin:8px 0 16px}header p{color:#e3f0f1}section{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}article{border-top:1px solid #56747c;padding-top:14px}article b{display:block;font-size:clamp(22px,3vw,35px);line-height:1.25;color:#91e1c9}article small{font-weight:400;color:#c0d9de}article div{height:6px;margin:10px 0;background:#49636d;border-radius:4px}i{display:block;background:#91e1c9;border-radius:4px;height:100%}.scroll{overflow-x:auto;margin:14px 0;border-radius:8px;background:white}table{font-size:14px;white-space:nowrap;width:100%;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}td,th{padding:11px;border-bottom:1px solid #d6e0df}th:first-child{text-align:left}thead{background:#deebe7}tbody tr:hover{background:#eaf8f3}aside{margin:20px 0;padding:18px;border-left:4px solid #bd561d;background:#ffede2}summary{font-weight:700;cursor:pointer;padding:10px 0}details{border-bottom:1px solid #bacdc9}a{color:#05605c}footer{margin-top:22px;color:#375962;font-size:14px}.dist{display:flex;overflow:hidden;min-height:18px;border-radius:6px;margin:17px 0 8px}.dist span{display:block}.key{font-size:14px;display:flex;gap:18px;flex-wrap:wrap}.key b{margin-right:5px}.note{color:#425e66;font-size:14px}@media(max-width:630px){main{padding:16px 4%}section{grid-template-columns:1fr}article{padding-top:8px}.key{gap:5px 14px}}@media print{.scroll{overflow:visible}table{font-size:10px}td,th{padding:5px}h2,summary{break-after:avoid}table,header,aside{break-inside:avoid}body{background:white}details{display:none}}
"""

def render(doc,rows):
    labels=['İz hatası','Dalgalanma','Renk hatası']
    bars=''
    for k,label in zip(KEYS,labels,strict=True):
        a,b=[stat(rows,n,k)for n in ('V3','pinion')]
        drop=rate(a,b)
        bars+=f'<article>{label}<b>{pct(drop)}</b><div><i style="width:{drop:.5f}%"></i></div><small>{num(a,4)} → {num(b,4)}</small></article>'
    distribution=leg=''
    for k,label,c in [('better','Daha iyi','#087662'),('same','Eşit','#617987'),('worse','Daha kötü','#ae420f')]:
        n=sum(x[k]for x in rows)
        share=100*n/(5*sum(x['n']for x in rows))
        distribution+=f'<span style="width:{share:.6f}%;background:{c}"></span>'
        leg+=f'<span><b style="color:{c}">{label} {pct(share)}</b>{num(n)}</span>'
    def line(label,sub):
        n,a,b,c,j,h,v=summarize(sub)
        return [label,num(n),pct(a),pct(b),pct(c),num(j),num(h),pct(100*v/(n*5))]
    head=['Grup','Merkez','İz ↓','Dalga ↓','Renk ↓','Sıçrama','Taşma','Kayıp payı']
    blocks=[(g,[r for r in rows if r['group']==g])for g in GROUPS]
    summary=table(head,[line(g,a)for g,a in blocks]+[line('Toplam',rows)])
    details=''
    for g,a in blocks:
        content=table(['Ağ / sahne',*head[1:]],[line(r['tag'],[r])for r in a])
        details+=f'<details><summary>{g} · {len(a)} koşul</summary>{content}</details>'
    trials=table(['Aday','İz ↓','Dalga ↓','Renk ↓','Kayıp koşul','Sıçrama','Taşma'],
        [[n.capitalize(),*[pct(rate(stat(rows,'V3',k),stat(rows,n,k)),3)for k in KEYS],
        num(len(doc['totals'][n]['loss'])),num(steps(rows,n)),num(total(rows,n,'halo'))]for n in NAMES[1:]])
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sade V4 · Pinion · 31. tur</title><style>{STYLE}</style>
<main><header><small>SADE V4 &nbsp; / &nbsp; 31. TUR &nbsp; / &nbsp; GÜÇ 3,00</small>
<h1>Pinion gölgedeki ani kırmızı sapmayı azalttı</h1>
<p>V3'e göre 52 koşulun her birinde üç ortalama hata da düştü. Aşağıdaki değerler 613.080 merkezi kapsıyor. Küçük değer daha iyi.</p><section>{bars}</section></header>
<aside><b>Karar · V3 kullanımda kalıyor.</b> V3'ün rengi sabitken Pinion'da 17.346 renk sıçraması ve ayrı ölçümde 5.723 taşma işareti var. Fiziksel RX 9070 XT ve gerçek NVIDIA kıyası tamamlanmadı.</aside>
<h2>3.065.400 geçişte hareket hatası</h2>
<p>Her açılan noktada altı kare izlendi. Her iki kare arasındaki hatanın değişimi aynı konumda V3 ile karşılaştırıldı.</p><div class="dist" aria-hidden="true">{distribution}</div><div class="key">{leg}</div>
<p>52 koşulun tamamında en az bir piksel ve bir 5×5 bölge, 40 koşulda ise en az bir kare ortalaması V3'ten kötü.</p>
<h2>Bir pikseldeki kazanç ne kadar yayıldı?</h2>
<p>Shuttle'ın gölgede en kötü olduğu noktada, 7. kareden 8. kareye geçerken hata 1.522'den 2 kod² değerine indi. Pinion yalnız 15 merkez ve yaş çiftinde farklı çıktı verdi. Etkilenen 16 geçişte de hata azaldı. Yeni renk adımı sayısı Shuttle ile aynı.</p>
{table(['Aynı konum','Kare','V3','Pinion'],[['Eski gölge tepesi · 229,146','8','33','2'],['Yeni gölge tepesi · 232,132','7','8','328'],['Soğuk saçak · 200,117','6','30','1.445'],['Parlama · 209,133','14','2.225','129']])}
<p class="note">Tablo aynı konumdaki adım enerjisini kod² cinsinden gösterir. Son satır V3'ün en yüksek hatasının olduğu konumdur.</p>
<h2>Hangi koşulda ne kadar değişti?</h2>
<p>Oklar V3'e göre ortalama hata azalmasını gösterir. Kayıp payı, Pinion'un hareket hatasının daha yüksek olduğu geçişlerin oranıdır. Grup satırlarını açarak her koşulu inceleyebilirsin.</p>{summary}{details}
<h2>Aynı veriyle karşılaştırılan adaylar</h2>{trials}
<p>En az bir ortalama V3'ten kötü olduğunda koşul kayıp sayıldı. Pinion ve Spindle seçim ölçülerinde eşit kaldı. Önceden belirlenen sıra Pinion'a öncelik verdi.</p>
<footer><b>Kapsam</b> · 6.528 yeni yazılımsal Vulkan karesi, iki sentetik ağ, 52 geliştirme koşulu. Drift bu hesapta yok. İz ölçüsü olaylı görüntü ile örtücüsüz eşi arasındaki ortalama mutlak hata. Dalga ve renk, merkez sayısıyla ağırlıklı kare ortalamasının karekökü. Sıçrama, V3'te R−G ve B−G aynı kalırken adayın en az birinde bir kodu aşması. Taşma bir risk işaretidir. FPS, mikro takılma, gecikme ve uzun oyun kararlılığı ölçülmedi.<p><a href="{LINK}/PINION31.md">Teknik rapor</a> · <a href="{LINK}/evidence/pinion31_review.json">Ölçümler</a> · <a href="{LINK}/SELECT31.md">Seçim yöntemi</a></p></footer></main></html>"""

if __name__=='__main__':
    doc,rows=load()
    root=Path(sys.argv[1])
    for ext,txt in [('html',render(doc,rows)),('csv','\ufeff'+export(rows))]:
        path=root/(TITLE+'.'+ext)
        data=txt.encode()
        if path.exists():require(path.read_bytes()==data)
        else:
            with path.open('xb') as f:f.write(data)
        print(path,sha(path))
