# Lemmylevni ASD araştırması · Otomatik keşif ve grafik durumları

**Kısmen.** Sentetik uygulamanın oluşturduğu grafik durumlarını üç AMD hedefi için önceden hazırlayabildik. Windows üzerinde doğru kayıtları, yanlış içerik denetimini ve kesinti sonrası temizliği sınadık. WARP, AMD dosyası için uygun bir sürücü hedefi sunmadı. Fiziksel kartta otomatik kullanım ve oyunlarda takılma etkisi bilinmiyor.

16 Aralık 2026 · [Windows CI](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49653887536) · [Test edilen kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/8f628ae1a92b64b479548c2983ec95a2c98b0fc7/asd) · [M günlüğü](kanit/49653887536-M.txt) · [N günlüğü](kanit/49653887536-N.txt) · [Kit günlüğü](kanit/49653887536-R.txt) · [Ana rapor](RAPOR.md)

Ortam Windows Server 2025, derleme 26100 ve Microsoft WARP. AMD hedefleri, eklentiler, paket adresleri ve lisans koşulları [ana raporda](RAPOR.md) ve [NOTICE](NOTICE) dosyasında. Bu aşamada yeni bir dış paket eklenmedi. Agility SDK 1.621.0 ve AMD 32.0.32029.2010 ile 32.0.21045.29003 için sabit SHA-256 değerleri günlüklerin başında. İndirilen Microsoft ve AMD araçları ZIP’in içinde bulunmuyor. Tüm test verileri sentetik. Kullanıcı bilgisayarından gelen günlükler ve sonuçlar bu depoya eklenmedi.

## M · Windows’ta otomatik keşif denetimi

[Okuyucu](implicit_reader.cpp) ve [kayıt yöneticisi](phase10.h) ayrı derlendi. Okuyucu, D3D12 cihazı açıp grafik durumlarını oluşturuyor ve sayaçları okuyor. Uygulama kimliği bildirmiyor, dosya seçmiyor ve D3DSCR kullanmıyor. Aynı okuyucunun fiziksel olarak ayrı iki kopyası A ve B klasörlerinde çalışıyor. Programın ve DirectX çalışma zamanının SHA-256 özetleri karşılaştırılıyor. Her ölçüm yeni bir süreç.

[Yürütücü](phase13.py) önce bağımsız bir denetim yapıyor. Kayıt yokken boş cihaz ve 128 grafik durumlu istemci için ayrı SODB topluyor. d3dconfig ayarlarını geri alıp yeni denetimden sonra dosyaları aynı kimlik parametreleriyle AMD hedeflerine derliyor. Boş cihazın ürettiği ayrı anahtarları yalnız karşılaştırma sırasında ayırıyor. Bu, istemcinin gerçekten istediği grafik durumlarının hazırlanan dosyada bulunup bulunmadığını gösteriyor. Çalışma zamanının dosyayı açtığını göstermiyor.

