# 2.1.22 ölçüm kabulü ve filtre kayıt maliyeti

İncelenen sürüm `61846f325a507993dc4e08cc1cfc097a398b3105`. İlk laboratuvar karşılaştırması `d0cff7863364c86dece00a3cd44921d6da5492aa` korunur. [Ölçüm şeması ve karar kuralları](../../tests/lab222/fps/README.md) fiziksel koşudan önce belirlendi.

## Yanlış kabulün tekrarı

İş emri Ek A, `61846f32` arşivinde `tests/lab222/fps` içinden geçici betikle çalıştırıldı. Çıktı `True True True` ve beklenen `AssertionError` oldu. Eski kod toplam ara kare sayısının pozitif ve gerçek kare sayısından küçük veya eşit olmasını yeterli görüyordu. #503 tamamlanma sayısı da yalnız sıfır ya da pozitif olarak değerlendiriliyordu.

Şema 2 ile aynı sentetik koşullar ve her aralığın dış kanıtı [kalıcı teste](../../tests/lab222/fps/test_measure.py) eklendi. Beş eşlenmiş tur, 90 saniye, 1.800 gerçek aralık, sabit XeFG 2×, her turda aynı saat ve pencere kullanıldı. Aşağıdaki değerler gerçek oyun verisi içermez.

| Deney | Gerçek FPS | Ara kare / fırsat | Üretim dahil FPS | #503 kayıt / bildirilen tamamlanma | Karar |
|---|---:|---:|---:|---:|---|
| Kontrol | 20 | 1.800 / 1.800 | 40,00 | 1.800 / 1.800 | Kabul |
| Yalnız tamamlanma sayacı kaybı | 20 | 1.800 / 1.800 | 40,00 | 1.800 / 1 | Ret, `completed_503` |
| Yalnız üretim kaybı | 20 | 1 / 1.800 | 20,01 | 1.800 / 1.800 | Ret, `missing_generation` ve oran/hız sınırları |

`python3 -IB tests/lab222/fps/test_measure.py` yerel Linux çalışmasında sekiz test geçti. Kontrol, yalnız tamamlanma kaybı ve yalnız üretim kaybı sırasıyla `True False False` verdi. Sonuncuda CLI çıkışı 2 ve JSON raporu Python API raporuyla aynıydı. Kontrolün fiziksel kabul alanı false kaldı.

- Başka aralıklara 30 ek kare taşınarak toplam 1.800’de bırakıldı. Araç 30 eksik, 30 fazla ve 30 aralıklı kopukluk buldu. Bilinçli kesme, geçiş, gösterilmeyen sunum, üretilip sunulmayan kare, FG kapalı ve değişken hedef ayrıca sınandı.
- Sahte kısa sayaç aralığı, yanlış kaynak ve oturum, nesil, iş sırası, PID, zincir, QPC, kaynak SHA’sı, eksik gönderim, tamamlanmayan iş, gelecekteki bir işi kapsayan hatalı gözlem ve aygıt kaybı reddedildi. Son aralıkta gönderilen, bitişten sonra doğrulanan iş kendi penceresine sayıldı. Ortak gözlemin birden fazla işi doğrulaması ve yalnız tek karede değişen pikseller kabul edildi.
- Sürüm başına A/A, eski ve incelenen A–D ile adayın eşlenmiş karşılaştırmaları, yeni B−A ve D−C, ek profil yükü ve ayrı E deneyi raporlanır. E çıkarıldığında ürünün geçerli ölçümü korundu. Eksik kanıt veya gürültü üstü fayda yokluğu E’yi eler.

## CPU kayıt yolu

[Komut sayımı](../../tests/lab222/ghost_cost.py) gerçek filtre sınıflarını iki sabit kaynaktan ve adaydan derler. D3D12 aygıtı, kaynaklar ve kuyruk, API çağrılarını sayan test nesneleridir. İlk sekiz tanımlayıcı yuvası ısındıktan sonra örneklenir. Yeni test, düzeltmeden önce renk ve hareketin ikisi de geçiş gerektiren B koşulunda bariyer çağrı sayısı doğrulamasından kaldı. Düzeltmeden sonra `python3 -IB tests/lab222/ghost_cost.py` ASan ve UBSan ile geçti.

