"""Check candidate identity, stress reruns and shader paths using the published CSV records."""
from stats import read, V, value, audit, write, table, checks, impact
from pathlib import Path
import sys

def extra():
    out='# Hareket verisinin etkisi\n\nİlk iki kare aynı görüntüye gelen iki geçmişte izleniyor. Tespit tabloları 3–9 karelerinin piksel toplamlarını kullanıyor. Doğru payı, işaretlerin kaçının açılmış yüzey olduğu. Yakalama, gerçek açılmaların ne kadarının bulunduğu. Yanlış alarm, hiç açılmayan veya o anda açılmayan piksellerin yanlış işaretlenme oranı. Yüzdeler 0–100 aralığında.\n\n'
    for f,title in [('test_motion','60–67 ana sınav'),('confirm_motion','80–87 ek hareket sınavı')]:
        data=read(V/(f+'.csv'))
        lines=[]
        for r in data:
            if r['scene']!='all':continue
            rset=[z for z in data if z['scene']!='all' and all(z[q]==r[q] for q in ('kind','motion','method'))]
            assert len(rset)==8
            for key in ('true','tp','fp','light_fp','lights','pixels'):assert sum(int(z[key]) for z in rset)==int(r[key])
            if r['kind']=='obj':
                lines.append([r['method'],r['motion']]+[float(r[n])*100 for n in ['precision','recall','fpr']]+[r['fp'],r['light_fp']])
        out+='## '+title+'\n\n'+table(['Yöntem','Hareket','Doğru %','Yakalama %','Yanlış alarm %','Yanlış piksel','Işık hatası'],lines)
    out+='Exact ideal, noise ±0,75 piksel, half yarım çözünürlüklü hareketi gösterir. V2 sabit Komşu 2, Recover ayrı renk destekli onarım. Recover geliştirmesinde 60–67 kullanıldı. Bağımsız hareket sonucu için 80–87 esas alınır.\n\n'
    a,b=read(V/'stress.csv'),read(V/'recover.csv')
    assert [r for r in a if r['method']=='Sade']==[r for r in b if r['method']=='Sade']
    d=a+[r for r in b if r['method']=='Recover']
    assert len(d)==44
    out+='## Hatalı hareket shader ve ağa verildiğinde\n\n'
    for k in [60,61,64,65]:
        sub=[v for v in d if int(v['scene'])==k]
        lines=[]
        for m in ('Sade','Komsu','Motion','V2','Recover','Extra'):
            lines.append([m]+[value(sub,m,q)for q in ['dir_early','inv_early','strength_early','err','edge']]+[sum(int(z['empty_changed']) for z in sub if z['method']==m) if m!='Extra' else '—'])
        out+='### '+str(k)+(' gürültü' if k<62 else ' yarım çözünürlük')+'\n\n'+table(['Yöntem','Eski renk %','Ters %','Şiddet','Tam kare','Kenar','Nesnesiz değişen'],lines)
    out+='Nesnesiz değişen sütununda Sade çıktısına göre iki sıranın yedi ölçüm karesindeki toplam değişmiş piksel sayısı var. Motion yalnız hareket tespitini değiştirir. Recover ve V2 aynı ekran düzeltmesiyle farklı konum işaretleri kullanır. Bozuk giriş iki yöntemde de ağdan önce düzeltilmez.\n\n'
    test=read(V/'test.csv')
    out+='## Sahne etkisi\n\n'
    items=[]
    for omit in [(),*( (j,) for j in range(60,68)),(62,66)]:
        rows=[z for z in test if int(z['scene'])not in omit]
        items.append(['+'.join(map(str,omit)) or 'Yok']+[impact(rows,'V2',q) for q in ['dir_early','strength_early','err','chroma','flick','edge']])
    out+=table(['Çıkarılan','Eski renk','Şiddet','Tam kare','Renk','Oynama','Kenar'],items)
    out+='Değerler Komşu 2 için Sade’ye göre yüzde değişim. İlk iki sütun 1–2. kareleri kapsar. Negatif değer iyileşmedir. İki doygun sahneyi dışarıda bırakmak sonradan yapılmış duyarlılık incelemesidir. Ana sınavın puanları değişmemiştir.\n'
    return out
def main():
    assert write()==(V/'TABLOLAR.md').read_text()
    dev=read(V/'dev.csv')
    for old in ('veri/dev.csv','veri/fast.csv'):
        if Path(old).exists():continue
        raise RuntimeError('Run from isik-ayrimi root')
    parity=read(V/'vk/full.csv')
    assert len(parity)==72
    assert len(set((r['scene'],r['mode_motion'],r['phase']) for r in parity))==72
    assert all(int(z['prior_errors'])==0 and int(z['over_tolerance'])==0 for z in parity)
    print('Final RGB values and mismatches',sum(int(z['rgb_scalars']) for z in parity),sum(int(z['different'])for z in parity))
    result=extra()
    if '--verify' in sys.argv:assert (V/'HAREKET.md').read_text()==result
    else:(V/'HAREKET.md').write_text(result)
    print('All checks passed, protocol decision',checks(read(V/'test.csv')))
if __name__=='__main__':main()
