"""Spar vs V3. All percentages refer to measured errors and use V3 as denominator."""
import csv
from html import escape
from pathlib import Path
from io import StringIO
import sys
from math import isclose
from summary import read,sha,D
from durum35 import KEYS, weighted, number, check_suite, require

PINS={
'mast35brake':'4c3004850f922e702187087d01dcce0fa856d4dea7a31c393ff2afcca6193ca9',
'spar36_review':'16a34dfcfd73d214ede29d45cc0b6cea91b01246a734e661d72fd07849e8e106',
'spar36_44':'a7aedcb434ed4984ed5b4cc3d35c2ee453be199e0a02d535447dad38923dd18d',
'drift36a_review':'c2f8d96f1ca1cf25e15e581bb2b75ce166061b843ab5a11b85e3f5e0ec23ddc3',
'spar36cost':'6783907f00a090ea00b9291d955e5151125aa2e788544dd14a92858927218d25',
'harbor35a_score':'14cc6dae313e038a85ad481d765cff3e394ffd2d2c40800b51505420f147df31',
'harbor36a_score':'13d7fbaf8b7388cf958c30bc784db90c7a5d2982d53234ea1b7bc5701648f67e'}
SCENES=(('Düz duvar','orchard/','/flat/'),('Koyu dokulu yüzey','orchard/','/dark/walk'),
        ('Ani aydınlanma','orchard/','/dark/rise'),('İki katmanlı geometri','plates/',''),
        ('Yakın renkli kenarlar','fringe/',''),('Parlama','light/','/flare/'),
        ('Gölge','light/','/shadow/'),('Fren ve geri dönüş','harbor/',''))
MODES=(('Doğru hareket vektörü','exact'),('Ön plandan taşan vektör','spill'),('Eksik hareket vektörü','missing'))
def delta(a,b):
    return (b/a-1)*100

def line(label,rows,dr=False):
    require(rows and all(r['n']>0 for r in rows),label)
    a,b=[weighted(rows,m) for m in ('V3','spar')]
    def count(k):
        values=[r['values']['spar'] for r in rows]
        return sum(v['new'][k] if dr else v['steps' if k=='scene_colour' else k] for v in values)
    return [label,len(rows),sum(r['n'] for r in rows),*[z for k in KEYS for z in (a[k],b[k],delta(a[k],b[k]))],
            count('scene_colour'),count('halo')]
def collect():
    for name,pin in PINS.items():require(sha(D/'evidence'/(name+'.json'))==pin,name)
    q=read('spar36_review')
    main=check_suite(q,read('spar36_44'),('spar','yard','jib'))
    dr=read('drift36a_review')
    require(dr['purpose']=='development' and dr['strength']==3 and dr['traces_verified'],'Drift')
    sets=[('Ana test',main,q['totals'],False),('Ani duruş',dr['records'],dr['overall']['methods'],True)]
    rows,all_cases=[],[]
    for name,data,total,flag in sets:
        group=line(name,list(data.values()),flag)
        for i,m in enumerate(('V3','spar')):
            require(all(isclose(group[3+3*j+i],total[m]['means'][k],abs_tol=1e-13) for j,k in enumerate(KEYS)),m)
        require(all(r['values']['spar']['means'][k]<=r['values']['V3']['means'][k]
                    for r in data.values() for k in KEYS),'Koşul ortalamaları')
        parts=([(t,[r for tag,r in data.items() if '/'+s+'/' in tag]) for t,s in MODES] if flag else
               [(t,[r for tag,r in data.items() if tag.startswith(p) and s in tag]) for t,p,s in SCENES])
        sub=[line(t,z,flag) for t,z in parts]
        require(all(sum(x[i] for x in sub)==group[i] for i in (1,2,-1,-2)),'alt gruplar')
        rows.append([group,*sub])
        all_cases.extend([line(name+' · '+tag,[r],flag) for tag,r in data.items()])
    past,now=[read('harbor'+v+'a_score')['records'] for v in ('35','36')]
    require(len(past)==len(now)==8 and all(r['sha']['mast']==now[t]['sha']['spar'] and
            r['sha']['V3']==now[t]['sha']['V3'] for t,r in past.items()),'Fren örneklerinin eşliği')
    brake=read('mast35brake')['totals']['all']
    cost=read('spar36cost')['records']
    counts=[cost[m]['modes']['perf']['counts'] for m in ('v3','spar')]
    require(all(c['image_reads']==674 and c['image_writes']==131 and c['barriers']==15 for c in counts),'erişim')
    return rows,all_cases,brake,[c['math'] for c in counts],q['against_mast']['spar']

