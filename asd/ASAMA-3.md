# ASD araştırması · Üçüncü aşama

**Teslim kararı beklemede.** Aynı 16 shader dosyasından farklı grafik durumları üretip derledik. Bir shader çifti için doğru durumu yalnızca shader baytlarından seçme sorunu devam ediyor. Windows yazılım adaptörü AMD PSDB oturumunu açamadı. Gerçek oyunda takılmanın azaldığını doğrulamadık. Kullanıcıya test paketi hazırlanmadı.

15 Aralık 2026 · [Son Windows CI çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49627204370) · [Kodu doğrulayan commit](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/fdfd3ac4b5fec8ceff9c9f9082222c96d0be9703/asd) · [C aşaması komut ve sonuçları](kanit/49627204370-C.txt) · [Önceki aşama](ASAMA-2.md)

## C0 · Ortam ve sınırlar

`windows-2025` üzerinde Windows Server 2025 Datacenter 10.0.26100, Intel Xeon Platinum 8573C ve Microsoft Hyper-V Video görüldü. [Birinci aşamanın](RAPOR.md) resmî Microsoft ve AMD NuGet sürümleri ile SHA-256 kontrolleri korundu. Araçlar çalıştırılmadan önce bütünlük kontrolü yapıldı. Sabitlenen Agility SDK 1.621.0, RDNA 4 ve 3 için AMD 32.0.32029.2010, RDNA 2 için AMD 32.0.21045.29003. Bu çalışmadaki paket URL’leri, özetleri, `list --adapters` ve `list --plugin` sonuçları C metin kaydında. Tam iş günlüğü yukarıdaki CI bağlantısında.

| Hedef | Aile | ABI |
|---|---|---|
| RX 9070 XT | `AMD_NAVI48:gfx1201` | 9007201353795546 |
| RX 7900 XTX | `AMD_NAVI31:gfx1100` | 9007201353795546 |
| RX 6900 XT | `AMD_NAVI21:gfx1030` | 9007200633975115 |

A ve B yeniden çalıştırıldı. C aşamasında yalnızca laboratuvarın kendi programı ve kendi shader’ları kullanıldı. Üretilen SODB ve PSDB dosyaları geçici runner’da kaldı. Oyun arşivi, Oodle, anahtar çıkarma, ticari oyun baytları, kurucu, proxy kurulumu, D3DSCR kaydı, kullanıcı bilgisayarında işlem ve CI artifact’i yok. Çalışma yalnız `arastirma/asd` dalında.

## C1 · Aynı shader baytları farklı PSO’lar gerektirebilir

[states.h](states.h) sekiz VS/PS çifti için shader baytlarını, kök imzasını ve giriş düzenini çift içinde sabit tutuyor. Her çiftte dört bağımsız seçim yapılıyor.

| Bit | 0 | 1 |
|---|---|---|
| 0 | RGBA8 UNORM | RGBA16 FLOAT |
| 1 | Tek örnek | 4× MSAA |
| 2 | Opak | Alfa karıştırma |
| 3 | Derinlik kapalı | D32 FLOAT, LESS_EQUAL ve yazma |

8 × 2⁴ = 128 grafik PSO’su. [states.py](states.py) yazılan SODB’yi bağımsız sorguladı. Sekiz çiftin her birinde 16 farklı birleşimi birer kez doğruladı. Her grafik kümesinde aynı 16 shader’ın bulunduğu SHA-256 ile kontrol edildi. Ayrı compute kontrolünde 64 benzersiz program kendi kök imzalarıyla oluşturuldu.

[phase3.h](phase3.h) iki farklı varsayımsal kullanım profili kuruyor. Her profil her shader çiftinden dört durum seçiyor. İki profil, aynı shader baytlarına ve her durum türü için aynı toplam frekanslara sahip, fakat seçilen PSO’lar ayrık. Bu ayrılık kasıtlı bir karşı örnek. Gerçek bir oyunda profil dağılımı bilinmiyor.

- `single` her çift için ilk durumu seçiyor.
- `partial` A’nın yarısının eksiksiz tanımlarının bulunduğunu varsayıyor.
- `hint` her çift için hangi hedef biçimi ve alfa karıştırma ilişkisine izin verildiğini bildiren sentetik bir kural kullanıyor. Bu kural A ile uyumlu, B ile bilerek uyumsuz seçildi. Shader baytlarından türetilmedi.
- `full` dört eksenin tüm birleşimlerini kapsıyor. Bu küçük evrenin dışında kalan durumlar hakkında güvence vermiyor.

## C2 · Kapsam

Tablodaki sayılar gerekli küme ile hazırlanan kümenin ortak anahtar sayısı. Aynı sonuçlar ham SODB anahtarlarında ve üç AMD ailesindeki PSDB anahtarlarında ayrı ayrı doğrulandı. Oyun içi önbellek isabeti ve takılma azalışı bilinmiyor.

