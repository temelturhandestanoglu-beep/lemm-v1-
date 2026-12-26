"""Generate prose and tables for the fixed series once all checks have passed."""
from tables import *
def report():
    a=list(lead().values())
    focus='V3 glide direct flatcap reserve prism shield'.split()
    v=[md(t,focus) for t in a]
    v[2]=md(a[2],'V3 glide equal reserve lightequal lightreserve prism shield'.split())
    v[4]=md(a[4],'V3 glide onlya onlyx neither direct flatcap reserve shield'.split())
    tone=get('terrain')['groups']
    assert [tone[f'{k}/2']['fp16_rgb8']['empty']['new_over1'][-1]for k in (0,8,16,32)]==[0,0,10,1018]
    assert wire(20)['new']==196 and wire(1)['new']==880
    assert all(r['fp16_rgb8']['hue']['step'][20]<r['fp16_rgb8']['hue']['step'][0]-1e-10
        for s in suites for k,r in get(s)['cases'].items()if k.startswith('normal/'))
    assert higher(tiles(),'shield','color')==5 and higher(tiles(),'direct','horizontal')==9
    s=get('scores')
    def g(t,k):return s[t]['shield'][k]
    def val(t,k):return num(g(t,k)['avg'])
    def worse(t,k):
        n=g(t,k)
        return str(n['V3']['worse'])+'/'+str(n['n'])
    assert all(screen().values())
    return f"""# Sade V4 · Eksen

**Kullanımda V3 kalıyor.** Shield, ince çizgi testinde 192 koşulun tamamında ortalama renk değişimini V3’ün altına indirdi. Buna rağmen tekil renk sıçramaları ve koyu renk hataları kaldı. Araştırma 3.00 üzerinde yapıldı. V3 yalnız karşılaştırmada kullanıldı.

## Birbirinden farklı iki hata

**Çizgi geçerken** en büyük etki komşunun güncel renginden geliyor. **Çizgi çekildikten sonra** yalıtılmış merkezdeki kalıntı komşunun ilk geçiş katkısıyla taşınıyor. İlk boş kare A aşamasına denk geldiğinde iki kare, B aşamasına denk geldiğinde bir kare sürdü. Bu süre yalnız iki vekil modelle yapılan kontrollü CPU deneyine ait.

Dört komşu ortalamasını aynı karenin boş duvarından sırayla aldık. N ilk aşama düzeltmesinin, M giriş renginin komşu ortalamasıdır. Yalnız N değişirken dikey adım 0,5148, yalnız M değişirken 1,0469, ikisi değişirken 1,1499 kod oldu. Etkiler birbirine bağlı. İki RMS değeri toplanamaz.

## Hareketli çizgide 192 koşul

İnce çizgi gözlenen pikselin üzerinden geçmiyor. Aynı parlaklıktaki iki çizginin renkleri farklı. Normal akışta ara görüntü ve geçmiş doğal tepki veriyor. Yalıtılmış ölçümde çizginin yolu dışındaki girdiler boş duvardaki değerlerinde tutuluyor.

Ölçü, R−G ve B−G renk farklarının kareler arasındaki değişiminin RMS değeridir. Önce her koşulun RMS değeri alınır, sonra bunların ortalaması hesaplanır. Birim 8 bit renk kodu. Daha düşük değer daha az değişim demek. Dikeyde 32, yatayda 128, çaprazda 32 normal koşul var. Aynı koşullar yalıtılmış akışta tekrarlandı.

{v[0]}

**Tekil adımlar** çok sayıda düşük hatalı geçişin arasında kaybolabiliyor. V3’ün iki renk ekseninde de sabit kaldığı bir anda adayın eksenlerden en az birinde bir kodu aşması yeni adım sayılıyor. Renk deneyinin toplam 18.432 geçişi var. İki çizgi rengini ayrı ayrı çizgisiz yüzeyle karşılaştıran boş yüzey deneyinde 36.864 geçiş var. Bir kod sınırı, gözle algılama eşiği olarak yorumlanamaz.

{v[1]}

Glide’dan Shield’a yeni adım sayısı 880’den 196’ya indi. Dikeyde 62, yatayda 98, çaprazda 36 kaldı. Çizgisiz yüzey karşılaştırmasında 824’ten 260’a indi. Yalıtılmış ölçümlerin ikisinde de Shield sıfır verdi. İnce çizginin ağın önceki aşamalarını etkilediği normal akışta risk sürüyor.

## Parlak bölgede gözden kaçan renk yolu

Koyu merkezde komşu renk katkısını kaldırmak yeterli görünüyordu. Merkez parlaklığını 12’den 230 koda çıkarınca 28 kod eşiğinin üzerinde kenar koruması da komşunun rengine tepki verdi. Önceki katsayı, en büyük RGB kanal farkını kullanıyordu.

- LightEqual ve LightReserve aynı kontrolü ortalama parlaklık farkına taşıdı.
- Prism koyu, az doygun merkezlerde düzeltmenin renk bileşenini sınırlandırdı.
- Shield, Prism ile aynı renk kuralını korudu. Dört komşunun merkezle mutlak parlaklık farklarından ikinci en küçüğünü kullandı. İki komşu merkezle eşleştiğinde kalan ikisi kenar düzeltmesini değiştiremiyor.

{v[2]}

İlk iki sütun düz paneldeki tüm renk değişimlerini sayar. Son dört sütun, V3’ün sabit kaldığı örneklerde bir kodu aşan yeni renk değişimlerini sayar. Doku sayıları çevredeki parlaklık değişiminin genliğidir. “Düz üç” sütununda komşulardan üçü aynı anda değişir. Diğer üç sütunda iki komşu değişir.

Shield düz duvarda tek veya iki komşu değiştiğinde 14.016 renk takasında ve 28.032 boş yüzey karşılaştırmasında merkezi korudu. Ancak üç komşu etkilenince 62 yeni hata oluştu. Doku genliği 32 koda çıktığında iki komşu için 5.750 sabit örneğin 1.018’inde bir kod aşıldı. Aynı koşulda Prism 370 hata verdi. Bu yüzden iki komşudan destek almak, doku sertleştikçe her durumda avantaj sağlamıyor.

**Ek denetim.** Solo sürümünde son komşu etkisi de kapatıldı. 126.144 yapay karşılaştırmada merkez değişmedi. Sabit görüntüde ayrılan bölgelerin N3 RMS değeri 3,5213 oldu. Bu testte komşulardan bağımsızlık formül gereği sağlanıyor. Önceki aşamaların değişebildiği normal hareket için başarı kanıtı vermiyor. Solo yalnız CPU’da bu iki denetimde kullanıldı.

## NVIDIA referansına yakınlık

[Dokuz sabit JPEG karşılaştırması](https://gitlab.com/mochizuki0323/DLSSNR-AMD/-/tree/e9c63bd1e93a9e92fbd46ebcec8c29b88d7a5432/docs/ngx-verification/310.9.16/renodx-style-stack) tek bir The Witcher 3 sahnesinin üç stilinden ve üç geçişinden geliyor. N3, üçüncü NVIDIA çıktısına RGB uzaklığını gösterir. Birinci ve ikinci aşama girdileri aynı karşılaştırma görsellerinden alındı.

Her stilde 128 bölgenin 32’si katsayı hesabına ayrıldı. Tabloda kalan 288 bölge var. Bu sahne önceki turlarda da görüldü ve aynı konumlar farklı stillerde tekrarlandı. Ayrım yalnızca bu turdaki katsayı hesabı için geçerli. Bağımsız oyun veya hareketli NVIDIA değerlendirmesi yapılmadı.

{v[3]}

Direct ortalama N3 hatasını 4,0588’den 3,4268’e indirdi. Dokuz grubun dokuzunda yatay fark hatası büyüdü. Shield için N3 hatası yaklaşık %13,22 azaldı ama 288 bölgenin 104’ünde yerel hata ve dokuz grubun beşinde koyu renk hatası arttı. Aynı hedefte Glide’ın ortalama N3 hatası Shield’dan daha düşük.

## Vulkan hareket ölçümü

İki vekil düzenleme modeliyle yazılımsal Vulkan üzerinde aynı RenoDX yolu çalıştırıldı. İlk dört yöntemde Glide ışık kuralı sabitken iki komşu terimi ayrı ayrı kapatıldı. OnlyA yalnız ilk aşamanın komşu katkısını, OnlyX yalnız girişin komşu renk katkısını kullanır. Neither iki ayrıntı terimini de kapatır. Ortak kenar kontrolü korunur. Bu müdahale, boş duvar değerlerini kullanan tanı testinden farklıdır.

{v[4]}

Dalgalanma, nesnenin geçtiği ve geçmediği iki akışın arasındaki hatanın kareden kareye ne kadar değiştiğini gösteriyor. Hızlı sönme de bu ölçüyü büyütebildiğinden artış, sönme ve ters yöne geçiş ayrı kaydedildi. Shield için renkli duvarda iz {val('hue','trail')}, değişim {val('hue','fluct')}. Değişim ölçüsünde gerileme sayısı {worse('hue','fluct')}.

**Düz ve renkli yüzeyler farklı davranıyor.** Düz koyu duvarda toplam değişim V3’e göre %34,4 arttı. Hatanın büyüme bileşeni 0,01183’ten 0,02946’ya, sönme bileşeni 0,06263’ten 0,07070’e çıktı. Artışın önemli bölümü hata büyümesinden geliyor. Renk şeritli duvarda ise büyüme 0,05756’dan 0,04730’a düştü. Bu kez toplamı yükselten en büyük bileşen sönme oldu. Hatanın yön değiştirme bileşeni sekiz koşulun altısında yükseldi. Bunlar doğrudan görünür titreme yüzdesi vermiyor.

## Ani ışık ve açılan yüzey

{v[5]}

Shield’da koyu dokunun ilk altı karesindeki iz {val('dark_walk','first6')}, hareket boyunca değişim {val('dark_walk','temporal')}. Işık olaylarından sonraki ilk altı karenin ortalama hatası {val('light18','first6')}. İlk altı karesi aynı iki olayı iki kez saymayan 18 koşulda gerileme sayısı {worse('light18','first6')}. Beş karelik parlamanın ardından üçüncü kare ayrıca incelendi. Koyu dokudaki dört koşulun tamamında iz ve değişim birlikte azaldı. Ortalama azalma izde %22,05, değişimde %1,74. Işık ortalaması %26,17 düştü ancak en büyük gerileme ikinci vekil modelin koyu yüzeydeki beş karelik parlama olayında görüldü.

## Uzun akış ve maliyet

{v[6]}

Yeni açılan yüzeyin 96 CPU koşulunda Shield eski nesnenin rengine doğru kaymada 19, ters yöne taşmada 28 koşulda V3’ten daha kötü ölçüldü. Bunlar farklı hata ölçüleri olduğu için sayılar toplanmadı.

Dört akışın her biri 4.096 zaman adımı içeriyor. Duruş, hareket, frenleme, iki geçişte eski bilginin kalması ve ışık sıçraması ayrı ölçüldü. Hedef, CPU vekilinin aynı kareye art arda uygulanmasından elde edildi. Shield hareket ortalamasında önde olsa da frenlemedeki hata 0,2105’ten 0,2474’e çıktı.

{v[7]}

Bu sayımlar optimize SPIR-V koduna ait. Yeni bir ağ çalıştırması, görüntü okuması, yazması veya bariyer eklenmedi. Değişen matematik ve dallanma maliyetinin oyun içi etkisi bilinmiyor. Fiziksel RX 9070 XT ile FPS, kare süresi ve giriş gecikmesi ölçülmedi.

## Karar ve kapsam

- Beş GitHub Actions çalışmasında 10 yazılımsal Vulkan işi tamamlandı. İş başına 384 × 216 çözünürlükte 8.256 kare, kontrollerle toplam 82.560 kare işlendi. Aynı sahneler tekrarlandı. 20 shader seçeneğine Glide kontrolü dahil. Her biri en az bir gerileme üretti.
- CPU tarafında [beş farklı dış doku](https://github.com/GrimsVerk/nr-runtime-research/tree/4999b78c9c47ab0ee1b6763bf5f4dafdb86fbbc5), kamera, ton geçişi, gürültü ve dört uzun akış denendi. Gerçek oyun videosu kullanılmadı.
- 1.00 ve 2.00 denetimlerinde örneklenen görüntüler ve ağ girdileri korunuyor. 3.00 araştırmasında V3 çıktısı adaya verilmedi. Kontroller karşılaştırma için ayrı hesaplandı.
- **Geçiş yok.** Sonraki araştırmada öncelik, hareketin ilk iki aşamada oluşturduğu renk farkını ölçmek. Görüntü kaybını daha fazla renk bastırarak gizlememek için koyu renk, yatay ayrıntı ve V3 sabitken oluşan yeni adımlar birlikte değerlendirilmeli.

[Katkılar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021353369) · [Merkez](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021617746) · [Doku](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52021908329) · [Renk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52022115266) · [Kenar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52022740814)
"""
if __name__=='__main__':(D/'README.md').write_text(report())
