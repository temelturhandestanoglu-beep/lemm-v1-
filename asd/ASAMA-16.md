# ASD araştırması · Yerel derleme ve otomatik önbellek kaydı

16 Aralık 2026 · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49661841371) · [Sınanan kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/7555a9753b7e337f4ae0b55f8878c7dd8c213f52/asd) · [Komutlar, dosya özetleri ve çıktılar](kanit/49661841371-Q.txt) · [Ana rapor](RAPOR.md)

**Soru.** Grafik durumunun ilk oluşturulmasını kısaltmak için yerel derleme yeterli mi, yoksa Windows’un derlenmiş dosyayı uygulamayla eşleştirmesi ek fayda sağlıyor mu?

**Windows laboratuvarının yanıtı.** Üç küme de AMD’nin üç hedefinde derlendi. İki olası kayıt seçimini ayrı süreçlerde WARP üzerinde sınadık. Bu, deneyin çalıştığını gösteriyor. WARP, iki denemede de varsayılan AMD önbelleğini görmedi. RX 9070 XT’de farkın hangi hazırlıktan kaynaklandığı henüz bilinmiyor.

## Q · Üçlü karşılaştırma

[Önceki tasarımda](ASAMA-15.md) bir gruba hem derleme hem kayıt uygulanıyor, diğerine ikisi de uygulanmıyordu. İki işlem aynı anda değiştiği için tek tek katkıları ölçülemiyordu. [Kit 5](trio_flow.cs) üçüncü bir karşılaştırma ekliyor.

| Ölçüm bilgisayarındaki işlem | A · Kayıtlı | B · Yalnız derlenmiş | C · Hazırlanmamış |
|---|---:|---:|---:|
| Yeni vertex ve pixel shader çifti | 32 | 32 | 32 |
| Grafik durumu | 128 | 128 | 128 |
| AMD PSDB oluşturma | Evet | Evet | Hayır |
| Geçici D3DSCR eşleştirmesi | Evet | Hayır | Hayır |
| İlk çağrı sayısı | 32 | 32 | 32 |

A ve B deneydeki rolleri gösterir. Kullanıcı çalıştırdığında 0 ve 1 numaralı kümelerin ikisi de aynı derleyici, aile, ABI ve profille hazırlanır. Çıktıların birbirinden farklı olması gerekir. Ardından tek rastgele seçim hangi dosyanın kaydedileceğini belirler. 2 numaralı küme her zaman C’dir. Hazırlık, o bilgisayarda PSDB oluşturulmasını ifade eder. Tüm kümelerin DXIL kodu daha önce DXC ile üretilmiştir.

- [Üretici](trio_build.py) her grup için aynı işlemleri farklı sabitlerle yapan üç ayrı shader çifti kurar. Kök imzası, girdi düzeni ve [dört grafik ayarı](pair_state.h) aynı kalır. Kümelerin işlem maliyetlerinin tam olarak eşit olduğu varsayılmıyor.
- [Başlatıcı](auto_launcher.cs) önce kayıt yokken cihazı kontrol eder. Uyumlu yerel derleyici yoksa özet kontrolünden geçen AMD eklentisini kullanabilir. İlk derleyici çalışmaya başladıktan sonra başka bir derleyiciyle tekrara izin verilmez. Böylece yalnız bir kümenin fazladan derlenmesini önlüyoruz.
- [Ölçüm koduna](trio_reader.h) hangi dosyanın kaydedildiği bildirilmez. Her iki seçimde de aynı çalışma klasöründen okur. Aynı D3D12 cihazında 384 grafik durumu oluşturur. Süre yalnız `CreateGraphicsPipelineState` çağrısını kapsar. Dosya okuma, kök oluşturma, sayaç okuma ve günlük yazma bu sürenin dışındadır.
- İlk üç çağrı grubun üç yeni shader çiftini kullanır. Sonraki dokuz çağrı aynı çiftleri değişen ayarlarla kullanır. Her ayarda altı olası sıra beşer veya altışar kez uygulanır. İki küme karşılaştırıldığında her biri diğerinden önce 16 kez, her kök için dört kez çalışır.
- Tek süreçte tek rastgele atama yapılır. 32 grup bu atamayı paylaşır. 384 çağrıdan 96’sı ilk çağrıdır. Her rolün 32 ilk çağrısı vardır. Bu yüzden 32 grubu bağımsız deney kabul eden bir anlamlılık testi kullanmıyoruz.

## Sonucu okumadan önce belirlenen ölçütler