| Hazırlanan veri | Toplam anahtar | A için bulunan | B için bulunan |
|---|---:|---:|---:|
| Tek varsayım | 8 | 2/32 | 2/32 |
| A’nın yarısı | 16 | 16/32 | 0/32 |
| A’nın tamamı | 32 | 32/32 | 0/32 |
| B’nin tamamı | 32 | 0/32 | 32/32 |
| Biçim ve karıştırma kuralı | 64 | 32/32 | 0/32 |
| Bütün birleşimler | 128 | 32/32 | 32/32 |

**Yorum.** Yanlış kurala göre daha fazla PSO hazırlamak kapsamı düşürebilir. Bütün birleşimler iki profili de kapsadı, ancak her birinin kullanmayacağı 96 ek tanım içerdi. Daha geniş bir motorda giriş düzenleri, kök imzaları, hedef sayıları, geometri ve diğer durumlar çarpanı büyütür. Bu deney gerçek oyunların kaç durum gerektireceğini ölçmedi.

## C3 · Derleme çıktıları

Her satırda WARP geri okuması bütün tanımlar için başarılı. Her AMD hedefinde derleyici 0 ret bildirdi. Aile sütunlarında PSDB boyutu bayt olarak, ardından tek işlemin süresi saniye olarak yer alıyor. Sonuçlar kaynak ve durum oluşturmayı ya da oyun başlatmayı içermiyor.

| Kaynak | Girdi | SODB bayt | RDNA 4 | RDNA 3 | RDNA 2 |
|---|---:|---:|---:|---:|---:|
| `full` | 128 | 552960 | 1228800 · 0,1663 | 1187840 · 0,1640 | 1372160 · 0,1930 |
| `single` | 8 | 528384 | 126976 · 0,0936 | 126976 · 0,0974 | 135168 · 0,1153 |
| `a` | 32 | 536576 | 352256 · 0,1082 | 335872 · 0,1127 | 380928 · 0,1309 |
| `b` | 32 | 536576 | 344064 · 0,1073 | 335872 · 0,1107 | 380928 · 0,1363 |
| `partial` | 16 | 528384 | 200704 · 0,1028 | 196608 · 0,1031 | 217088 · 0,1269 |
| `hint` | 64 | 540672 | 643072 · 0,1270 | 618496 · 0,1252 | 708608 · 0,1629 |
| `compute` | 64 | 700416 | 315392 · 0,1450 | 315392 · 0,1560 | 315392 · 0,1539 |

[phase3.py](phase3.py) çıkış koduyla birlikte PSO sayacını, SQLite tutarlılığını, kaynak grup ve çıktı anahtarı bağlantılarını, dolu değerleri doğruladı. Her aile içinde beş grafik alt kümesinin anahtar ve türle eşleştirilen değerleri `full` kümesindekilerle bayt düzeyinde karşılaştırıldı. Hiçbir içerik uyuşmazlığı görülmedi.

## C4 · Sürücünün önbelleğe erişimini sınama

