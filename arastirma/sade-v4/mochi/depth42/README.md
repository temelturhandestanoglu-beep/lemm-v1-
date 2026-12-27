# Derinlik rehberini iki kipte ayırma

[Başlatıcı](depth.py) aynı 320 × 320 yapay şerit üzerinde gerçek Small veya Silver ağının çalıştırılmasına hazırlanmıştır. Bu hazırlıkta Vulkan açılmadı ve model çalıştırılmadı. Derleme, dosya kimlikleri ve CPU denetimleri tamamlandı. Karşılaştırma, kabul veya yayın sonucu bulunmuyor.

## Üründe ve çekirdekte ne oluyor?

1. [Windows köprüsü](../../../../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp#L5791) derinlik görüntüsünü, konumunu ve terslik bitini sahneye aktarırken `depth_gain_only=true` gönderiyor. [Çekirdek](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2547) bu durumda sabit iki geçişte yalnız `pair_delta > 0` iken kılavuzu bağlıyor. Burada etkinleşme eşiği 2,00’ın üstü. Deneyde bu yolun adı **gain**.
2. **full** yalnız bu bayrağı kapatan ayrı bir araştırma koşuludur. 1,00 ve 2,00 dahil, kılavuz bağlanabilir. Sahne derinliğini okuyan dal, hareket vektörlerinin genişletilmesi ve eşli derinlik denetimi gibi ek işlemlere izin verir. Eski ağın kayıt işlevi, giriş üretimi ve SPIR-V çiftleri korunur. Derinlik doğrudan EngineFrame alanına verilmez. Çekirdeğin işlediği hareket, ağ girdisi veya geçmişi aynı kalmış sayamayız.
3. [Eşleme denetimi](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2619) geçerli aynı ızgarayı, eş biçimi ve aynı terslik ile kip bitlerini arıyor. Önceki kareden taşıdığı eşleme bilgisi her kaydın başında temizleniyor. Uygun görüntü döndüğünde önce yeniden hazırlanması gerekir. Eksiklik ağ geçmişini sıfırlamaz.
4. **gain adı, etkinin yalnız kazanç çarpanıyla sınırlı olduğunu kanıtlamıyor.** [Bayrak ataması](../../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp#L2668) eş varsa Sade adım 0 ve adım 2'ye kipten bağımsız olarak bit 31'i veriyor. [Sade kodunda](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L1450) `lately` önceki yakınlığın güncel yakınlığı 1,12 kattan fazla aşıp aşmadığına bakar. Adım 0'da taşınan katkıların alfa alanı ve blok bilgisi etkilenebilir. Adım 2 [komşu desteğinde](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L977) daha yakın yüzeyleri dışlayabilir. Adım 1 yalnız gain kipinde bit 31 alır, ancak [boost_depth çağrısı](../../../../third_party/mochizuki/windows/shaders/renodx-fast/il.comp#L2105) LEMMY_SADE dışındaki derleme kolunda bulunuyor. full, gain üzerine tek bir ek terim koymuyor. Bunlar kaynak incelemesidir. Belirli piksellerde hangi terimin değiştiği buradan ölçülemez.

## Girdiler ve karşılaştırmalar

Her blok sekiz kare. Özgün şerit ilk karede x = 32…55, y = 21…299, her adımda sağa sekiz piksel gider. Öndeki şeridin geriye bakan hareket vektörü ilk kareden sonra (−8, 0) FP16 piksel, diğer tüm örneklerde sıfır. **bare** eşinde şerit ve şerit hareketi yoktur. Renk, MV ve kamera kılavuz kipinden bağımsızdır. Derinlik VK_FORMAT_R32_SFLOAT olarak, çerçevenin tüm renk alanına hizalı gönderilir. Her iki uç değer ikilik sistemde tam temsil edilir.

| Kılavuz | Derinlik örneği | Etkin kipte beklenen depth_path dizisi |
|---|---|---|
| none | Görüntü yok | 0 0 0 0 0 0 0 0 |
| normal | Önde 0,25, duvarda 0,75 | 1 2 2 2 2 2 2 2 |
| inverted | 1−z, terslik biti açık | 1 2 2 2 2 2 2 2 |
| wrong | Rehberin şeridi x = 88−8t, gerçek şerit x = 32+8t | 1 2 2 2 2 2 2 2 |
| gap | Normal, yalnız t = 3'te kılavuz yok | 1 2 2 0 1 2 2 2 |

Her kılavuzun şeritsiz eşinde yalnız duvar bulunur. wrong da bu kurala uyar. 0 kullanılmayan, 1 mevcut ancak önceki eşsiz, 2 eşli derinliktir. gain ile 1,00 ve 2,00'da görüntü yüklense bile sekiz karenin tümünde 0 gerekir. full bütün güçlerde, gain 3,00'da tablodaki diziyi arar.

- [Derleyici](build_depth.py), özgün trained.cpp kaynağından doğrulanan batch üreticisi aracılığıyla ayrı bir C++ dosyası türetir. Sadece bu ana programı derleyip mevcut üç sabit nesne ile bağlar. [Kimlik kaydı](build.json) kaynak ve ürün SHA-256 değerlerini içerir. Ürün veya V3 kaynaklarına yazmaz. Derleyici alt süreç sınırı 600.000.000 bayt, ölçülen tepe 193.536 KiB. Önceki ana programın fclose şablon özniteliği uyarısı kaldı. İki dosyanın kapanış sonucu da denetlenir.
- C++ sahne kaydından sonra her sağlanan R32F görüntüyü ayrı bir hazırlama düzlemine geri kopyalar. Zemin ve şeridin her pikseli özgün ana bellek girdisiyle karşılaştırılır. Geri okunan satırlar yastıklama olmadan `ETİKET.rgba.r32` içine kaydedilir. Python aynı diziyi bağımsız üretip bütün baytları ve kare sırasını doğrular. Görüntü eksikse o kare dosyada yer kaplamaz, özet alanı boş kalır.
- Yüklemeden ayrı olarak gerçek çekirdekten `il_depth_bound`, `il_depth_used`, `depth_path()` ve doğru görüntü biçimi günlüğü aranır. Yanlış, çelişen ya da eksik yol kaydı deneyi geçersiz kılar. Bu kontrol derinliğin bağlı olduğunu ve karşılaştırma yolu kaydedildiğini sınar. Tek tek shader örneklemeleri veya RGBA etkisi için tek başına yeterli değildir.
- Her blokta yeni Stage ve iki özellik kullanılır. İlk kare iki sıfırlamalı çağrı alır. Sonraki yedi karede tek ağ çağrısı ve bir geçmiş tüketimi gerekir. Yuva sırası ve çağrı başına 77 veya 153 gönderim denetlenir. Blok sonunda iki özellik serbest bırakılır ve geçmiş temizlenir. Ayrı süreç tekrarında kimlik, sayaçlar, kılavuz ve RGBA özetleri tekrar karşılaştırılır. Renk dosyasında 8 × 320 × 320 RGBA8 beklenir. Her karede alfa, girişten farklı piksel sayısı ve kırmızı kanal aralığı kontrol edilir.
- V3 ve eski yöntemler, [41. seri](../pairs41.json) ile [42. seri](../upstream42/pairs42.json) ayrı sabit kayıtlardan alınır. Yerel ekleme graph.py içindeki tabloyu değiştirmez. gauss42, spline42 ve expand42 yalnız 3,00 için tanımlıdır. İlk doğrulamada bu üçünün altı SPIR-V kimliği, V3 çifti ve özel llvmpipe laboratuvar kayıtları uyumluydu.

## Kullanım

mochi dizininden, önce yalnız CPU denetimleri yapılabilir.

```sh
source /workspace/scratch/env.sh
lab=/workspace/scratch/mochi40
export LD_LIBRARY_PATH="$lab/deps/root/usr/lib/x86_64-linux-gnu:/workspace/scratch/lavastudy/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export TMPDIR="$lab/depth42"
taskset -c 0 nice -n 16 python3 -B -m unittest discover -s depth42 -p test_depth.py -v
```

[8 test](test_depth.py) iki ağ için 60’ar yapay blok günlüğünü, bozuk yol ve sayaçları, görüntüleri, tekrar ve kimlik sınamalarını kapsar. İkili zaten derlenmiştir. Yalnız boş bir kurulumda `taskset -c 0 nice -n 16 python3 -B depth42/build_depth.py` kullanılır. Var olan derleme dizini üzerine yazılmaz.

Aşağıdaki örnek yalnız gerçek ölçüm ayrıca istendiğinde kullanılır. Her işin sırası yöntem, güç, sahne, kılavuz, kip ve benzersiz etiket. İlk iki komut gerçek ağı başlatır. Üçüncüsü yalnız önceki iki kaydı yeniden doğrular.

```sh
jobs=(--job v3 3 stripe normal gain g --job v3 3 stripe normal full f)
python3 -B depth42/depth.py small a "${jobs[@]}" --execute
python3 -B depth42/depth.py small b "${jobs[@]}" --execute --compare a
python3 -B depth42/depth.py small b "${jobs[@]}" --compare a
```

İlk kayıt `$lab/depth42/small-a/` altındadır. Aynı deneye olaysız eş eklemek için iş listesine `--job v3 3 bare normal gain gb --job v3 3 bare normal full fb` eklenebilir. 1,00 ve 2,00 için güç alanında 1 veya 2 verilir. Kayıt adı tekrar kullanılamaz. Özel sürücü ve iki tekrarlı gerçek ağ çıktısı olmadan bir etki sonucu çıkarılmaz.

## Ayrı ölçüm dizileri

[campaign.py](campaign.py) bir deneydeki şerit ve ikizi, ardından her ikisinin bağımsız tekrarını gerektirir. Temel denetim aynı derinlik kaynağı ve aynı güçte V3 ile `gain` ayarıdır. `survey`, `mid`, `low` her bir ana gücü, `invert`, `wrong` ve `gaps` hatalı veya eksik rehberi ayrı sınar. `fill` ve `noguide` Spar ile üç türevini ayrı ayrı çalıştırır. `fillfull` ile türevler tam derinlik yolunda ayrıca çalışır. Her birinin aynı yoldaki Spar karşılığı, yöntem farkına bakmak içindir. `full` ile `gain` arasında tek değişkenin son çarpan olduğu varsayılamaz.

```bash
python3 -B depth42/campaign.py small survey
python3 -B depth42/campaign.py small fill --execute
```

İlk komut tamamlanmış iki bağımsız süreci yeniden okur. İkincisi yeni blokları başlatabilir. Bu komutların bulunması ölçümün tamamlandığı anlamına gelmez.
