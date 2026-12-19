# Lemmylevni 2.1.16 · Geliştirme raporu

[Güncel SDR renk ve ayrıntı raporu](renk-ayrinti.md) elenen iki yerel yöntemi, 4K sonuçlarını ve hangi karelerin değişmeden kaldığını açıklar.

[Karma sahne deneyinin sonuçları](bolgesel.md) ince çizgi ve hareket testlerini, çevrimdışı yöntemi ve neden oyunda devreye alınmadığını açıklar.

[GPU kopyaları ve geç kamera düzeltmesi](gpu-frame-warp.md) Mochizuki NR, DX9 ve moddan çıkarılan Frame Warp denemesinin geçmişini, beklenen faydayı ve doğrulama sınırlarını kapsar.

[Performans incelemesi](performans.md) önceki renk hücrelerinin paylaşımını, HUD hesabını, BGRA8 kopyasını, RenoDX önbelleğini ve ölçüm sınırlarını kapsar.

## 19 Aralık · Renk, bellek ve aktarım incelemesi

Bu bölüm `25cfd314` sonrasındaki çalışmayı kapsar. [Geliştirme dalındaki testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/workflows/lemmylevni-2.yml?query=branch%3Awork%2Flemmylevni-mochizuki-only) kaynak sürüme göre ayrı izlenebilir.

**Güncel eşleme** yalnız açıkça seçildiğinde çalışır. Her RGB kanalı için tüm kareye uygulanabilen tek bir sabit düzeltme hesaplar. Bir pikselin bile kaynakla aynı olduğu veya ters yönde düzeltme gerektirdiği kanal değişmez. Aşağıdaki ilk adayın yerel renk hücreleri, geçmiş kare karışımı ve otomatik profil dönüşümü bu sürümde kullanılmaz.

| Konu | Sonuç |
|---|---|
| Kare kaynağı | Yeni eşleme önceki karenin renk istatistiklerini kullanmaz. Çift yönlü Frame Reuse ile gösterilen gecikmiş karenin özgün kaynağı doğrulanamazsa düzeltme atlanır. Yalnız hale koruması seçiliyken de uyarı görünür. |
| Önceki adayın 4K ve hata testleri | [Eski yerel eşleme için WARP ve CPU karşılaştırmasında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50502256284/job/155827970851) 4 adet 3840×2160 karede en büyük fark 0,1251 koddu. Dört hata noktası ayrı sınandı. Bu sonuçlar o derlemeye aittir. |
| [Profil ve 10 bit SDR](profil.md) | 2.160 sürüm geçişi ile 245.760 seçim ve uyarı denetimi geçti. Eski profillerin dört ayarı kendi destekledikleri biçimlerde korunur. 10 bit eşleme için tam aralıklı Rec.709 SDR (gama 2,2) doğrulaması gerekir. |
| [Cronos](cronos.md) | 29 sentetik biçim değişiminde yeterli bellekle 30 yerine 2 set, 28 yeniden kullanım. Bellek bütçesi bilinmiyorsa bu tasarruf yok. İptal ve eksik gönderim yolları sınandı. |
| [DX9 süreleri](dx9.md) | Ortak bellekteki dört çağrının zamanları ayrıldı. Özetler 600 geçerli aktarımdan sonra yazılıyor. |
| [Üçlü kare kaydı](kare.md) | Menüden tek istekle aynı andaki oyun, ham NR ve sonuç saklanabilir. Yanıtın doğrulanamadığı kareler atlanır. |
| [Kopyasız DX9 ve ayrı hesaplama kuyruğu](../../arastirma/performans/dx9-compute-216.md) | Düz D3D9'da kullanıcı belleği yoklaması reddedildi. Vulkan yolunda grafik gerektiren komutlar var. Üründe mevcut yollar ve gecikme ayarları korundu. |

Fiziksel kartta oyun testi yapılmadı. Bellek ve renk testleri oyun içi hız, görünüm veya gecikme kazancını kanıtlamıyor.

## İlk adayın tarihsel kaydı

**19 Aralık 2026 · Claude · temel `lemmylevni-2.1.15` = `kaynak/2.1.15` = `263491d1` · dal `work/lemmylevni-mochizuki-only` · aday commit `48af60ba` · yayımlanmadı (yayın düğmesi depo sahibinde)**

**Karar:** 2.1.16 adayı görüntü tarafında tek yeni ayar getiriyor: **Ton ve renk eşleme**. Bu ayar menüdeki aynı işi yapan dört ayarın yerini alıyor. Diğer modların güncellemelerinden gerçekten işe yarayan iki düzeltme alındı. Tam CI geçti (çalışma [50422969856](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50422969856)).

