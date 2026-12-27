# Sade V4 · 2,00 için iki bağımsız kestirim

[Ön kayıt](PLAN.md) · [GLSL](display.glsl) · [Derleyici](two.py) · [İkili kimlikleri](shader.json) · [CPU deneyi](probe.py) · [Ölçüler](probe.json) · [Testler](test_two.py)

**Aralık** yeni açılan koyu yüzeyde eksik geçişi çevredeki güvenilir merkezlerden kestiriyor. Buradaki yapay deneyde ilk görünür karedeki RGB hatası Rota'ya göre 1,330 koddan 0,784 koda indi. Hareket bilgisi tamamen kayıpsa iki yöntem de kalan tek ölçümle iki fazı birbirinden ayıramadı. Ani ışıkta Aralık bazı yerlerde daha fazla renk ve parlaklık adımı üretebilir.

Bu çalışma CPU üzerinde sekiz küçük sayısal deney ve dört SPIR-V dosyasının derleme denetimini kapsar. Gerçek V3 görüntü kıyası, Small veya Silver çalıştırması, donanım performansı ve oyun kalitesi henüz ölçülmedi. Aralık ön kayıtta ilk gerçek kıyas için belirlenmiş araştırma adayıdır.

## Eski yoldan farkı

[Çalıştırıcı](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp) 2,00 değerinde `strength_delta=0` gönderiyor. Eski [V3 gösteriminde](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp) bu durumda iki katkının sonucu, varsa yeni açılmış duvarın düzeltmesiyle gösteriliyor. [Sill](../../odak/sill39.py) ve benzerlerinin 3,00'a özel düzeltmesi 2,00'da çalışmıyor. Bu nedenle burada iki geçişin **eksik artımı** doğrudan tahmin ediliyor.

* Rota, merkezde diğer fazın taşınmış ölçümü G ile aynı karede ölçülen F'nin ağırlığını önceki eş faz O ve bugünkü ölçüm N arasındaki değişimle hesaplıyor.
* Aralık, G'yi son iki karedeki değişimin yarısı kadar ileri taşıyor. Hareketin ya da rengin güvenilmez olduğu yerde faz farkını sekiz komşudan kestiriyor. Komşunun eski rengi görüntüye eklenmiyor. Girdi rengi ve güncel artım benzerliği yalnız desteği ağırlıklandırıyor.

İki yöntemde de ölçülen geçiş F her zaman tam uygulanır. Kayıpsız sabit çiftte t=1 ve N=O ise diğer geçiş G'dir. Hiç destek yoksa diğer geçiş de F olur. Farklı iki geçişi aynı artımla temsil etmek özellikle dönüşümlü fazda hatalı olabilir. Bu bir güç garantisi sağlamaz. Güç, renk, doku ve kayıplar ayrı kaydedildi.

Aralık'ın komşulardan aldığı ek terimin normu en fazla (4/3)√(3 + ‖N‖²) koddur. Bunu görmek için bir komşudaki faz farkı normunu √(3 + ‖N‖²) ile bölüp u diyelim. (u−4/3)/(1+u²) ≤ 1/6, çünkü (u−3)² ≥ 0. Diğer ağırlıklar [0,1] aralığında olduğundan sekiz katkı toplamı en çok 4/3 eder. Paydadaki bir birim önsel sınırı tamamlar. Bu sınır yalnız komşu ekine uygulanır. Merkez geçmişinin yanlışlığına, tam RGB hatasına veya adım büyüklüğüne sınır getirmez.

## CPU deneyinin sayıları

Her satırda 512 merkez, sekiz kare, iki ilk yuva ve iki analitik yanıt ilişkisi var. Biri kanallara farklı sabit ölçekler uygular, diğeri karşıt renk bileşenleri ekler. Toplam 131.072 merkez-kare vardır. Bu eşler gözlem bağımsızlığı varsaymaz. Her iki artımın da aynı anda bilindiği sentetik hedefle karşılaştırılır. Denetim, merkez hareketi geçerli ve güven sıfırdan büyükse G, aksi halde F alan basit saklama kuralıdır. Denetim V3'ü temsil etmez.

Tablonun her hücresinde **RGB mutlak hata ortalaması / hata değişiminin RMS değeri** RGB8 kodlarıyla verilmiştir. İkinci ölçü art arda hataların farkıdır. Hedef hareketini çıkarır.

| Koşul | Denetim | Rota | Aralık |
|---|---:|---:|---:|
| Sabit ve güvenli | 0 / 0 | 0 / 0 | 0 / 0 |
| Doğrusal değişim | 0,424 / 0,539 | 0,483 / 1,253 | 0,207 / 0,818 |
| Işık yanıp sönmesi | 1,302 / 3,545 | 0,616 / 2,381 | 0,632 / 2,289 |
| Yeni açılan yer | 2,337 / 5,689 | 0,504 / 2,180 | 0,298 / 1,383 |
| Geçersiz hareket, desteksiz çevre | 1,330 / 3,849 | 1,330 / 3,849 | 1,330 / 3,849 |
| Yanlış taşınmış iki faz | 3,266 / 3,337 | 0,509 / 2,148 | 0,250 / 1,207 |
| Yalnız G yanlış | 3,266 / 3,337 | 3,266 / 3,337 | 3,266 / 3,337 |
| Taze ikinci ölçüm de bozuk | 4,059 / 4,835 | 1,999 / 5,867 | 1,811 / 5,561 |