Önce iki başarılı derleme, tek doğru eşleştirme, cihaz ve ABI tutarlılığı, 384 satır, sıra, başlangıç ve bitiş sayaçları, kayıt kaldırma ve geçici dizin temizliği doğrulanmalı. Başarılı kayıt ile cihazın kayıtlı dosyayı görmesi ayrı kontrollerdir. Cihaz kaydı görmemişse süre farkını otomatik yüklemeye bağlamayız.

| Grup içindeki ilk çağrı farkı | Pozitifse nasıl yorumlanır? |
|---|---|
| B − A | Kayıtlı küme daha hızlı. Geçici eşleştirmenin ek katkısıyla uyumlu. |
| C − B | Yalnız derleme yapılan küme daha hızlı. Kayıt dışındaki bir etkinin de araştırılması gerekir. |
| C − A | Birlikte uygulanan iki işlemin toplam farkını gösterir. |

Her satır için 32 eşli farkın medyanı ve işareti incelenecek. Üç medyanın birbirine toplanması gerekmiyor. Önce ve sonra çalışan alt kümeler, dört kök, dört blok ve ilk grup çıkarıldığındaki sonuç ayrıca kontrol edilecek. İlk çağrıdaki değişimin kalan üç ayarda sürüp sürmediği ayrı incelenecek. 4 ms bir sayım eşiğidir. Oyun içinde görülen takılmanın ölçüsü olarak kullanılmaz.

