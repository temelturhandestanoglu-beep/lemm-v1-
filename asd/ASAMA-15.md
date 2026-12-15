# ASD araştırması · Oyun kaydı olmadan eş seçimi ve ilk çağrı testi

16 Aralık 2026 · [Windows çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49658235482) · [Test edilen kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/d59e603655708ae719c0468e8221fa53bee7c60f/asd) · [Ana rapor](RAPOR.md) · [O günlüğü](kanit/49658235482-O.txt) · [P günlüğü](kanit/49658235482-P.txt)

**Oyun açmadan sentetik shader’lardan grafik durumları hazırlayabildik.** Karışık arayüzlü örnekte 64 olası shader çiftinin 24’ünü seçtik. Bu 24 çift, WARP’ın denenen ayarda kabul ettiği çiftlerle birebir örtüştü. Her çifte 16 ayar verince 1.024 ham olasılıktan 384 aday kaldı. Arayüzleri aynı olan kontrol kümesinde ise 1.024 adayın hiçbiri elenemedi. Gerçek bir oyunda ne kadar tasarruf sağlanacağı ve takılmanın azalıp azalmayacağı bilinmiyor.

## O · Bir önbellek veya oyuncu kaydı olmadan

[Önceki deneyde](ASAMA-6.md) sekiz vertex shader (VS) ile sekiz pixel shader (PS) aynı giriş ve çıkış düzenine sahipti. Hangi iki shader’ın birlikte kullanıldığını bilmediğimizde 64 olası eş kalıyordu. Her eş için 16 grafik durumu seçildiğinde bu 1.024 aday demek. Bu koşulu yeni testte de koruduk. Ayrıca farklı arayüzleri olan yeni, ayrı bir küme ürettik.

**Girdiler.** [HLSL üreticisi](o_fixture.py) sekizer özgün VS ve PS hazırlıyor. `dxc /T vs_6_0 /E main /Qstrip_debug /Qstrip_reflect` ve karşılık gelen `ps_6_0` komutuyla derleniyorlar. Gömülü kök imzası var. İki farklı kök, iki farklı renk indeksi ve ek doku koordinatı seçimi var. Kaynakta öngörülen eşler, dosya adları, bir eğitim profili, oyun önbelleği veya WARP çağrıları seçicinin girdisi olmadı. Katalog SHA-256 sırasına kondu ve ters sırayla tekrar sınandı.

