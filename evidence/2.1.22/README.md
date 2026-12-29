# 2.1.22 doğrulama kaydı

**[Lemmylevni-2.1.22-Tam-Kurulum.zip](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.22/Lemmylevni-2.1.22-Tam-Kurulum.zip)** · 392.057.798 bayt · [Latest olarak yayımlanan sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.22)

[Ürün kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.22)

[Ana testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) · [İzole deneyler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541180871) · [Yayın doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029)

Arşivin SHA-256 özeti `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759`

[Görevler ve GitHub kayıtları](GITHUB-GECMISI.md) · [Çalışma dizini](../../DAL-ENVANTERI.md#çalışma-dizini)

## Kapsam

Bu sürüm yazılımsal doğrulamadan geçti. RX 9070 XT üzerinde Cronos ve Call of Duty 2 oyun testleri, gerçek FPS ve girişten ekrana gecikme ölçümleri yapılmadı.

Sade ölçümleri yazılımsal Vulkan ve denetimli bir ağ benzetimi kullanıyor. Silver Optimized kullanıcı ağırlıkları, gerçek oyun görüntüsü ve Where Winds Meet açılışı ölçülmedi. Donanım hedefleri ayrı duruyor. Önceki deney belgeleri kendi tarihlerindeki koşulları anlatıyor. Bu sürümün yayın kararı aynı kaynak kaydındaki yazılımsal sonuçlara dayanıyor.

## W3 ve görüntü karşılaştırması

[İlk hata](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52421495402/job/162158347362) ikinci soğuk başlangıçta, mod 3 ve kare 0 gönderilirken meydana geldi. Yığın sistem WARP modülündeydi. Ayrı süreçlerle yol 2 izole edildi. Bu yol yalnız testte kullanılan birleşik E filtresiydi. Windows Server 2022 sistem WARP 10.0.20348.5756 ile yalnız E’nin doğrudan çalışması da 20 denemede 7 kez çöktü. Aynı ikili ile imzalı Microsoft WARP 1.0.23 sürümünde bu 20 denemenin tümü geçti. Bunun WARP içindeki hangi kod satırından kaynaklandığı belirlenmedi. Bekleme, ayırıcı, filtre, derleme ve doğrulama deneyleri [W3 kaydında](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/W3.md) bulunuyor.

| Son adayda yeni süreç ve aygıt | HLSL | Gömülü DXBC |
|---|---:|---:|
| Windows Server 2025 · eski kontrol ve aday, normal ve ASan, sistem ve imzalı sürümler, 3 tekrar | 24/24 | 24/24 |
| Windows Server 2025 · ayrı ve ters sıralı yol denemeleri, iki sürücü | 34/34 | 34/34 |
| Windows Server 2022 · imzalı sürüm, tam dizi, eski ASan kontrolü ve normal aday | 20/20 | 20/20 |
| Windows Server 2022 · sistem sürümü, E hariç 0, 1 ve 3 yolları, doğrudan mod 3 | 20/20 | 20/20 |
| **Toplam** | **98/98** | **98/98** |

Eski Windows sistemindeki sürücünün kendisi değiştirilmedi. Tam dizide her iki kaynak türü ve bütün modlar, D3D12 Agility 1.615.1, hata ayıklama katmanı ve GPU tabanlı doğrulamayla çalıştı. Önceki zaman aşımında tamamlanmayan denemeler bu sayılara dahil edilmedi. Test sürücüsü ve birleşik E deneyi kullanıcıya yüklenmez.

Sade için üç kaynak kaydıyla aynı girişler kullanıldı. Her karşılaştırmada 1,00, 2,00 ve 3,00 için 240'ar kare vardı. 2,00’da 128 × 72 × 240 = 2.211.840 piksel konumunun tamamında RGBA ve alfa eşleşti. Ağ çağrıları, yeniden başlatmalar ve ağ girişleri de eşleşti. Üç güçteki tam kayıt özeti `bd07909d1c7170d2a4978d5623a8bf8ed66886a0a4dd47ee26e57e93f88f5e0f`.

## Kullanıcıya yansıyan davranışlar

| Önceki sorun | Uygulanan değişiklik ve son sınama |
|---|---|
| Sabit 2× için tek üretim veya tek tamamlanma yeterli görünebiliyordu | Gerçek, üretilen, sunulan, gösterilen ve tamamlanan kareler ayrıldı. Kontrol kabul edildi. Eksik #503 tamamlanması ve eksik XeFG üretimi reddedildi. Üç 500 ms ekran takılması ile seyrek ve tekrarlı kanıtlar da reddedildi. |
| CoD2 çözünürlük geçişinde sonuç kaybı | Profil anahtarı geçiş anında tekrar denetlendi. Benzetimde 0/137 ileri ve 0/141 geri kayıp, 624 + 192 profilde doğru kurulum, 272 iptal ve 408 zamansal başlangıçta sıfır kayıp. |
| DX11 ters derinlikte eski kare etkisi | #503 yalnız doğrulanmış yönü kullanıyor. İki doğru yönde yaş 0, yanlış yönde 3. |
| OpenFG kaydı ile etkin oturum karışabiliyordu | Tercih ve oturum ayrıldı. 64 kayıt turu ve 30.720 pasif çizimde istenmeden değişen tercih yok. Eski ve eksik FPS örnekleri ayrıca sınandı. |
| #503 için eksik bağımlılık belirsizdi | Zamansal geçmiş ve birlikte görülen engeller iki dilde sınandı. Ortak durum yayınında 50.000 yazma ve okuma yapıldı. |
| Kişi modeli, ten gücü ve pozlama durumu karışıyordu | Eksik dosya, sıfır etki, maske ve otomatik değer ayrıldı. 1.280 ten denetimi ve 100.000 kapalı kişi koruması çağrısı sınandı. |
| Geciken veya iki kez değerlendirilen kare güncel sayılabiliyordu | Kayıt, gönderim ve sonlanma ayrıldı. 1.000 geç komut listesi, yinelenen değerlendirme ve iptaller sınandı. |
| Kalıcı #503 hatası yeniden kullanımı engelliyordu | Kalıcı hata, geçici meşgul durumundan ayrıldı. Reset, son bırakma ve 1.024 karelik kontroller yapıldı. Yinelenen çağrılarda 1.000 değerlendirmenin 999'unda geçmiş kullanıldı. |

### Kuyruk, gecikme ve CoD2

[XeFG ve gecikme denemeleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277/job/162559107534) bekleme ve uyandırma kararlarını yapay saatle sınadı. Yanıtı hemen tüketen ve önceki yanıtı yanlış anda başlangıç alan iki bozuk kontrol reddedildi. Etkinleştirme, kapatma, aygıtın bırakılması, devam ve on karelik koruma denetimleri geçti. [Zamanlama kaynak denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277/job/162559107469) ile birlikte XeLL, FPS sınırı ve sabit çarpan davranışları korundu. Ek karşı örneklerde 25.200 erken deneme engellendi, 15.120 zamanında yeniden deneme ve 5.040 takas zinciri yenilemesi doğrulandı.

**CoD2’de iki ayrı ölçü var.** 137 + 141 geçişte güncel NR sonucunun bulunması, her karenin zamanında görüntüleneceğini göstermez. A → B → A sıfırlamasında altı yapay zamanlama düzeninin beşinde tek kare 6,6–7,0 ms geç kaldı. Bu testte sonraki karelere yayılan bekleme görülmedi. Bu yüzden gerçek oyundaki kısa takılmaların bütünüyle giderildiği söylenemez.

## Sonradan bulunan hatalar

- [4K doğrulama kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52531941861/job/162527371928) renk testinde 1358 kodlu bir D3D12 kaynak durumu hatası verdi. Testte bağımsız iki ölçüm ayrı gönderimlere alındı. Geç bağlama ve aynı listedeki koruma sırası korundu. Ürün renk kodu değişmedi. Kaynak ve gömülü yolda her biri 146 karşılaştırma, kapalı kontrol ve 306 doğrulanmış gönderim tamamlandı.
- İlk kullanım denetimi yalnız eski Boiling kaynağını tanıyordu. Şimdi iki kaynak ayrı doğrulanıyor ve değişiklik tersine çevrilerek eski özet de isteniyor. W3, önceki kodu kendi DXBC programıyla sınadı.
- Kurulumda değişken proje belgesi yerine 2.1.19 ve 2.1.21 ile aynı lisans belgesi kullanıldı. İki INI denetimi sürüm, artık kullanılmayan ManualInputPolling satırı ve açıklama farklarını ayrı ayrı doğruluyor. 519 etkin ayar aynı sırada korundu. Her doğrulayıcı dört geçerli şablonu kabul etti ve 2.152 kusurlu şablonu reddetti.

## Yeni uyumluluk çalışmaları

- Kamera ve derinlik hesabı iki derlemede 611'er örneği geçti. 65.536 kare yuvasında eşleşme doğruydu. 26.596 konum denemesinde sapma olmadı. Geçersiz 24 bölgenin hepsi reddedildi.
- DX12'de kuyruk ile komut listesi bırakılırken aynı kilide geri girilebilen iki yol düzeltildi. 100.000 olayın tamamı referansla eşleşti.
- Optimized kurtarma zaten vardı. İki modelde RAM ve VRAM yetersizliği, çözünürlük değişimi, yeniden deneme ve ilk boyuta dönüş sınandı.
- NvngxFFX renk ve bölge dönüşümünde HLSL ile gömülü programdan toplam 12 geri okuma yapıldı. Siyah bantlar, konum, kanal sırası, sRGB, alfa, HDR, derinlik ve hareket sınandı. WARP sıfır uyarı ve sıfır hata verdi.
- OpenSR 0.1.6'nın gerçek DLL'sinde D3D12 ve DXGI ilk kullanıma ertelendi. Altı bozuk örnek reddedildi. 0.1.7 ACO dağıtımı dahil edilmedi.
- XeLL için 24 sıralamada Final Fantasy XVI'ya özgü üç fark bulundu. Mevcut davranış korundu. 2.048 yuva denetlendi. Bunlar giriş gecikmesi ölçümü sağlamaz.
- Her iki mimaride özel profillerin üstüne yazılması ve kaldırılması sınandı. Yanlış sahiplik belgesine eklenen ve özeti gerçekten eşleşen özel dosyalar da korundu. [Paket bulguları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/TEMIZLIK.md) eski INI ve lisans belgesi farklarını açıklar.

## Boiling ve #503 iş yükü

Aynı örnek için komut listesine kaydedilen işler aşağıdadır. B−A ve D−C birer ek hesaplama çağrısıdır. İş yükü artışı FPS kazancı olarak yorumlanamaz.

| Seçim | Hesaplama çağrısı | Kaynak görünümleri (SRV / UAV) | Durum geçişi | Kuyruk sinyali |
|---|---:|---:|---:|---:|
| A · İkisi de kapalı | 0 | 0 / 0 | 0 | 0 |
| B · #503 | 1 | 4 / 0 | 4 | 1 |
| C · Boiling | 2 | 3 / 0 | 8 | 1 |
| D · İkisi ayrı açık | 3 | 7 / 0 | 12 | 1 |

### Codex’in Boiling çalışması ve son değişiklik

- [İlk uygulamada](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/90f4ec11ac3a35ef10c643c2fa4146f57e991b02) titreşim filtresi iki geçişle eklendi. Güç 0 ise filtreye ait hesaplama, yeni tahsis ve sinyal yok. [13 sahne × 5 ayar deneyinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/DENEYLER.md) güç 0,20 iken sabit duvardaki zamansal fark 0,0047953’ten 0,0037995’e indi. Tam güçte hareketli kenarda iz ve tel deseninde kontrast kaybı görüldü.
- [Ön derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa) Boiling’in Prepare ve Filter programlarını da kapsıyor. x64 sürümünde dört kaynakta toplam 12 programın ilk kullanımda derlenmesi önlendi. Kaynak ve işlem hattı nesneleri hâlâ çalışma zamanında oluşturuluyor.
- [Önceki maliyet düzeltmesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/c6aead1359b7fe263aed944c6d562509cc60e36f) ile C durumunda kaynak tanımı sorguları 17 → 3, tanımlayıcı kümesi sorguları 3 → 0. Boiling’in iki GPU geçişi ve komşuluk işlemleri o aşamada değişmemişti.
- [Son Boiling değişikliğinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/11a5d278aed920e254f62291602d3185a2dbb6f1) aynı kaynaklar ve geçmiş yönüyle sekiz yuva dolduktan sonra C için kare başına görünüm yazımı 11 → 3, bariyer çağrıları 8 → 3. Sekiz gerçek geçiş ve sırası korundu. D için yazımlar 15 → 7, çağrılar 10 → 5, geçişler 12. Girişler her defasında bağlanıyor.
- Tam geçmişli 8×8 grupta üç dokudan yapılan mantıksal okumalar 2.880 → 396 ve Filter renk dönüşümleri 640 → 100. 3.168 baytlık paylaşımlı bellek ve grup içi eşzamanlama kullanılıyor. Geçerli hareket örnekleri çok azsa ön yükleme ek maliyet oluşturabilir. Altı özel dokunun nominal alanı değişmedi. Eş boyutlarda 1440p için 154,69 MiB, 4K için 348,05 MiB. Gerçek VRAM tüketimi ve bellek trafiği ölçülmedi.
- CPU denetiminde 2.772 senaryoda 31.770 grup, 764.640 piksel ve 852.462 dolgu konumu geçti. 131.072 çağrıda 995 tahsis hatası ve 11.568 iptal dahil 2.359.296 kaynak kimliği ve 1.221.882 geçiş sırası önceki uygulamayla eşleşti. Donanım sonuçları bu sayılara dahil değil.

İki seçenek bağımsız ve ilk kurulumda kapalı. [Laboratuvar karşılaştırması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GHOST-LAB.md) birleştirmeyi ayrıca değerlendiriyor. Fiziksel kartta gerçek FPS kaybı en çok %1, en yavaş %1 FPS kaybı en çok %2 ve P99 süre artışı en çok %2 hedefleri ölçülmedi.

## Yayın sonrası ek sınamalar

[Ek testlerin güncel durumu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52561062029). İlk 26 iş ve indirme denetimi tamamlandı. Ek açılış, uzun süreli çalışma ve kurulum tekrarları ayrı kaydedilecek.

## Önceki iş emirlerinin kapsamı

- [Sahne ölçümü ve karşılaştırma çizgisi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/OLCUM.md), [geçiş seçimi, hale, HUD ve kayıt](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/MENU-TAM.md), [ortak durum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/ETKIN.md) ve [ten ayarları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/TEN.md) kullanıcıya görünen araçlardır.
- [XeFG sahne eşiği](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/XEFG-SAHNE.md) otomatik bırakılabilir. Dinamik çarpanın en az hedef düzeltmesi 1.080 senaryoyla denetlendi. 60 yük artışının 60'ında düşük çarpana dönüldü. Önceki denetim grubunda 36 olayda çarpan yüksek kalmıştı. Sabit çarpan ve gecikme davranışları ayrıca korundu.
- [Klasik CoD2 köprüsü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/COD2.md), [ilk kullanım](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GECISLER.md), [başlangıç ve hata kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/KARARLILIK.md), [ACO kurtarma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/ACO-KURTARMA.md) ve [OpenSR, OpenFG, Vulkan](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/RUNTIME.md) ayrı denetlendi.
- [#502 incelemesinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/JANBLADE-502.md) eşdeğer zamanlama hatası gösterilemedi. Genel yaş sınırı artırılmadı. #500 ve #501 ile örtüşen önceki önlemler ikinci kez eklenmedi. [#503 iş yükü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GHOST-HIZ.md) ve [okuma sayıları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/GHOST-TRAFIK.md) fiziksel FPS ölçümü sağlamaz.
- Sade V4, Superior Scaling, Daniel, OpenRR ve kişi modelinin ağırlıkları bu paketle gelmiyor. World at War'da patlama sonrası NR, Cronos'taki kare süresi sıçramaları ve OpenFG'nin çarpan başına gerçek gecikmesi oyun içinde ölçülmedi.

## Kurulum ve paket boyutu

[Windows paket testinde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277/job/162588674058) 62 kasıtlı bozuk paket reddedildi. İndirilen ZIP ayrıca hedef mimarisi değiştirilmiş iki dosya, eksik iki model, geçersiz özet ve hatalı özet içeren altı ayrı kopyayla sınandı. Özgün arşivin SHA-256 özeti testlerden sonra aynı kaldı.

| Önceki risk | Sonuç |
|---|---|
| Türkçe Windows’ta SHA256SUMS.txt denetimi bazı geçerli satırları reddediyordu | Windows PowerShell 5.1’de tr-TR ve en-US geçti. World at War’ın x86 DX9 kurulum, güncelleme, onarım ve kaldırma sırası ayrıca geçti. |
| Eski kayıt, yeni ayar veya başka bir modun dosyası kaybolabilirdi | 2.1.19, 2.1.20 ve 2.1.21’den yükseltme, kaldırma ve yeniden kurulum sınandı. Ayarlar, kayıtlı oyunlar ve diğer modlar korundu. |
| Önceki test paketinden geçerken eksik model veya yarım işlem kalabilirdi | decfce1 sürümünden ve aynı sürümden yeniden kurulumda x86 ve x64 için geri alma, eksik model onarımı ve kaldırma geçti. Yanlış sahiplik kaydına rağmen x86’da altı, x64’te üç özel dosya korundu. |
| Aynı kaynağın farklı kopyaları paket boyutunu artırıyordu | 2.1.21’deki 2.004 arşiv üyesi 1.337’ye indi. Açılmış boyut 797.933.525 bayttan 721.759.414 bayta düştü. NR için kullanım dışı 1.531 dosyanın mantıksal toplamı 204.305.821 bayt. Bunun yalnızca bir bölümü önceki ZIP’te fiziksel yer tutuyordu. |

İndirme oluşmadan önce Windows derlemesinin 833 dosyası, çalışma zamanlarının 501 dosyası ve 2.1.19 kaynaklı iki modelin sabit özetiyle beklenen liste ayrı hesaplandı. ZIP geldikten sonra 1.336 içerik dosyası ile SHA256SUMS.txt dahil tamamı bu hesapla eşleşti. CRC, yinelenen dosya adı, yol, sürüm ve mimari denetimleri geçti. Small için 52, Silver için 70 Optimized kaydı ve 88 farklı ACO kaydı dahil RDNA 4 grubunda 232 dosya özeti doğrulandı. Bu kayıtlar kişisel modelle yapılmış oyun içi ölçümler değildir.


## Üç ayrı inceleme

### 1 · Kullanıcı işlemleri ve durum geçişleri

Tohum `221221` · Codex ve bağımsız menü incelemesi

2,85 ve 3,00 sınırında 216’şar kayıt denendi. Geçici FG tercihi 432 kayıtta da Sade 2,00 veya kullanıcı alanlarını değiştirmedi. 70 dosya doğrulandı. Eksik ya da eski 13 kılavuz örneği reddedildi. İki INI denetimi 519 etkin ayarda her biri 2.152 kusurlu örneği reddetti.

| Test | Doğrulanan kayıt | Ham günlük SHA-256 |
|---|---|---|
| `audit_sequence` | PASS source audit | `167899c6478e4f164b07579ca80878ac3626c0532142d6759738eafa54d437bc` |
| `menu_routes222` | No-input draws 30720 unexpected mutations 0 | `24147722a549f875412781627773a5bd47bc686a16fda72cee649dbf1c41221f` |
| `menu_round222` | 64 cross/session round trips | `036bd6ff11d2102f0d7a2ffd5a6d3a81ce76e53d93748a137280854cd66f9d96` |
| `status222` | 50000 publications, 50000 reads | `1b7c894864586530731641736c260f3d8c85a09d2a4a8d44e8d7b7db2e06525c` |
| `skin222` | PASS 1280 skin controls, automatic vs zero | `3cb568e4fba0aa04dd436019bcca672ade07060b8c887d5489af5e287afa604b` |
| `dx9_reset222` | 4628 checks, 0 failures | `83bd175310ecbf6fa9b425dd714dbdd8060e0b4e36e9fd35f5bce3346f4642bb` |
| `foveation210` | missing=0/141 | `be809500146e988c69d80d4645cbeeb932ca14b4d85c8ad9840322a57e94ff73` |

### 2 · Kaynak ömrü ve hata enjeksiyonu

Tohum `222222` · Codex ve bağımsız kaynak ömrü incelemesi

7.680 iç içe gönderim, aynı adreste sıfırlama ve bırakma denendi. XeMFG için 10.080 ek senaryoda 25.200 erken deneme engellendi, 15.120 zamanında yeniden deneme ve 5.040 takas zinciri yenilemesi doğrulandı. Boiling için 131.072 çağrıda 11.568 iptal ve 995 tahsis hatası dahil 1.221.882 sıralı geçiş önceki sürümle eşleşti.

| Test | Doğrulanan kayıt | Ham günlük SHA-256 |
|---|---|---|
| `audit_sequence` | PASS source audit | `cef90aa3bf2953a69bc7225f1a9e51a6ba318975dc8f65e384292b21424799ad` |
| `nr_overlap222` | PASS NR overlap: refreshed completed work, resets, migration, lifetime, duplicates, 1000 late lists | `3499bc3cba09763895c44f41b08e999c55f0268d468163fee42a89ffd50c0838` |
| `memory213` | PASS memory213: 100000 alternated cancel/drain/retire generations | `274fb8d9e795795aec1c0fb733be202a084aabfd4f6cfd12e5cc4eb46d2ce6fd` |
| `boil_filter222` | PASS BoilFilter source, 1000 queue submissions | `8d796b27af9c747653027dd2ef162278bf71d7618b7d7b76d7fc4f1f745078d6` |
| `boil_pass222` | PASS BoilPass: 100000 disabled calls | `2a433d2d73642210919a8bbd4ce097a5a8585470b01dd3c81dad2d82fd187d2e` |
| `person222` | PASS person: 100000 cached probes, 100000 off | `b44ef1ed8e63d00dd3d0c446a2b14a8b1332cf25cb4f4db9a50731bc435d565a` |
| `age502` | PASS #502: 80 traces, 40 submitted once, 40 cancelled | `8af3d0a57dcaba9bff181f0d2c6d8b0ccfd3b3be87822049f4b3ab5d26a9090b` |

### 3 · Karşı örnekler, uzun çalışma ve kurulum

Tohum `223223` · Codex, bağımsız ölçüm ve kurulum incelemesi

1.800 fırsat içinde 2/3 ardışık ve 18/19 dağınık eksik kare ile 24 ayrı ve 48 birleşik örnek D3D yükünden bağımsız olarak ölçüm eşiklerini ayırdı. Kurulumda doğru özete sahip eski sahiplik kaydıyla özel dizin denetlendi. Ölçüm ve kurulumla ilgili 35 dosya doğrulandı. 512 geçerli ve 3.584 geçersiz girdi sınandı.

| Test | Doğrulanan kayıt | Ham günlük SHA-256 |
|---|---|---|
| `audit_sequence` | PASS source audit | `6cb2c1be0d269ae408a5b6964fdfb5083ac9eb17cbffbfb94001067c07236fdd` |
| `benchmark222` | NR omitted=290 intervals=9000 confirmed=8711 usable=0 | `e10340d562036fcad27375b0217a1eabc151b10a0928b73924cc7f40cd65b471` |
| `ghost503_runtime` | PASS #503 x64 old/new jobs, actual model and fallback, temporal history, real depth, SR and Present | `39920203c33f6860f4290329dc3ee17c76bfe4341770989376b90f944b78195b` |
| `depth503` | age=3 blend=0.468750 | `cb6dbf217c0c342a93814af7fa8942f9d646752aa5611ca464760d9cd232fc22` |
| `reuse217` | PASS reuse217: 57344 recordings, 2 uni modes | `d7a0346953f2b4e962390d4b0414f43b069563da018428b03a8f18b411ab069e` |
| `../lab222/fps/test_measure` | OK | `dd9a9044bbd19ae123a476b578d8b8c71826b567af0423589f4677e899ef6862` |

## Paket kimliği

İki ürün koşusunun da ilk denemesi başarılı. İş akışı, derleme ve deney kimlikleri, dosya özeti ve ham günlükler yayımdan önce tekrar okundu. 1.337 dosya birebir karşılaştırıldı. İki dağıtım modelinin özeti, kurulum betikleri ve ikili dosyaların mimarileri denetlendi. ZIP, taslaktan ve herkese açık indirme bağlantısından yeniden indirildi.

| GitHub çıktısı | Kimlik | SHA-256 |
|---|---|---|
| Windows derlemesi | 18154209908 | `ac1f73c0604b065da2f0ecb2d1abbc819d81e45e930b82cb9ef1a25db3217519` |
| OpenSR ve OpenFG | 18153099441 | `277b47f294bde074f0f098b741e75f5df56b7a68d0fb8919b9ee9b7b4469fd50` |
| Üç turun ham kayıtları | 18154918025 | `560e4bad2224806f0c56bbe7bdd1e8508fc9e20881e621a403186e687e5ac36f` |
| Tam kurulum | 18159712774 | `5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759` |

SHA256SUMS.txt özeti `244c68677e29b20adddaeda438fd06546c4296a219a3157c4e3b91fbf3ad56b1`

[Kod ve önceki bulgular](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/README.md) · [Sekiz düzeltme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/SEKIZ.md) · [Oturum ve ölçüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/OTURUM-VE-OLCUM.md) · [Yedi madde](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/evidence/2.1.22/YEDI.md)

## Geçici derleme dosyaları

[GitHub bakım koşusu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52562263059/job/162632305236) 2.1.22 çalışma dalındaki 17 başarısız koşudan kalan 49 geçici derleme dosyasını kaldırdı. Toplam boyut 3.484.053.599 bayt. Her dosya için ad, kimlik, boyut, kaynak kaydı ve SHA-256 doğrulandı. Aynı türdeki daha yeni çıktıların başarılı 52541181277 koşusunda bulunduğu kontrol edildi. Son liste yeniden okundu.

[Silinen dosyalar ve korunan karşılıkları](gecici-dosyalar.tsv) yalnızca derleme, çalışma zamanı ve geliştirme ara dosyalarını kapsar. Hiçbir dal, etiket, sürüm, tam kurulum, araştırma veya test günlüğü silinmedi.