[device_probe.h](device_probe.h), [ID3D12Device17](https://microsoft.github.io/DirectX-Specs/d3d/DeviceDefaultPSDB.html) ile işlem içi bir varsayılan PSDB seçimi ve [salt okunur dosya oturumu](https://microsoft.github.io/DirectX-Specs/d3d/ExplicitPSDBs.html) için araştırma kodu içeriyor. Bu seçenek onu çağıran D3D12 cihazında geçerli. Bir kurucunun, ayrı bir oyunun cihazına bu yöntemle ayar yapabileceği sonucuna varılamaz.

| Deney | Gözlenen sonuç |
|---|---|
| WARP, önbelleksiz kontrol | 128 PSO oluşturuldu. [D3D12 sayaçları](https://microsoft.github.io/DirectX-Specs/d3d/D3D12DeviceCacheStatistics.html) 128 isteğin tamamını `NumCacheUnknown` olarak bildirdi. İsabet oranı bilinmiyor. |
| WARP, AMD dosyası | `ExplicitPsdbsSupported=0`, ABI sorgusu `0x80004005`. `CreateShaderCacheSession1` salt okunur açılışı `0x80070057` ile reddetti. Dosya cihaza bağlanmadı. |
| Fiziksel Radeon seçimi | `1002:7550` RX 9070 XT bulunamadı. Deney atlandı, kod 10. Fiziksel GPU yolu doğrulanmadı. |

İş akışı yazılım adaptöründe desteklenmeyen yolu ve gerçek AMD adaptörünün yokluğunu ayrı denetliyor. Yeşil CI, AMD sürücüsünün önbelleği kullandığını göstermiyor. Sistemin kayıt ayarlarına dokunulmadı. C aşamasında oyun sürecine bağlanma veya kalıcı kayıt yapılmadı.

## C5 · SCSKiller’ın Unreal okuyucusunun çıkardığı bilgiler

[stable_test.py](stable_test.py), GitHub’daki [StablePipelineCache.cs](https://github.com/BlueHeisenberg/SCSKiller/blob/70aa79d9222f8a2c659872a5df1ff519d2ae9674/src/SCSKiller.Core/Unreal/StablePipelineCache.cs) dosyasını doğrulayıp değiştirmeden derledi. Kaynak 7551 bayt, SHA-256 `cce91dda3e19e3a09346ce96b4d1be0acca32c6ca0c7a142bb231acf8d4a87a5`. GPL-3.0-or-later bildirimi ve kaynak bağlantıları [NOTICE](NOTICE) içinde. Kurulu .NET SDK 10.0.404 kullanıldı, NuGet kaynakları bu derlemede kapatıldı. Geçici dosyalar temizlendi.

[StableTest.cs](StableTest.cs) okuyucunun v30 biçiminde beklediği alanları içeren iki adet 9474 baytlık sentetik bellek girdisi üretti. Girdiler yalnızca laboratuvarın okuyucu deneyi için oluşturuldu. Kayıt anahtarları deney için verildi. Okuyucunun işlemediği alanlara farklı işaret değerleri kondu. Gerçek motorun sabit grafik durumlarını hangi baytlara yazdığı bu yolla doğrulanamaz.

- 32 + 32 kayıt okundu. Karşılıklı 32 anahtar farklıyken 32 kaydın tamamında tür, sıralı shader özetleri ve giriş düzeni eşleşti. Bu üç özelliğin yalnız sekiz farklı birleşimi vardı. Anahtar, tam durumun ayrıca bilindiği bir tabloda arama amacıyla kullanılabilir.
- Giriş düzeni değişince yalnız ilgili kaydın sonucu değişti. Shader çifti değişikliği de algılandı. Bozuk içerik tablosu, kesik veri ve desteklenmeyen v32 reddedildi. Geçersiz giriş biçimi, tek kayıtta boş giriş düzeniyle sonuçlandı.
- Bu okuma testi C1–C3’teki grafik durumlarından ayrı tutuldu. Okuyucu çıktısından tam bir D3D12 tanımı üretildiği iddia edilmiyor. Test edilen sınıfın dışındaki motor ve planlayıcı yolları hakkında bu deneyden hüküm verilemez.

## Komutlar ve tekrarlanabilirlik

`SOC` aşağıdaki komutlarda `D3D12StateObjectCompiler.exe` anlamına geliyor. [CI kaydında](kanit/49627204370-C.txt) tüm gerçek yollar, eklenti sürümleri, bağımsız işlemlerin süreleri ve hatalar yer alıyor.

```text
call asd\build.cmd p3
python -u <asd>/phase3.py
lab.exe states <full|single|a|b|partial|hint|compute> <dosya.sodb>
SOC checkpoint-db <dosya.sodb>
SOC get-identity <dosya.sodb>
lab.exe inspect <okuma-kopyası.sodb>
SOC compile --plugin <amdxc_compiler.dll> --adapter-family <aile> --abi <ABI> <dosya.sodb> <dosya.psdb>
lab.exe probe warp - 9007201353795546
lab.exe probe warp c-full-RDNA4.psdb 9007201353795546
lab.exe probe amd - 9007201353795546
python -u <asd>/stable_test.py
```

[İlk çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49626617639) `488cc840` ile C0–C4’ü sınadı. [Son çalışma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/49627204370) `fdfd3ac4` ile önceki aşamaları, kural deneyini, içerik karşılaştırmalarını ve C5’i tamamladı. MSVC D3D12 akış elemanlarında `C4324` hizalama uyarısı verdi. Geri okuma ve hizalama denetimleri geçti.

## Ürün için kalan kanıt

1. Desteklenecek oyunun ilk çalıştırılmasından önce gerçekten mevcut PSO bilgilerinin yeterli olduğu doğrulanmalı. Bir dosyada shader listesi bulunması bunu tek başına kanıtlamıyor. [Epic’in PSO ön hazırlama rehberi](https://dev.epicgames.com/documentation/en-us/unreal-engine/pso-precaching-for-unreal-engine) de doğru çizim durumunun toplanmasını ele alıyor.
2. Fiziksel Radeon üzerinde oyunun doğru kimlikle üretilen veriyi kullandığı ve bilinmeyen sayaçların başarı sayılmadığı gösterilmeli.
3. Aynı oyun sürümü ve rota, aynı görüntü ayarları ve denk soğuk önbellek koşullarında kontrol ve aday tekrarlı karşılaştırılmalı. Kaynak kare süreleri, uzun kare sayısı ve PSO derleme olaylarının aynı zamana denk gelip gelmediği incelenmeli. Kare üretimi, gecikme, görüntü kalitesi ve kararlılık ayrıca kontrol edilmeli. İkinci koşunun kendiliğinden ısınmış sürücü önbelleği iyileşme sayılmamalı.

Bu kanıtlar mevcut değil. Gerçek oyunda takılma azalışı, kullanıcı bilgisayarındaki önbellek isabeti, FPS ve Lemmylevni uyumluluğu bilinmiyor. Test kiti, dal birleştirmesi, sürüm veya taslak oluşturulmadı.