**Seçim.** [Okuyucu](o_signature.py) DXIL taşıyıcısında aşama, giriş düzeni, çıkış hedefi, etkin bileşenler ve yazmaçları denetliyor. İlk kural gömülü köklerin birebir aynı olmasını şart koşuyor. PS’nin okuduğu veriyi VS’nin üretmesi gerekiyor. Fazladan UV üreten bir VS, bu UV’yi kullanmayan bir PS ile çalışabiliyor. Yalnızca imzaların bütünüyle aynı olmasını istemek bu örnekleri kaçırırdı. [Microsoft’un örnekleri](https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dx-graphics-hlsl-signatures) ve [DXContainer alanları](https://llvm.org/docs/DirectX/DXContainer.html) referans alındı. Bu kod genel bir DXIL doğrulayıcı veya tüm DirectX programları için bir uyumluluk testi değildir.

[Seçici](o_select.py) uyumlu her çifte iki renk hedefi, iki MSAA seçimi, iki karıştırma ve iki derinlik seçiminin 16 birleşimini veriyor. Tek hedef, üçgen, giriş düzeni ve diğer ayarlar önceden sabit. Bunlar shader’dan kendiliğinden çıkmadı. 10 bit renk hedefinde 1× örnekleme için ayrıca dört durum varsayıldı. Bu iki teklif de referans PSO’lar oluşturulmadan önce ayrı ayrı derlendi. Bütçe aşımında sessizce aday atılmıyor.

### İlk denemenin kaçırdığı geçerli çiftler

[İlk denemede](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49657084454) seçilen 12 çiftin tamamı çalıştı. 64 çiftin her birini DirectX hata ayıklama katmanı açıkken WARP üzerinde tek ayarda tekrar deneyince **elenen 12 çiftin de çalıştığını** gördük. Bu nedenle başlangıç filtresi tek başına kullanılamaz.

| İlk filtredeki durum | Çift | WARP kabul | WARP ret |
|---|---:|---:|---:|
| İmza ve arayüz uygun | 12 | 12 | 0 |
| Gömülü kök imzaları farklı | 32 | 12 | 20 |
| Aynı kök, arayüz uyumsuz | 20 | 0 | 20 |
| Toplam | 64 | 24 | 40 |

40 ret için HRESULT `0x80070057`. İlk filtre, kök farkı gördüğünde arayüz uyumsuzluğunu ayrıca sınıflandırmıyor. Bu sayılar, kök farkının tek başına 20 reddin nedeni olduğunu göstermiyor.

**Düzeltme, O2.** [DirectX 12 kuralına](https://learn.microsoft.com/en-us/windows/win32/direct3d12/creating-a-root-signature#root-signature-in-pipeline-state-objects) göre uygulamanın çağrıda açıkça verdiği uyumlu kök imzası, shader’a gömülmüş imzaların yerine geçebilir. WARP referansı VS’nin imzasını zaten açıkça veriyordu. İki düzenden biri yalnız girdi birleştiriciye izin veriyor, diğeri kullanılmayan tek bir sabit daha tanımlıyor. İki shader’da da bağlı kaynak bulunmadığını ve imzaların deneyin iki bilinen düzeninden geldiğini kontrol ettikten sonra VS’nin imzasını kullanarak ek bir küme hazırladık. DXIL baytlarına müdahale edilmedi.

Bu denetim bağlı kaynağı olan shader’lara uygulanmadı. Eksik imza listesi ve yanlış imza eşlemesi reddedildi. İlk kuralın sonucunu da koruduk. Okuyucuya verilen 15 bozuk örneğin tamamı reddedildi. O2 aynı veri üzerinde gözlenen yanlışı düzeltir. Bağımsız olan kısım, DirectX çağrılarını oluşturan program ve çıktılar üzerindeki kontroldür. Yeni bir oyun veya görülmemiş bir motor üzerinde tahmin başarısı ölçülmedi.

**Doğrulama.** [Windows deneyi](phase15.py) önce adayları B/B/B/G biçimine, ardından SODB’ye ve üç hedef için PSDB’ye çeviriyor. İçerik özetlerini sabitliyor. Daha sonra [bağımsız DirectX çağrıları](phase4.h) yalnız VS numarası, PS numarası ve ayar numarasını alıyor. Tüm çiftler için tek ayarda WARP’a yapılan denemenin HRESULT sonucu kaydediliyor. O ve O2 için seçilen çiftlerin tüm temel durumları, her iki aşamada da iki ayrı 96’lık grupta sınanıyor. Sıra iş numarasından türetiliyor. Yakalama veritabanlarındaki iki boş cihaz kaydı karşılaştırmadan çıkarılıyor.

Önceki toplu küme karşılaştırmasını daralttık. Her 764 baytlık grafik tanımına özet sırasına göre 1–192 arasında bir sayı atanıyor. Sekiz alt kümenin her biri ilgili biti 1 olan tanımları içeriyor. Aynı işlemi ayrı oluşturulan WARP tanımlarında tekrarlıyoruz. Her alt küme iki yoldan da derleniyor. Derlenmiş bir anahtarın hangi alt kümelerde göründüğüne bakarak sekiz bitlik bir sayı elde ediyoruz. Her anahtarın sayısı benzersiz olmalı, iki yolda aynı sayıya karşılık aynı anahtar bulunmalı ve anahtara bağlı her iki değerin türü ve SHA-256 özeti eşleşmeli. Bu sınama bire bir ve kararlı eşleme varsayımını bu örnekte denetler. Sürücü içindeki gerçek isabeti ölçmez.

### Üç AMD hedefinde karşılaştırma

| Ayrı derlenen küme | Grafik tanımı | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|
| İlk 12 çift, temel 16 ayar | 192 | 192 | 192 | 192 |
| Geri kazanılan 12 çift, temel 16 ayar | 192 | 192 | 192 | 192 |
| İlk 12 çift, 10 bit ek ayarlar | 48 | 48 | 48 | 48 |
| Geri kazanılan 12 çift, 10 bit ek ayarlar | 48 | 48 | 48 | 48 |

Hedef sütunları aynı aile için WARP kaydından derlenenlerle ortak benzersiz AMD anahtar sayılarını gösterir. Temel 384 tanımın 128’inde VS fazladan UV üretiyordu. Her iki 192’lik grupta sekiz alt küme üzerinden 192 ayrı kod elde edildi. Her hedefte temel durumların 384 anahtarı ve bunlara bağlı 768 değer içerik özeti eşleşti. Ek 96 tanımda aynı denetim küme düzeyinde yapıldı.

**Karşı örnek.** Renk hedefi `R10G10B10A2_UNORM` olduğunda aynı 24 çift kullanıldığı halde temel 384 anahtarın hiçbiri gereken 96 anahtarla örtüşmedi. Ek seçenek bu 96’nın tamamını karşıladı. Bu seçenek başka bir kaynakta keşfedilmedi, deney tasarlanırken öngörüldü. Üç ailede de 480 sayısı dört ayrı derlemenin küme birleşimidir. 480 kayıtlı tek bir dosya denenmedi.

**Maliyet.** 1.024 ham olasılıktan 384’e iniş %62,5 daha az aday demek. Bu azalmanın bir bölümü uyumsuz çiftlerin elenmesinden geliyor. Bu oran süre, FPS veya shader isabeti olarak yorumlanamaz. Arayüzleri aynı olan kontrolün gerektirdiği 1.024 aday, 192’lik tek parti bütçesini aştığı için bu aşamada o küme yeniden derlenmedi. Önceki I adımı aynı Windows işinde ayrıca çalıştı.

## P · RX 9070 XT için dördüncü kit

Ölçülen soru, aynı süreçte ilk defa oluşturulan benzer iki grafik durumundan yalnızca biri önceden derlenen dosyaya dahil edildiğinde ilk çağrı süresinin değişip değişmediği. İlk üç kitte kullanılan shader’ların yeniden denenmesi, sürücünün daha önce hazırladığı verilerden etkilenebilir. Bu yüzden [üretici](pair_build.py) kaynak commit’inden türetilen farklı sayısal sabitlerle 128 yeni SM 6.0 programı üretiyor.

| Özellik | Önceden hazırlanan | Kontrol |
|---|---:|---:|
| Farklı VS/PS çifti | 32 | 32 |
| Çift başına grafik durumu | 4 | 4 |
| Ölçülen oluşturma çağrısı | 128 | 128 |
| İlk çağrı örneği | 32 | 32 |
| Yerel PSDB’ye eklenen tanım | 128 | 0 |
| Grubunda ilk çalışan çift | 16 | 16 |

- **Girdiler.** Her iki kolda aynı kök, girdi düzeni, grafik ayarları ve HLSL işlemleri kullanılıyor. Sayısal sabitler farklı. Her VS ve PS yalnız kendi kolunda kullanılıyor. Bu tasarım iki ayrı programın sürücüde tamamen aynı maliyetle derleneceğini garanti etmiyor.
- **Derleme.** CI iki kolu da ayrı ayrı derleyip anahtarlar için kesişim denetimi yapıyor. Test ZIP’inde yalnız hazırlanan kolun 128 kayıtlı SODB’si var. Her iki kolun shader’ları ölçüm için pakette. Kullanıcının makinesinde yalnız tek kol için PSDB derleniyor. Test programı dosyayı kendisi seçmiyor.
- **Sıra.** [Ölçüm kodu](pair_reader.h) her sekizli grupta ilk sırayı dört kök düzenine eşit dağıtıyor. İlk iki çağrı aynı grubun iki yeni shader çiftine ait. Sonraki üç ayarda her seferinde ilk sıra değişiyor. [Dört ayar](pair_state.h) iki kolda da aynı. Dosyalar ve kökler ölçüm döngüsünden önce hazırlanıyor. Süre yalnız `CreateGraphicsPipelineState` çağrısını kapsıyor. Sayaç okuma ve günlüğe yazma bu sürenin dışında kalıyor.
- **Yorum.** Her grupta kontrolün ilk çağrı süresinden hazırlanan kolun ilk çağrı süresini çıkarıyoruz. Asıl karşılaştırma bu 32 farkın dağılımına dayanıyor. Pozitif değer hazırlanan kolun daha kısa sürdüğünü gösterir. İki kolun ayrı medyanları, 4 ms ve üzeri çağrılar, çalışma sırasının etkisi ve ilk grubun dışarıda bırakıldığı hesap ayrıca incelenmeli. Tek bir çalışmada 256 bağımsız ilk çağrı yok. 4 ms yalnızca raporlama eşiği, oyun içi takılma ölçütü değildir. Deneyi tekrar etmek sürücüdeki önceki verileri devreye sokabilir. Sürücü önbelleği silinmiyor.
- **Sayaçlar.** [Microsoft tanımında](https://microsoft.github.io/DirectX-Specs/d3d/D3D12DeviceCacheStatistics.html) bütün önbellekleri kaçıran çağrılar, PSDB’yi kaçıran çağrıların alt kümesidir. Bir çağrı için artışlar bu ilişkiyi bozarsa `valid=0` yazılır. Varsayılan dosyanın görünmesi, içerik eşleşmesi ve hız ayrı bulgulardır. Kit hiçbir durumda isabet yüzdesi hesaplamaz.
- **Kayıt.** [Başlatıcı](auto_launcher.cs) ve [akış](auto_flow.cs) bu kit için `LAB_PAIR` ile derlenir. Önce yalnız cihaz bilgisi alınır. [Yönetici](auto_manager.cpp) mevcut kullanıcı için yalnız geçici A klasöründeki lab.exe yoluna kayıt açar. Tek ölçüm süreci bittiğinde kayıt kaldırılır ve yeniden sorgulanır. Ani kesintide aynı klasör ve Windows hesabıyla yeniden açmak gerekir. Kurtarma kaydı ve geçici dosyalar da silinirse otomatik temizleme garanti edilemez. [Kullanım ve lisanslar](pair_readme.txt).

**Windows sonucu.** [İlk kit kontrolü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49657659618) ve raporun başında bağlantısı verilen son koşu geçti. Aşağıdaki paket son koşudandır. [Testler](pair_test.py) değişmiş veri, iptal, fiziksel kart yokluğu, hatalı hedef, bileşen ve yol, kesintiden sonra kaldırma ve geç gelen kayıt denemesini denetledi. Kontrol için son shader’ın baytları değiştirildiğinde başlatıcı indirme yapmadan durdu. WARP ölçümünde bir süreçte 256 grafik durumu oluşturuldu. 256’sı da bilinmeyen sayaçta kaldı. Geçici test alanında kalan uygulama sayısı sıfırdı. Yazılım cihazı AMD isabetini doğrulayamaz.

Üç AMD hedefinin her birinde 128 hazırlanan ve 128 kontrol anahtarı arasında 0 ortak anahtar bulundu. Bu sonuç, CI’daki iki derlemenin karşılaştırmasıdır. Kullanıcı tarafında yalnız hazırlanan kol derlendiğinden yerel derleyicinin olası etkisi ile Windows’un geçici kaydı üzerinden yüklemenin katkısı tek başına ayrıştırılamaz.

Teslim arşivi `Lemmylevni-ASD-RX9070XT-Test-4.zip` toplam 665.143 bayt ve 137 dosya. ZIP SHA-256 `57579000de491103f5ec2bb9f3ec86e70f8ff09438b920d40ddaf279fcf6c472`. İndirilen arşivde üç EXE’nin özeti derleme günlüğüne, 135 veri dosyası başlatıcının içindeki listeye göre doğrulandı. Yalnız hazırlanan kolun 64 shader’ı SODB’de mevcut. Kontrol koluna ait shader sayısı sıfır. Önceki kitteki 48 programla yeni 128 DXIL programı arasında ortak içerik yok.

## Çalıştırma ve kapsam

Windows Server 2025 Datacenter 10.0.26100, GitHub Actions `windows-2025`, görüntü `20261207.335.1`, AMD EPYC 7763 64-Core Processor, Hyper-V Video ve WARP kullanıldı. O ve O2’de alt küme tekrarları ve boş cihaz ekleri dahil 42 SODB yeniden açıldı. WARP’ta 3.828 kayıt başarıyla oluşturuldu. 126 AMD derleme işlemi 11.484 kayıt işledi. P’de ayrıca 6 işlem 768 kayıt işledi. Bu toplamlar tekrarlar içerir. Derleyici bu işlemlerde kayıt reddetmedi.

Tablodaki her hedef hücresi PSDB boyutunu bayt olarak ve tek derleyici işleminin süresini saniye olarak verir. Dosya indirme, aday seçimi ve oyun açılış süresi dahil değildir.

| Girdi | PSO | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|
| O temel | 192 | 540.672 | 1.806.336 / 0,2170 | 1.810.432 / 0,2479 | 2.035.712 / 0,2497 |
| O 10 bit | 48 | 487.424 | 495.616 / 0,1295 | 491.520 / 0,1311 | 544.768 / 0,1696 |
| O2 ek çiftler | 192 | 540.672 | 1.814.528 / 0,2125 | 1.798.144 / 0,2169 | 2.035.712 / 0,2494 |
| O2 ek çiftler 10 bit | 48 | 487.424 | 491.520 / 0,1350 | 491.520 / 0,1364 | 544.768 / 0,1621 |
| Kit 4 hazırlanan | 128 | 847.872 | 1.306.624 / 0,2461 | 1.187.840 / 0,2547 | 1.372.160 / 0,3493 |
| Kit 4 kontrolü | 128 | 847.872 | 1.277.952 / 0,2608 | 1.187.840 / 0,2793 | 1.372.160 / 0,3495 |

[A0 araç, lisans ve SHA-256 tablosu](RAPOR.md) geçerli. Yeni dış paket eklenmedi. Microsoft.Direct3D.D3D12 1.621.0 ve AMD.ASDCompilerPlugin 32.0.32029.2010 ile 32.0.21045.29003 geçici çalışma alanında kullanıldı. O aşamasının denediği hata ayıklama katmanı aynı SDK’nın `d3d12SDKLayers.dll` dosyası. Özeti `c88965578df1e99c12beb178c77aee0c0359c85f0f50e506cb08afe12ec10cdd`. Pakette Microsoft veya AMD ikilisi, oyun verisi, sürücüden alınan PSDB veya kişisel sonuç bulunmuyor.

[İş akışı](../.github/workflows/asd.yml) yalnız `arastirma/asd` dalında çalışır. Laboratuvarın önceki adımları tamamlandıktan sonra geçici dizinde `python -u ...\asd\phase15.py` çalışır. P için `call asd\build.cmd pair`, `python -u ...\asd\pair_build.py` ve `python -u ...\asd\pair_test.py` çağrılır. Yarım kalan kayıt kontrolü başarısız adımlar sonrasında da çalışır. Bu komutlar GitHub’ın tek kullanımlık Windows makinesi içindir.

**Açık sorular.** Gerçek oyunun sunacağı shader listesi, erişilebilir imzalar ve gerekli sabit grafik ayarları bilinmiyor. Gerçek RX 9070 XT ilk çağrı farkı, oyun içi kare süreleri ve Lemmylevni uyumluluğu bu çalışmada ölçülmedi. Bir sonraki karar için ilk çağrı farkını ve sıra etkisini birlikte incelemek gerekiyor. Sonrasında gerçek bir oyuna geçmeden önce, önceden açıklanmayan grafik ayarlarını yalnız sağlanan verilerle kapsayıp kapsayamadığımızı sınamak gerekiyor. Ürün koduna, kurucuya ve menüye değişiklik yapılmadı.