[Microsoft’un sayaç tanımlarına](https://microsoft.github.io/DirectX-Specs/d3d/D3D12DeviceCacheStatistics.html) göre kayıt görünürlüğü, tek tek grafik durumlarının belirli bir önbellekte bulunduğunu göstermez. Tüm önbelleklerde kaçırılan sayı PSDB’de kaçırılanı aşarsa tutarsızlık saklanır. Belirsiz olaylar isabet sayılmaz. Kit isabet yüzdesi hesaplamaz. Süre ölçümü sayaçlardan bağımsızdır.

## Windows doğrulaması

Microsoft Windows Server 2025 Datacenter 26100, windows-2025-vs2026 görüntüsü 20261207.335.1, AMD EPYC 7763 64-Core Processor, Microsoft Hyper-V Video ve WARP kullanıldı. [İş akışında](../.github/workflows/asd.yml) Q0–Q3 adımları önceki laboratuvar testlerinin ardından çalışır. Derleme için `call asd\build.cmd trio`, hazırlık ve kontroller için geçici çalışma dizininden `python -u "$env:GITHUB_WORKSPACE\asd\trio_build.py"` ve `python -u "$env:GITHUB_WORKSPACE\asd\trio_test.py"` çağrıldı.

CI her küme için ayrı bir SODB oluşturdu. Üçü de WARP’ta tekrar açıldı ve 384 kaydın tamamı oluşturuldu. [SQL kontrolü](pair_build.py) her kaydı beklenen shader baytları, kök ve grafik ayarlarıyla karşılaştırdı. Her AMD hedefinde 384 ayrı anahtar var. Kümeler arasında ortak anahtar yok. Dokuz derlemede toplam 1.152 girdi kabul edildi, 0 girdi reddedildi. Bu toplam, aynı 384 kaydın üç hedefte derlenmesini içeriyor.

Hedef sütunları PSDB boyutunu bayt, ardından derleyici süresini saniye cinsinden veriyor. Kullanıcının bilgisayarında 2 numaralı küme için SODB veya PSDB hazırlanmıyor. Bu kümenin derlenebilirliğini yalnızca CI makinesinde sınadık.

| CI girdisi | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| Küme 0 | 847.872 | 1.294.336 / 0,2727 | 1.187.840 / 0,2844 | 1.372.160 / 0,3906 |
| Küme 1 | 847.872 | 1.310.720 / 0,2906 | 1.187.840 / 0,2813 | 1.372.160 / 0,3622 |
| Küme 2 | 847.872 | 1.310.720 / 0,2656 | 1.187.840 / 0,2754 | 1.372.160 / 0,3676 |

Windows makinesinde uyumlu AMD hedefi bulunmadı. Normal yolda bu durum eşleştirmeyi durdurdu. Yalnız GitHub’ın geçici WARP denemesinde hedef olmadan kayıt yaşam döngüsünü sınamak için özel test seçeneği kullanıldı. Bu denetim, RX 9070 XT üzerinde gerçek sürücünün AMD dosyasını kabul edeceğini kanıtlamaz.

Ayrı senaryolarda 0 ve 1 numaralı dosyalar seçildi. Her senaryoda tek bir ölçüm süreci çalıştı. [Denetim programı](trio_test.py) çağrı sırasını, her biri 32 ilk çağrıdan hesaplanan üç medyanı, eşik sayılarını ve kayıt ömrünü doğruladı. Toplam 768 çağrı tamamlandı. İki denemede de 384’er durumun önbellek bilgisi belirsiz ve `registered=0` idi. WARP sürelerini fiziksel kart performansı olarak yorumlamıyoruz.

## Kesintiler, temizlik ve sınırlar

[Kayıt yöneticisi](auto_manager.cpp) her deneme için ayrı bir uygulama yolu ve ayrı bir kurucu adı kullanıyor. Yalnız geçerli kullanıcının bu testine ait kaydı kaldırıyor. [Kurtarma kodu](auto_flow.cs) kapanış dosyasını ilk kayıt öncesinde yazar. Kapanışta aynı klasör içinde dosyayı yeniden adlandırır. Böylece ikinci bir kesintide yeni bir dosyanın yarım yazılması riski azalır.

1. Uygulama kaydı açıldıktan hemen sonra, bileşen eklenmeden işlem sonlandırıldı. Ayrı süreçte `--temizle` ile bir kayıt kaldırıldı.
2. 1 numaralı dosyanın bileşeni eklendikten sonra kapanış dosyası etkinleştirildi. Geç kalan yazma isteği reddedildi. Normal açılışta tek kayıt temizlendi ve yeniden ölçüm yapılmadı.
3. Her iki durumda da testin kayıt sayısı sıfıra indi ve geçici klasör kaldırıldı. Bu iki kesinti senaryosu yazılımla canlandırıldı. Elektrik kesilmesi denenmedi.

Yanlış EXE yolu, yanlış önbellek dosyası, yanlış bileşen ve kapatılmış kayda tekrar yazma girişimi beklendiği üzere `0x80070057` ile reddedildi. Bozuk ikinci SODB ve son pixel shader için başlatıcı bütünlük kontrolünde durdu. Uygun kart bulunmayan normal açılışta kayıt yöneticisi çalışmadı. İptal ve çakışan sonuç dosyaları da denetlendi. Hata satırları olumsuz testlerin beklenen çıktılarıdır.

## Paket

- `Lemmylevni-ASD-RX9070XT-Test-5.zip` · 891.458 bayt
- SHA-256 `10c76593942d8aa3ba3232e06b8409ffd94a9e5464dee114a99f04d6ad88db75`
- [Çalıştırma ve kurtarma yönergesi](trio_readme.txt)

İndirilen ZIP’in SHA-256 özeti GitHub çıktısıyla eşleşti. Arşivdeki 202 dosyanın adları, üç x64 programın özetleri, başlatıcıdaki 200 dosyalık liste ve iki SODB içindeki 256 grafik durumu ayrıca denetlendi. 192 DXIL programı birbirinden farklı. Önceki dört test paketinin programlarıyla ortak DXIL içeriği bulunmadı. 2 numaralı kümenin shader’ları ölçüm için mevcut, hiçbirinin bayt kodu iki SODB’ye girmedi.

Yeni dış bağımlılık yok. [A0 lisans ve SHA-256 tablosu](RAPOR.md) ve [kaynak bildirimi](NOTICE) geçerli. Microsoft.Direct3D.D3D12 1.621.0 ve AMD.ASDCompilerPlugin 32.0.32029.2010 ile 32.0.21045.29003 paketlerinin indirme adresleri ve özetleri Q günlüğünde. Test ZIP’inde Microsoft ve AMD araçları, PSDB, oyun verisi veya kişisel ölçüm yok.

**Sonraki karar.** Kayıtlı kümenin üstünlüğü sıra kontrollerinde de korunursa bir sonraki deneyde önceden bilinmeyen grafik ayarlarıyla kapsama ve ilk kullanım maliyeti birlikte sınanmalı. Yalnız derlenen küme de aynı ölçüde hızlanırsa kayıt katkısı ayrıştırılamamış olur. Bu durumda yeni shader’larla derleme sırasını ve atamayı değiştirerek deneyi tekrarlamak gerekir. Kayıt cihazda görünmezse önce kimlik ve sürücü eşleşmesine geri dönülür.

Gerçek oyunda takılma, kare süresi, FPS, isabet oranı, sürücü güncellemesi sonrası davranış ve Lemmylevni uyumluluğu bilinmiyor. Araştırma dalı dışında değişiklik yapılmadı. Kurucu ve oyun içi menü aynı kaldı.