| Koşul | GetDesc, d0cff78 → 61846f32 → aday | Heap sorguları | Bariyer çağrıları, iki girdi zaten okunabilir | Bariyer çağrıları, iki girdi geçiş ister | Son durumda geçiş adedi | Dispatch |
|---|---|---|---|---|---:|---:|
| A | 0 → 0 → 0 | 0 → 0 → 0 | 0 → 0 → 0 | 0 → 0 → 0 | 0 | 0 |
| B | 14 → 4 → 4 | 3 → 0 → 0 | 4 → 2 → 2 | 8 → 6 → 4 | 8 | 1 |
| C | 17 → 17 → 3 | 3 → 3 → 0 | 8 → 8 → 8 | 12 → 12 → 10 | 12 | 2 |
| D | 28 → 18 → 4 | 6 → 3 → 0 | 12 → 10 → 10 | 16 → 14 → 12 | 16 | 3 |

`BoilFilter.h` içindeki `TransitionInputs`, farklı olduğu doğrulanmış renk ve hareket kaynaklarının gerekli geçişlerini tek seferde bildirir. Çıkışta sırayı ters çevirir. İki kaynak da zaten okunabiliyorsa çağrı yoktur. Boiling, geçerli karede alınmış girdi biçimlerini ve kendi tahsislerinin sabit biçimlerini kullanır. Heap başlangıçları ve aralığı kurulumda alınır. Çıktı boyutu ancak tüm yeni dokular başarıyla oluşturulduğunda güncellenir. Oyunun kaynak işaretçileri saklanmaz. Test dört giriş durumu, boyut değişirken devam eden iş, yalnız tahsis genişliğinin değişmesi, kuyruk sahipliği, sinyal hatası, tahsis hatası ve bağımsız geri dönüşü kontrol eder.

`boil_filter222.py`, `boil_pass222.py`, `first_use222.py` ve `ghost503_runtime.py` odak testleri yerelde geçti. HLSL, sıra, geçiş sayıları, çözünürlük, kuyruk derinliği, Sade, model ve FG kararları bu kayıt iyileştirmesinde değişmedi.

## Piksel ve GPU iş yükü

`python3 -IB tests/lab222/ghost_traffic.py` ile Slang 2026.19 CPU çalışmasında [27 karelik erişim dizisi](GHOST-TRAFIK.md) tekrarlandı. 217.728 ham renk ve 159.999 paketli kılavuz pikseli eşleşti. Toplam mantıksal okuma 4.356.296, yazma 3.021.816 bayttı. Tam görüntü ve etkin alan dışındaki dolgunun yazımı sürüyor. Okunabilir durumdaki B yolunda bu düzeltme çağrı sayısını azaltmıyor. C ve D için azalan sorgular CPU tarafındadır. Bu ölçümler GPU önbelleği, bant genişliği, kare süresi veya FPS kazancını göstermez.

[WARP deneyi](../../tests/lab222/ghost_replay.cpp) ile `warp214.h` aynı `Scene` adını kullanıyordu. Aynı kapsamları içeren küçük C++ tekrarında ad çözümleme hatası görüldü, `GhostReplayScene` ile derlendi. Karşılaştırma şimdi `d0cff78`, `61846f32`, aday ve ayrı E yolunu içeriyor. Adayın gömülü programı inceleme sürümünde yalnız HLSL birebir aynıysa paylaşılır. Renk ve hareketin dört giriş durumu denenir. Sekiz ek derinlik ve geçmiş koşulunda yaş, RGB ve alfa doğrulanır.

Yerel ön kontrolde geçici D3D12 test nesneleri ve Slang CPU karşılıklarıyla A–D için 25’er, hata ve geçiş için 12’şer kare çalıştırıldı. 124 karede bağımsız yolların çıktı, alfa, dolgu ve geçmişlerindeki bayt farkı sıfırdı. Sekiz derinlik koşulu da geçti. Gerçek MSVC, DXBC, WARP ve GPU tabanlı doğrulama Windows iş akışında ayrıca izlenmelidir. RX 9070 XT, Cronos ve fiziksel gecikme ölçümü olmadan donanım onayı verilemez.