Kayıt denemesinde hem doğru içerik hem kayıt sayısı aynı olan farklı shader’lar kullanılıyor. Kayıt öncesi, varsayılan olmayan bileşen, ilgisiz içerik, A için doğru kayıt, B için doğru kayıt ve temizlik sonrası aşamalarının her birinde iki yol da sınanıyor. D3D12’nin varsayılan bileşen adı küçük harfle `default`. [Microsoft belirtimi](https://microsoft.github.io/DirectX-Specs/d3d/ShaderCacheRegistrationAPI.html) gereği sürücünün bildirdiği aile, 64 bit ABI’nin kapalı aralığı ve uygulama profil sürümünün üst 32 biti birlikte kontrol ediliyor.

### Sonuç

| Çevrimdışı denetim | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|
| Yakalanan derlenmiş anahtar | 130 | 130 | 130 |
| Boş WARP cihazı | 2 | 2 | 2 |
| Doğru dosya ile ortak anahtar | 128/128 | 128/128 | 128/128 |
| Eşleşen değer özeti | 256/256 | 256/256 | 256/256 |
| Başka shader kümesi ile ortak anahtar | 0/128 | 0/128 | 0/128 |

On iki yeni süreçte 1.536 PSO oluşturuldu. Hepsi bilinmeyen sayaçta kaldı. Varsayılan dosya bayrağı sıfırdı. WARP üzerinde ABI sorgusu `0x80004005` döndürdü. Dört kayıtta da yerel hedef sayısı sıfırdı. Çalışma zamanı isabet oranı hesaplanamadı.

## N · Bilinen sekiz ayarı korumak

Aynı sekiz VS ve PS çifti için renk biçimi, MSAA, alfa karışımı ve derinlik kullanımı değişiyor. Her çiftte 16 durum, toplam 128 grafik durumu var. Başlangıçta her çiftin sıfır numaralı ayarı biliniyor. İki sentetik rota A ve B, her çiftten dörder farklı ayar kullanıyor. Seyrek rota yalnız başlangıçtaki sekiz ayarı istiyor.

- **Grupla** sıradaki çiftlerin tüm ayarlarını alıyor. Bazı bilinen ayarlar dışarıda kalıyor.
- **Eşit dağıt** her çiftten aynı sayıda ayar alıyor.
- **Koru ve tamamla** bilinen sekiz ayarı koruyor, kalan yerle sıradaki çiftleri tamamlıyor. Son kısımda yer alan çiftler arasında kalan yeri sırayla dağıtıyor. Çift sırası sabit. Seçim, A veya B rotasını görmüyor.

| PSO sınırı | Yöntem | Tam rota eşleşmesi | A ve B’de ayrı ayrı | Seyrek rota | Tam rotada en az bir eksiği olan çift |
|---:|---|---:|---:|---:|---:|
| 32 | Grupla | 32/128 | 8/32 | 2/8 | 6 |
| 32 | Eşit dağıt | 32/128 | 8/32 | 8/8 | 8 |
| 32 | Koru ve tamamla | 32/128 | 8/32 | 8/8 | 7 |
| 64 | Grupla | 64/128 | 16/32 | 4/8 | 4 |
| 64 | Eşit dağıt | 64/128 | 16/32 | 8/8 | 8 |
| 64 | Koru ve tamamla | 64/128 | 16/32 | 8/8 | 5 |
| 96 | Grupla | 96/128 | 24/32 | 6/8 | 2 |
| 96 | Eşit dağıt | 96/128 | 24/32 | 8/8 | 8 |
| 96 | Koru ve tamamla | 96/128 | 24/32 | 8/8 | 3 |

Her çift için bir durum biliniyorsa o çifti tamamlamak 15 ek kayıt gerektiriyor. Bu yüzden 64 kayıtla en fazla üç çifti tamamen hazırlayıp sekiz başlangıç durumunu da tutabiliriz. Bu sınır yalnız bu düzen için geçerli. Oyunda olası tüm ayarları bilmiyoruz.

[Seçim](phase3.h) ve [denetim](phase14.py) için dokuz SODB oluşturuldu. WARP’ta toplam 576 grafik durumu oluşturuldu. RDNA 4, 3 ve 2 için 27 derleme çalıştı. Her hedefte 576 anahtar ve her anahtara bağlı iki değerin SHA-256 özetleri aynı hedefin tam derlemesiyle karşılaştırıldı. Her birinde dört rotanın SODB örtüşmesi ve PSDB anahtar örtüşmesi aynıydı. Sabit tuttuğumuz şey kayıt sayısı. Süre ve bayt sayıları değişiyor.

**Yorum.** İki yöntem aynı miktarda eşleşme sağlayıp eksikleri farklı sayıda shader çiftine dağıtabiliyor. İlk eksik durumun özellikle pahalı olduğu bir sürücüde bu fark değerli olabilir. Buradaki sayılar, sürenin ya da takılmaların belli bir oranda düşeceğini söylemiyor. Seyrek rotanın başlangıç verisiyle aynı olması, yalnız gruplamanın bilinen durumları kaybedebileceğini gösteren kasıtlı bir karşı örnek. Bu yöntemleri gerçek oyunlarda karşılaştırmak için kare süreleri gerekir.

## R · RX 9070 XT için otomatik yükleme kiti

Bu kitle yanıtlanacak soru, kendi kodunda önbellek seçmeyen bir DirectX 12 istemcisinin Windows tarafından eşleştirilen PSDB’yi kullanıp kullanmadığı. Önceki doğrudan dosya seçimi bu soruyu yanıtlamaz. Bu ayrı deneyde 128 grafik durumlu üç sentetik küme kullanılıyor. Küme başına dört kök imzası ve sekiz VS/PS çifti var. Kümeler arası 48 ayrı DXIL programı ve 384 ayrı SODB anahtarı kontrol ediliyor.

[Başlatıcı](auto_launcher.cs), [deney sırası](auto_flow.cs), [kayıt yöneticisi](auto_manager.cpp), [okuyucu](auto_reader.cpp), [paket denetimi](auto_build.py), [Windows sınamaları](auto_test.py) ve [kullanım](auto_readme.txt).

1. Başlatıcı, kendi dosyalarını gömülü SHA-256 özetleriyle denetler. Sabitlenmiş DirectX paketini indirir. Cihaz ve sürücüyü doğrular. Önce yerel derleyiciyi dener. Gerektiğinde aynı ABI aralıktaysa sabitlenmiş AMD eklentisini indirir. Üç dosyanın her biri için 128 başarılı kayıt, uygulama tanımı, aile, ABI ve profil bilgisini denetler.
2. Kayıt yöneticisi yalnız testin geçici klasöründe A veya B yolundaki lab.exe için çalışır. Uygulama, bileşen, sahip, dosya yolu ve sürücü hedefi kontrol edilir. Uyumsuz veya belirsiz bir hedefte deneme durur ve yarım kalan uygulama kaydı temizlenir. WARP denetimi için donanım hedefi bulunmadığında kullanılan istisna, bu dalın GitHub işine ait ek test parametreleriyle sınırlıdır.
3. Okuyucu cihazı açar, önceki sayaçları kaydeder ve 128 grafik durumunu sırayla oluşturur. Her çağrıdan sonraki sayaç, son toplam ve 15 ms sonra bir okuma daha alınır. Süre yalnız `CreateGraphicsPipelineState` içindir. Önbellek temizlenmez. Önceki denemelerle aynı shader’lar yeniden kullanılabildiğinden bunlar soğuk performans ölçümü sayılamaz.

| Koşul | Yeni süreç | Beklenti |
|---|---:|---|
| Kayıt öncesi | 2 | A ve B için varsayılan dosya yok |
| Yalnız `probe` adlı bileşen | 1 | Varsayılan dosya yok |
| Doğru yol ve içerik | 3 | Üçünde de varsayılan dosya ve tutarlı isabetler |
| Aynı adlı EXE, farklı tam yol | 3 | Diğer yol kaydı devralmaz |
| Doğru EXE, dosyada bulunmayan shader’lar | 3 | Dosya görünebilir, içerik isabeti beklenmez |
| Kayıt kaldırıldıktan sonra | 2 | A ve B için varsayılan dosya yok |

[Microsoft’un sayaç tanımları](https://microsoft.github.io/DirectX-Specs/d3d/D3D12DeviceCacheStatistics.html) uyarınca varsayılan dosya bayrağı ile isabet farklı ölçülerdir. Doğru üç kümede ve farklı içerik kontrollerinde sayaçların birbirini doğrulaması gerekir. Çalışma süresinin kısa olması tek başına isabet sayılmaz.

| Günlük durumu | Anlamı |
|---|---|
| `WARP_ONLY` | Yazılım cihazında denetim. AMD kullanımı bilinmiyor. |
| `NOT_OBSERVED` | Doğru yol denemelerinde varsayılan önbellek görünmedi. |
| `PARTIAL` | Bayrak yalnız bazı doğru yol denemelerinde görüldü. |
| `DEFAULT_OBSERVED` | Üç varsayılan dosya görüldü, tam isabet kanıtı eksik. |
| `CONFLICT` | Kontrollerden biri beklenmedik sonuç verdi. |
| `CONTROLLED_HITS` | Uygun üç denemede tam eşleşme, farklı içerikte tutarlı ıskalama ve beklenen yol denetimleri sağlandı. |

Başlatma, derleme veya hedef doğrulaması aşamasında durulursa özet satırı oluşmayabilir. Bu durumda ilk başarısız adım ve temizlik satırları önemlidir. Sonuç otomatik gönderilmez. Yalnız ayıklanan kitin bulunduğu klasördeki sonuç dosyasına yazılır.

### Kayıt ömrü

Kurucu, servis, sürücü dinleyicisi veya kalıcı kayıt eklenmedi. Normal testte her geçici kayıt ayrı bir süreçle kaldırılıyor ve bir sonraki süreç sıfır uygulama gördüğünü doğruluyor. Kurtarma için ayağa kalkacak bir arka plan servisi yok. Ani kesintide aynı kiti aynı klasörden aynı hesapla yeniden açmak gerekir. Geçici klasör ve kurtarma bilgisi kaybolursa otomatik temizlik garanti edilemez. Bu yüzden kit normal kapanana kadar klasörler korunmalı. Sürücü önbelleğinin tümünü sıfırlayan bir işlem yapılmıyor.

### Windows sonuçları

- [J için kurtarma testleri](phase10_recovery.py) normal akışı ve 21 hata durumunu sınadı. İkinci alanın boş olduğu doğrulanmadan sahiplenilmesi ve bu alanın temizliğindeki bir hatanın ilk alanın temizliğini de durdurması giderildi.
- Kitin kullanıcıya sunulan normal girişi AMD kartı olmayan runner’da durdu. Donanım yerine sessizce WARP seçilmedi. Ayrı WARP denetiminde 14 yeni süreçte toplam 1.792 grafik durumu oluşturuldu. M deneyi bu toplamın dışında. WARP ölçümleri AMD isabeti sayılamaz.
- İptal, değişmiş dosya, yanlış EXE yolu, yanlış dosya kümesi, yanlış bileşen, desteklenmeyen hedef, geçersiz kurtarma bilgisi ve kesinti sonrası temizlik denetlendi. Kayıt kabul edilip bileşen eklenmeden durdurulan bir sürecin kaydını başlatıcının sonraki çalışması kaldırdı. Kapatma başladıktan sonra gecikmiş yeni kayıt denemesi reddedildi. Bitişte testin kendi alanında kalan uygulama sayısı sıfırdı.
- Test arşivi `Lemmylevni-ASD-RX9070XT-Test-3.zip` toplam 499969 bayt ve 67 dosya. SHA-256 `22697f68b4575f1ff6bdcf649613a98c0615f8ebedc9105e806c443fbab175bc`. Arşiv CI çıktısıyla, içindeki üç EXE derleme günlüğüyle ve 65 veri dosyası başlatıcının gömülü özetleriyle kontrol edildi.

### Deney sırasında düzeltilen hatalar

- [İlk](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49651381014) ve [ikinci](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49651930635) M denemesinde EXE’nin içe aktarma listesinde `D3D12CreateDevice` metnini arayan test başarısız oldu. Derlenmiş nesne dosyası sembolü gösteriyordu. Denetim çağıran nesnenin dış sembollerine, kaynak incelemesine ve bağlı görüntünün DXGI içe aktarmasına ayrıldı. [İlk tam çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49652478647) geçti.
- [Kesinti deneyinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49653172615) iki süreçteki yol yazımı farklı olduğunda temizleme işlemi `unexpected-executable` ve `0x80070057` ile durdu. Bu geçici CI makinesinde silme doğrulanamadı. Kit teslim edilmedi. Kurtarma denetiminde Python süreci için `expanded=1`, .NET başlatıcısıyla açılan süreç için `expanded=0` görüldü. Tam yollar şimdi her iki süreçte de uzun Windows yol adına çevriliyor. Aynı dosya adına sahip farklı bir klasörü kabul edecek bir gevşetme yapılmadı. [Düzeltme deneyi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49653695950) ve son koşuda kesinti sonrası temizlik ayrıca kontrol edildi.

## Karar

Gerçek kartta ilk karar noktası, kendi dosyasını seçmeyen okuyucu için doğru kayıt ve farklı tam yol denetimlerinin ayrışmasıdır. İkinci soru, bu dosyada bulunan ve bulunmayan shader kümelerinin sayaçlarda da ayrışıp ayrışmadığıdır. İkisi doğrulansa bile ürün entegrasyonu için oyunun ihtiyaç duyduğu PSO’ları önceden elde etme ve kare sürelerini ölçme soruları kalıyor. Kurucuya veya oyun içi menüye seçenek eklenmedi.