### Kazanımın sınırları

* Yeni açılan yerde denetim, Rota ve Aralık için gölge hatası 2,332 / 0,519 / 0,297, renk RMS hatası 7,417 / 1,886 / 1,190 ve eş çizgi eğimi RMS hatası 6,436 / 0,696 / 0,685. Aralık'ın çıkış ile başlangıç arasındaki RMS değeri 8,206, hedefinki 8,182. Aynı örneklerde Aralık'ın en kötü kanalı hâlâ 6 kod sapıyor.
* Yanlış taşınan iki fazda Aralık'ın renk RMS hatası 1,039'a indi. Çizgi eğimi hatası Rota'nın 0,717 değerinden 0,789'a çıktı. Hedefin sabit olduğu 14.336 geçişte bir kodu aşan RGB adımları denetimde 2.048, Rota'da 4.922, Aralık'ta 2.526.
* Işıkta sabit 12.288 geçişin 4.096 / 4.663 / 4.853 tanesinde yeni adım var. Geçersiz harekette üç yöntemde de sayı 12.782 / 14.336. Doğrusal değişimde Aralık daha düşük ortalama hata verirken yeni adım sayısı 0'dan 13'e çıktı. Bu koşulda sabit geçiş sayısı yalnız 336.
* Yalnız G yanlışken güven tam ve N=O olduğu için iki yöntem de 10 kodluk tepeyi kaçırdı. Taze ölçüme de hata karıştığında Aralık'ın tepesi 15 kod, işareti tersine dönen çizgi çifti sayısı 15. Ağın gördüğü girdideki bir hatayı çıkış katmanı tek başına ayıklayamıyor.

`probe.json` içinde `worst` sırasıyla yanıt ilişkisi, ilk yuva, kare, merkez ve kanal indisidir. Gölge merkezi girişinin tüm kanalları en çok 48 koddur. Çizgi farkı ardışık çiftlerin tek indisli renkli çizgisinden çift indisli zeminini çıkarır. Renk hatası R−G ve B−G farklarından gelir. Sıçrama, hedefin üç kanalı da aynıyken en az bir çıkış kanalının bir koddan fazla değişmesidir. CPU hesabı standart stil ve iki tam yoğunluğu varsayar. Ham artımlar yapay FP16 ölçümlerdir. Son RGB için [0,1] kırpması, FP16 saklama ve en yakın çift tam sayıya yuvarlama kullanıldı. Kayan nokta ve gerçek ağ eşliği bu deneyin kapsamında yok.

## Tekrar ve kullanım sınırı

`two.py` yalnız [Sill/39](../../odak/SILL39.md) için üretilmiş, özeti sabit V4 kaynağını kabul eder. Temiz derlemede bu geçici kaynak ayrıca sağlanır. Varsayılanı `/workspace/scratch/sill39/sill/v.comp`, SHA-256 kimliği `9a8bfe70bcab34970bbe23c8c36079f17401de85a562c156d482ee776bc64852`. Yeni kaynakta ağ, hareket ve dolgu adımları, tampon sözleşmesi ve stil işlemi korunur. Eski gösterim formülleri çıkarılır. Üst programın ikinci adımı çalışmaya devam eder, yeni kestirim o duvar tablosunu okumaz. Bu aşamanın maliyeti sistemde kalır. Eski tahmine geri dönüş, başka sürüm çağrısı ve gösterim sonucundan geçmiş yazımı yoktur.

Yalnız sabit 2,00 ve iki yuvalı normal Sade deneyi amaçlanmıştır. Üst program uygun ikiliyi bu koşulda seçmelidir. Bu ikililer diğer güçlere veya çalışma sırasında güç değiştirmeye yönelik değildir. Sıfırlamada sunucu her iki ağırlık geçişini ölçer. Paylaşımlı bellek yalnız grup okuması yapıldığında kullanılır. Merkezde geçersiz veya ekran dışında biten hareket geçmişi devre dışı bırakır. Komşuların güveni mevcut hareket adımının reddine bağlıdır. Sıfır hareket vektörü tek başına yanlış kılavuzu tanımlamaz.

```bash
cd /workspace/sade/arastirma/sade-v4/mochi/two
source /workspace/scratch/env.sh
export TMPDIR=/workspace/scratch/mochi40/two
mkdir -p "$TMPDIR"
ulimit -v 421888
taskset -c 0 nice -n 15 python3 -B -m unittest -v test_two
taskset -c 0 nice -n 15 python3 -B probe.py --verify
taskset -c 0 nice -n 15 python3 -B two.py --verify
```

İlk derleme için son komutu `--verify` olmadan çalıştırın. `--parent` sabit kaynak yolunu, `--out` deney dizinini seçer. Mevcut ikili varsa kimliği karşılaştırılır. `--verify` yeniden derleyip iki yöntemin `v.comp`, `renodx_il_sade.spv` ve `renodx_il_sade_ga.spv` dosyalarını doğrular. Özetler derleyici, doğrulayıcı ve stil dosyalarını da kapsar. NumPy 2.3.5 ile ölçümler kaynak ve sentetik girdi özetleriyle tekrar üretilebilir. Birim testlerinde geçersiz hareket, sıfır güven, sabit çift, işaret ve güven ağırlığı, komşu sınırı ve yanlış kabul denetlenir.