**Fiziksel ekran kartı ve oyun testi yapılmadı.** Ton eşlemenin görüntü kazancı simülasyonda ölçüldü; GPU süresi, FPS ve gecikme ölçülmedi. Ton eşleme kapalıyken görüntü 2.1.15 ile aynı. Gecikme ayarlarına, VSync'e, kuyruğa, FPS sınırına ve kare çarpanına dokunulmadı.

## Teslim tablosu

| Değişiklik | Neden | Kanıt | Görüntü / gecikme | Karar |
|---|---|---|---|---|
| **Ton ve renk eşleme** (`GoruntuKoruma.h` bayrak 2048; Grid + Cells + Apply) | NR siyahları eziyor (WaW −7…−11 kod), orta tonları koyulaştırıyor ve rengi soldurıyor (CoD2 −11 kod, −%14…18). 2.1.15 koruması orta tonlara hiç dokunmuyor. | 1440p simülasyon; kamera hareketi; lavapipe'ta gölgelendirici = CPU referansı (en çok 0,002 kod); WARP'ta ürün başlığı = CPU referansı (en çok 1 FP16 adımı) | Varsayılan kapalı. Açıkken kare başına ek GPU işi (ölçülmedi, tahmin 0,1–0,2 ms). Kare bekletmez. | **Ürüne alındı** (menüden açılır) |
| **Menü birleştirme**: Ton sadakati, Renk sadakati, Sahneye göre siyah, Parlak renk → tek kaydırıcı | Depo sahibinin isteği: birbirine yakın özelliklerden en işe yarayanı kalsın. | `degerlendir216.py` (aşağıda); `case218.py` (13 taşıma durumu), `nr_menu218.py`, `sdr10_213.py` | Kayıtlı ayarlar taşınır: sahne anahtarlarından biri açıksa %100, sadakat değerleri varsa en büyüğü. | **Ürüne alındı** |
| **Frame Reuse uyarısı** | Space Marine'de çift yönlü Frame Reuse koruma ayarlarını sessizce kapatıyordu. | Kaynak incelemesi; `sdr10_213.py` kabul testi | Yalnız menü satırı ve tek günlük satırı. | **Ürüne alındı** |
| **XeFG swapchain bırakma sırası** (upstream OptiScaler `d8fdb43`, #1296) | XeFG, swapchain'ine referans kaldıkça bağlamını yok etmiyor (POINTER_STILL_IN_USE). | Upstream'de birleşmiş düzeltme; CI derleme ve köprü testleri | Yalnız swapchain bırakılırken çalışır (pencere/çözünürlük değişimi, kapanış). | **Ürüne alındı** |
| **32 bit DX10/DX11 köprüsünde predication koruması** | Oyun Present'te koşullu çizimi açık bırakırsa köprünün kopyası atlanabilir (fikir: TheAutomatic 0.1.1sp7; kod bizim). | `bridge213.py`, `smooth_lock.py` (kilit yeni onaylı aralıklarla) | Kare başına işlemcide iki API çağrısı; GPU beklemesi yok. | **Ürüne alındı** (BO2'nin kullandığı bilinmiyor) |

Alınmayanlar ve nedenleri:
- AMDNR'nin Frame Warp'ı, XeFG zamanlaması ve diğer özellikleri: kaynağı kapalı, dosyaları şifreli.
- TheAutomatic'in kodu: PolyForm Noncommercial lisansı, GPL ile uyumsuz.
- Frame Reuse kare zamanlaması (mochi Even pacing): kareleri bekletir; gecikmeye dokunulmaması kuralı.
- LatencyFleX 2, Reprojection: eski oyunlarda girdisi yok.
- Blizzard TLS çökme düzeltmesi: hedef oyunlarla ilgisi yok.

Ayrıca "Güçlü siyah" ayarı yapılmadı: simülasyonda ton eşleme siyah tabanını ondan iyi düzeltiyor, menüye ikinci bir ayar gerekmedi.

## Başlangıç durumu

- `git fetch` sonrası `work/lemmylevni-mochizuki-only` ucu `f4731f76`: 2.1.15 kaynağı ve yalnız belge commit'leri. Uzakta bilinmeyen commit yoktu.
- `lemmylevni-2.1.15` en son sürüm. Tek dosya `Lemmylevni-2.1.15-Tam-Kurulum.zip`, 416.270.347 bayt, `sha256:f7389822…6409db`.
- Bu çalışmada `kaynak/*`, etiketler ve yayınlar değişmedi. Geliştirme dalına normal commit ve push yapıldı. `ana` dalında yalnız `surum-yayimla.yml` 2.1.16'ya sabitlendi (yayın değil).

## Commit'ler