def report():
    sets,cases,brake,counts,local=collect()
    buf=StringIO()
    writer=csv.writer(buf,delimiter=';')
    writer.writerow(['Ölçüm','Koşul','Merkez']+[f'{k} {v}' for k in ('İz MAE','Dalgalanma RMS','Karşıt renk RMS')
                     for v in ('V3','Spar','değişim (%)')]+['Yeni renk sıçraması','Yeni taşma işareti'])
    for r in sets[0]+sets[1]+cases:writer.writerow([str(x).replace('.',',') if isinstance(x,float) else x for x in r])
    def table(data):
        def row(r):
            return '<tr><th>'+escape(r[0])+'</th>'+''.join('<td>'+number(r[i])+'</td>' for i in (1,))+''.join(
              '<td class="good">−%'+number(-r[i],2)+'</td>' for i in (5,8,11))+''.join(
              '<td>'+number(r[i])+'</td>' for i in (-2,-1))+'</tr>'
        return '<div><table><thead><tr><th>Sahne</th><th>Koşul</th><th>İz</th><th>Dalgalanma</th><th>Renk hatası</th><th>Sıçrama</th><th>Taşma</th></tr></thead><tbody>'+''.join(row(r) for r in data)+'</tbody></table></div>'
    def energy(key):
        x=brake[key]
        a,b=x['V3']['energy'],x['mast']['energy']
        return f'{number(a)} → {number(b)} ({"+" if b>a else "−"}%{number(abs(delta(a,b)),2)})'
    dark=brake['dark_same']['mast']
    total=sets[0][0]
    steps=total[2]*5
    page=f"""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sade V4 Spar ve V3 • 3,00 ölçümleri</title><style>
*{{box-sizing:border-box}}body{{margin:0 auto;max-width:1040px;padding:3vw 4vw;color:#142e39;background:#fff;font:16px/1.53 system-ui,sans-serif}}h1,h2{{line-height:1.18;letter-spacing:-.025em}}h1{{font-size:clamp(28px,4vw,46px);margin:10px 0 20px}}h2{{font-size:22px;margin:30px 0 8px}}header{{border-top:6px solid #117668;padding-top:18px}}small{{color:#415f6a;letter-spacing:.06em}}aside{{padding:12px 18px;border-left:4px solid #b35323;background:#fff4ea}}div{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}}td,th{{padding:9px 8px;white-space:nowrap;text-align:right;border-bottom:1px solid #dae3e7}}th:first-child{{text-align:left}}thead{{background:#143849;color:white}}tbody tr:first-child{{font-weight:700;background:#e8f5f2}}.good{{color:#076050}}footer{{border-top:1px solid #aebfc7;font-size:14px;margin-top:25px;color:#435966}}li{{margin:8px 0}}@media print{{body{{padding:0;font-size:12px}}h1{{font-size:25px}}h2{{font-size:17px;margin:17px 0 6px}}table{{font-size:11px}}td,th{{padding:4px}}section,aside{{break-inside:avoid}}}}</style>
<header><small>LEMMYLEVNİ · SADE V4 SPAR / V3 · GÜÇ 3,00</small>
<h1>Hareket izi azaldı. Koyu yüzeyde fren hâlâ sorunlu.</h1></header>
<p>İki geliştirme testinde de aynı Spar programı kullanıldı. 52 ana koşulda iz hatası ortalama %71,10 azaldı. Kameranın aniden durduğu 12 koşulda düşüş %72,65 oldu. Her koşulda üç hata ortalaması da V3 düzeyinde veya altında.</p>
<aside><strong>Kullanım kararı · V3’te kal.</strong> Bazı kenarlarda ve kamera freninde yerel kayıplar var. Spar henüz kararlı test paketi aşamasına gelmedi.</aside>
<section><h2>Hangi sahnede ne değişti?</h2>
<p>Yüzdeler V3’e göre hata değişimini gösterir. Eksi değer iyileşmedir. Son iki sütun V3’e kıyasla görülen yeni olayların sayısıdır. Aynı olay iki sütunda da sayılabilir.</p>
{table(sets[0])}</section><section><h2>Ayrı kamera testi · Ani duruş</h2>{table(sets[1])}
<p>Hareket yönü bilgisi bozulduğunda da ortalama kazanç sürüyor. Yine de V3’ün rengi sabit tuttuğu geçişlerde 4.783 yeni sıçrama var.</p></section>
<section><h2>Ortalamaların gizlediği kayıplar</h2><ul>
<li>Tüm fren adımlarında hareket hata enerjisi {energy('braking')}. Koyu ve giriş rengi değişmeyen {number(dark['n'])} adımda sonuç tersine dönüyor. <b>{energy('dark_same')}</b>. Burada ölçülen kareli hata toplamı, tablodaki dalgalanma RMS değerinden farklıdır.</li>
<li>Koyu fren bölümünde V3’ün rengi sabit kaldığı {number(dark['scene_stable'])} geçişin {number(dark['scene_jump'])} tanesinde Spar bir kodu aşan renk adımı üretti. Bu alt küme ana testin içinde.</li>
<li>Ana testte {number(steps)} geçişin {number(local['better'])} tanesinde daha düşük, {number(local['worse'])} tanesinde daha yüksek hareket hatası var. Kalan {number(steps-local['better']-local['worse'])} geçiş eşit. En sert renkli kenar örneğinde aynı pikselin enerjisi V3’te 10, Spar’da 1.337 kod².</li></ul></section>
<h2>Performans ve doğrulama</h2><p>Derlenmiş programdaki aritmetik komut sayısı {number(counts[0])} → {number(counts[1])} (+%{number(delta(*counts),2)}). Görüntü okuma, yazma ve bariyer sayıları 674, 131 ve 15 olarak kaldı. FPS, düşük yüzdelikler, gecikme, takılma ve uzun oyun kararlılığı için RX 9070 XT ölçümü gerekiyor.</p>
<p>Bu adayda gerçek NVIDIA görüntüsüne yakınlık, materyal, derinlik, saç ve bitki ayrıntısı henüz doğrulanmadı. Güç 2,00 ve 1,00 için bu yüzdeler kullanılamaz.</p>
<footer><p>Yazılımsal Vulkan · İki vekil ağ · Ana test 613.080, ani duruş 196.824 merkez. Her merkezde altı kare ve beş geçiş. Aynı sahnenin örtücülü ve temiz çıktıları karşılaştırıldı. İz ortalama mutlak farkı, dalgalanma ardışık farkların RMS değerini, renk hatası ise karşıt renk farkının RMS değerini gösterir. Taşma işareti görünür hale için bir uyarıdır. Yüzdeler genel görüntü kalitesi puanı değildir.</p>
<p>Kaynak kayıtları · spar36_review, drift36a_review, spar36cost ve mast35brake. Fren sonuçlarında Mast ve Spar’ın sekiz eşli çıktısı bayt düzeyinde aynı. CSV dosyasında her koşulun iki ham ölçümü ve değişim oranı yer alır.</p></footer></html>"""
    return page,buf.getvalue()
if __name__=='__main__':
    page,rows=report()
    for ext,body in [('html',page),('csv','\ufeff'+rows)]:
        p=Path(sys.argv[1])/('Sade-V4-Durum-36.'+ext)
        if p.exists():require(p.read_bytes()==body.encode(),p.name)
        else:p.write_bytes(body.encode())
        print(p,sha(p))
