"""Write the CPU comparison and include complete software replays only."""
from decision import *
from verify import D,E,groups
from pathlib import Path
def fmt(x):
    return str(x) if isinstance(x,int) else f'{x:.5f}'.replace('.',',')
def table(labels,items):
    def line(row):return '| '+' | '.join(row)+' |'
    return '\n'.join([line(['Yöntem',*labels]),line(['---']+['---:']*len(labels))]+[line([m]+list(map(fmt,nums)))for m,nums in items])
def row(m,i):
    x=tiles()
    v=get('unseen')['normal']
    y,w=[v['fp16_rgb8/'+p]for p in ('hue','empty')]
    return [wire(i)['new'],wire(i,stim='empty')['new'],y['new_over1'][i],w['new_over1'][i],
            int(y['peak_new'][i]),y['step_worse'][i],sum(get('return_'+s)['mean']['new2'][i]*40 for s in ('before','after'))]
def static(m,i):
    t=tiles()
    return [scalar(t,m,k)for k in ('N3','dark','color','horizontal')]+[sum(x[m]['worse']for x in t),get('continuous')['mean']['brake'][i]]
def output():
    content=['# Sade V4 · İzlek','**Karar V3’te kalmak.** Karşılaştırma noktası Eksen/Shield. V4 araştırma shader’ı yalnız 3.00 görüntüsüne uygulandı. V3 çıktılarına erişmiyor. Gerçek RX 9070 XT ve oyun ölçümleri yok.',
        '## İnce çizgide yerel renk sıçraması',
        'Renk, aynı parlaklıktaki iki farklı çizginin farkı. Boş, her birinin çizgisiz yüzeye göre farkı. V3 ve adayların aynı karelerine bakılır. Yeni olay için V3 iki renk ekseninde de sabitken adayda bir kod aşılmalı. Sayılar FP16 depolama ve RGB8 yuvarlaması sonrasında. Bilinen renk ve boş testleri 18.432 ve 36.864 geçiş, ayrılan set 221.184 ve 442.368 geçiş içeriyor. Tepe ve kötü koşul sütunları yeni renk çiftlerine ait. Dönüş ayrı bir deneyde beş sahnenin iki farklı fotoğrafında 320 kez aynı kamera konumuna dönüş sırasında V3 sabitken oluşan en az iki kodluk RGB değişimlerini sayar.',
        table(['Eski renk','Eski boş','Yeni renk','Yeni boş','Tepe','Kötü / 2.304','Dönüş / 251.702'],[(m,[*r[:-1],int(round(r[-1]))])for i,m in enumerate(names)for r in [row(m,i)]]),
        'Tether, Elastic ve Orbit eski çizgi sınavında iki sayıyı da sıfırladı. Yeni zeminlerde üçü de hata üretti. [Aşama testi](stage.md) ve [yeni örneklerin ayrımı](unseen.md) sorunun nerede oluştuğunu gösteriyor.',
        '## Sabit NVIDIA örneği ve uzun CPU benzetimi',
        'Dokuz JPEG, tek bir The Witcher 3 sahnesinde üç stil ve üç geçişi gösteriyor. İlk 96 bölge katsayı hesabı için ayrıldı. Tabloda kalan 288 bölge var. N3 üçüncü geçişe RGB uzaklığıdır. Koyu, renk ve yatay fark aynı örneğin koyu bölgelerdeki ölçümleridir. Fren sütunu ayrı dört adet 4.096 adımlık akıştan gelir. Bu ölçülerde küçük değer daha iyi.',
        table(['N3','Koyu','Koyu renk','Yatay fark','Kötü / 288','Fren'],[(m,static(m,i))for i,m in enumerate(names)]),
        'Photo, sabit N3 ortalamasında ve uzun akışın frenleme bölümünde V3’ü geçti. Tekil renk sıçramaları arttı. İnce çizgide iyi sonuç veren Tether ise hem frenlemede hem koyu renk hatasında kaybetti. Kriterler tek aday üzerinde birlikte uygulanmalı.',
        '## Yazılımsal Vulkan',
        '384 × 216 çözünürlükte iki vekil ağ. Her tam grupta kontroller dahil 16.512 kare. Aynı sahneler tekrarlandı. 1.00 ve 2.00 için örneklenmiş görüntü ve girdi kilitleri korunmalı. Tüm sütunlarda küçük değer daha iyi. Kötü sayısı, düz koyu yüzeyde dalgalanmanın V3’ü aştığı koşulları gösterir.']
    import replay
    done=[g for g in groups if all((E/(g+'-'+n+'.txt')).exists()for n in replay.codec.nets)]
    z=replay.results.report(done)
    spec=[('dark','trail'),('dark','fluct'),('hue','trail'),('hue','fluct'),('dark_walk','first6'),('dark_walk','temporal'),('light18','first6')]
    content+=['İki kaydı da doğrulanan gruplar '+', '.join(done)+'.',
              table(['Düz iz','Düz değişim','Renkli iz','Renkli değişim','Doku iz','Doku değişim','Işık','Kötü / 8'],[(m,[z[key][m][k]['avg']for key,k in spec]+[z['dark'][m]['fluct']['V3']['worse']])for m in z['dark']]),
              'Orbit ile Sail arasında tek fark koyu bölgede uygulanan ortak renk katsayısı. Katsayı çıkarılınca düz iz iyileşti. Sekiz koşulun altısında V3’ten yüksek olan dalgalanma devam etti. Doku değişimi de iki koşulda yükseldi. Sonuçlar, izi ve dalgalanmayı ayrı değerlendirme gereğini gösteriyor.',
              '## Devam',
              'Dört uzak komşunun ortalaması, tek bir güçlü değişimi de geniş bir alan değişimi gibi gösterebilir. Sıradaki deneyde aynı beş ölçümün kareler ortalaması ile ortalamanın karesini karşılaştır. Sabit ortalama altında bir noktaya yoğunlaşan değişimi dört noktaya yayılan değişimden ayır. Aynı renk ve ayrıntı sınırlarını koru. Önceden görülen örnekler yanında yeni bir kontrol ayır.',
              '[Tekrar komutları](HOW.md) · [Donanım denetimi](donanim/KARSILASTIRMA.md) · [Dönüş testi](RETURN.md)']
    (D/'README.md').write_text('\n\n'.join(content)+'\n')
if __name__=='__main__':output()