| Commit | Ne |
|---|---|
| `26a46afb` | Dx11wDx12SC::Release: kopya kuyruğu beklenir, `_fgSwapChain` XeFG'den önce bırakılır (upstream #1296) |
| `e6266ff7` | `proxy_dxgi.cpp`: D3D10/D3D11 yakalama kopyaları predicate'siz; `smooth_lock.py` ve `fg-korunan.txt` yeni onaylı aralıklarla |
| `8b872e1d` | `GoruntuKoruma.h`: ton ve renk eşleme (Grid, Cells, Apply), `gen_nr_guard.ps1`, `gpu_ref.py`, `warp216.py`, CI adımı |
| `54ec23df` | Config, menü, Present: tek ayar, taşıma, Frame Reuse uyarısı; i18n; testler |
| `48af60ba` | Sürüm 2.1.16: `resource.h`, paket ve kurucu başlıkları, `OKU.md`; tam paket 2.1.15 ile karşılaştırılıyor |

## Ton ve renk eşleme: nasıl çalışıyor

Ayrıntı: [araştırma](../../arastirma/renk/seviye-esleme/README.md#2116-ürüne-alındı-ton-ve-renk-eşleme).

1. **Grid.** 32×32 piksellik her karo için bir iş grubu. 16×16 örnek, yarım çözünürlükte (2×2 doğrusal ortalama). Her örnek 10×10 piksellik komşuluğun ortalaması, böylece NR'nin ince ayrıntısı farka karışmıyor. Örnekler oyun karesinin düzlüğüyle ağırlanıyor. Kare − NR OKLab farkı 16 parlaklık seviyesine tamsayı toplamlarla ekleniyor.
2. **Cells.** Her karonun toplamına sekiz komşusunun toplamı ekleniyor, sonuç önceki karenin hücreleriyle yarı yarıya karışıyor. İlk kare, sahne kesimi, geçersizleştirme, boyut değişimi ve eşlemesiz kareden sonra hücreler baştan kuruluyor.
3. **Apply.** Piksel, kendi konumunda ve kendi parlaklığında hücreleri okuyor. Seyrek hücreler 8 sahte örnekle sıfıra çekiliyor. Düzeltme × güç, NR'nin cevabına OKLab'da ekleniyor. Bu adım açıkken eski siyah ve parlak adımları çalışmıyor.

Kaynak kullanımı ve hatalar:
- Hücreler `u6`'da tutuluyor: önceden kullanılmayan, null olan görünüm. Biçim R32_FLOAT; bu biçimin tipli yüklemesi her D3D12 aygıtında var.
- Güç `pad1` alanında taşınıyor.
- Programlar ilk kullanımda oluşturuluyor. Oluşturulamazlarsa yalnız eşleme kapanıyor (günlüğe bir hata satırı yazılıyor); korumanın geri kalanı çalışıyor.

## Testler ve kanıt

**CI çalışması [50422969856](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50422969856), commit `48af60ba`: bütün işler başarılı.**

| İş | Sonuç |
|---|---|
| `testler` (Linux) | Başarılı. 32/32 birim ve kaynak testi, kilit (142 dosya, 17 onaylı fark), case218, nr_menu218, bridge213, guides214 ve diğerleri |
| `build` (Windows) | Başarılı. OptiScaler, 32 bit köprü, gömülü gölgelendiriciler (Grid ve Cells dahil) |
| `hareket` | Başarılı. guard_changes214: çalışma zamanı HLSL = gömülü bytecode |
| `renk-sahne (1440)` | Başarılı. warp.py (sahne seçenekleri kapalı: 2.1.3 ile aynı RGBA), quality211–213, halo, sdr10_213, **warp216** |
| `renk-sahne (2160)` | Başarılı. guard214: bütün ara tamponlar 2.1.13 ile bit bit aynı (D3D12 debug katmanı) |
| `open-runtimes` | Başarılı |
| `tam-paket` | Başarılı. 2.1.15 tam paketiyle: 2.468 → 2.468 dosya; 2.455 aynı, 13 değişen (beklenenler); `dlssnr-amd/` ve kare üretimi dosyaları birebir aynı; INI yalnız sürüm satırında farklı; kurucu testleri x86/x64 geçti; 4 bozuk paket reddedildi |

**WARP (warp216, ürün başlığı, CPU referansına karşı).** 643×367 ve 2560×1440, %100 ve %50, dört kayan kare:

| | Fark |
|---|---|
| En büyük fark | 0,125 kod |
| Ortalama fark | 0,044 kod |

Bu fark tamamen FP16 çıktının kesilmesinden geliyor; yerel benzetimde aynı sayılar çıktı. Eşleme NR'yi ortalama 2,9–3,2 kod (%100) ve 1,5–1,6 kod (%50) düzeltti. Eski sahne adımları da istendiğinde baytlar değişmedi. Hale ile ve kapsam değişiminde çıktı sonlu kaldı.

**Yerel (lavapipe, Vulkan).** Gölgelendirici DXC ile SPIR-V'ye derlendi; 643×367, 1919×1081 ve 2560×1440 boyutlarında, üç kayan karede `gpu_ref.py` ile karşılaştırıldı. En büyük fark 0,002 kod. Başlangıç hücreleri NaN ile dolu bırakıldı; sıfırlanan karede bu değerler sonuca etki etmedi.

## Simülasyon özeti (1440p)

Oyun karesine göre fark. Tam tablolar [araştırmada](../../arastirma/renk/seviye-esleme/README.md#1440p-sonuçları-degerlendir216py).

| Sahne | Ham NR | 2.1.15 siyah + parlak | Eski ton + renk sadakati | **Ton ve renk eşleme %100** |
|---|---|---|---|---|
| WaW sis: siyah taban / gölge / doygunluk | −8 / −2,16 / +%9,4 | −3 / −0,90 / +%9,3 | −1 / −0,16 / +%0,2 | −2 / −0,30 / %0,0 |
| CoD2 gri dış: orta / parlak / doygunluk | −4,82 / −10,96 / −%19,2 | −4,50 / −4,07 / −%14,1 | −0,02 / −0,01 / %0,0 | −0,52 / −0,08 / −%1,1 |
| NR ayrıntısının kalan oranı (6 sahne) | 1 | 0,75–0,98 | 0,98–1,00 | 0,98–0,99 |
| Kamera hareketinde düzeltme değişimi, p99 (3 sahne) | — | — | 0,96–2,29 kod | 0,18–0,39 kod |

Eski sadakat durağan karede biraz daha iyi sayılar verdi. Buna karşı:
- Koyu zemin üstündeki küçük parlak ayrıntıyı (HUD yazısı) +1,6 ile +5,9 kod parlatıyor.
- Hareket ederken 4–8 kat daha çok kayıyor.

Bu yüzden menüde kalan ton ve renk eşleme oldu.

## Yapılmayan testler

- Fiziksel GPU yok: ton eşlemenin RX 9070 XT'deki GPU süresi, FPS, kare süresi ve gecikme etkisi ölçülmedi.
- Oyun içinde denenmedi: World at War, Call of Duty 2, Black Ops II ve Space Marine'de ton eşleme, menü taşıması, Frame Reuse uyarısı, #1296 (pencere/çözünürlük değişimi, kapanış) ve predication koruması.
- Gerçek NR çıktısıyla karşılaştırma yok: simülasyondaki NR yapay (WaW/CoD2 günlüklerine göre ayarlı).

## Açık riskler

- **Gerçek NR farklı davranabilir.** Dokulu koyu bölgelerde (düz örnek az) düzeltme zayıf kalır. Aynı karoda aynı parlaklıkta farklı renkli iki malzeme renk düzeltmesini paylaşır. Ani ışık değişiminde hücreler bir iki kare geriden gelir.
- **Kendiliğinden açılma.** Sahne siyahı veya parlak renk açık olan kullanıcılarda güncellemeyle ton eşleme %100 açılır. Bu ayar oyunda denenmedi. Sorun görülürse kaydırıcı düşürülür ya da %0'a çekilir.
- **Eski kod.** Eski koruma yollarının kodu bir sürüm daha duruyor. Ürün onları açmıyor. Ton eşleme oyunda doğrulanınca silinecek.
- **Kilitli dosya değişti.** `proxy_dxgi.cpp`, depo sahibinin onayıyla değişti. Aralıklar `smooth_lock.py`'de kayıtlı; geri alınınca dosya 2.1.12 hâline birebir dönüyor.

## Önerilen oyun testi (depo sahibi)

1. World at War, Call of Duty 2 ve Black Ops II'de NR açıkken: **NR › Model › Lemmylevni görüntü koruması (eski oyunlar) › Ton ve renk eşleme**. %0 ile %100 arasında gidip gelin. Kararmış siyahlara, orta tonlara ve renge bakın; HUD yazısı ve parlak kenarlarda parlama olmamalı.
2. Aynı yerde NR kapalı ve açık iki ekran görüntüsü alın. Gerçek kare çifti, simülasyonun yerini alacak en güçlü kanıt.
3. `OptiScaler.log` gönderin. LemmySDR satırları artık `levelMatch=` alanını da yazıyor; NR GPU süresi eşleme açıkken ve kapalıyken karşılaştırılabilir.
