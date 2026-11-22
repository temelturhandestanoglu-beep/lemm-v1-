# Lemmylevni 2.3.0 final — kaynak ve teslim kaydı

Son kaynak: `a0674f5098cbf20cd5b397abcad5d9c543c1c973`  
Kaynak ağacı: `8ff26438bf84fba914c7d16badcead78c9de30eb`  
C4 temel: `ed158614d479f67b24c8f9bcde73ad9cef3f46fd`

Bu GitHub commit'i teslim ve kaynak kurtarma kaydıdır. Asıl kaynak Git commit'i yukarıdadır ve bundle ile tam kaynak ZIP'inde taşınır; checkpoint repository'sinin commit kimliğiyle karıştırılmamalıdır.

## Teslimler

- [Lemmylevni-2.3.0-final.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-e20499fdfbbc8191b63b08f9ddfacc45_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Tam ürün — 347.284.719 bayt.
- [Lemmylevni-2.3.0-final-Kaynak.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-c44b64d1aae48191ad60955b048c4d65_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Tam kaynak ve Git geçmişi — 476.540.506 bayt.
- [Lemmylevni-2.3.0-Test-Kanitlari.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-b90f5dac96808191b28706a0330e45dc_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Test kanıtları — 67.731.254 bayt.
- [Lemmylevni-2.3.0-Surum-ve-Test-Raporu.md](https://chatgpt.com/library?file_id=libfile_fde3_f-eaa12412b71c819198d777b6fb064b0d_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Türkçe sürüm/test raporu.
- [Lemmylevni-2.3.0-RELEASE-MANIFEST.json](https://chatgpt.com/library?file_id=libfile_fde3_f-219df8ceb51c819185816ced56edd116_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Makine tarafından okunabilir sürüm manifesti.
- [SHA256SUMS.txt](https://chatgpt.com/library?file_id=libfile_fde3_f-1505e148a89881918d59fce27ea4219e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) — Dosya SHA-256 değerleri.

Bağlantılar proje sahibinin ChatGPT dosyalarıdır. Arşiv SHA-256 değerleri aynı dizindeki `RELEASE-MANIFEST.json` ve `SHA256SUMS.txt` içinde bulunur. SHA256SUMS teslim dosyalarına aittir; bu GitHub dizinindeki kaynak bundle'ına ait değildir.

## Tamamlanan doğrulama

- Son temiz kaynaktan altı Windows hedefi derlemesi geçti; kaynaklar derleme ve testler boyunca değişmedi.
- Gerçek tam CPU workflow'u: **31/31 grup**.
- Windows/WARP: **10 native depth + 6 actual-hook vaka**; **52 ham readback / 7.956 texel**. [Koşu 45038581871](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/45038581871). Koşunun kaynak commit'i `056f025`; ilgili 18 kaynak girdisi final ile birebir aynıdır.
- Yazılım Vulkan: Match **64 eşli konfigürasyon / 9.152 piksel**; continuity **50** benzersiz konfigürasyon; mevcut Smooth **10** koşul. Son kaynak eşlemesinde yeni GPU dispatch yapılmış gibi davranılmadı.
- OOM: **4 uzun iz / toplam 450.000 simüle kare döngüsü**, 408 kayıtlı olay; bağımsız 450.000 test veya gerçek GPU allocation ölçümü değildir.
- Gerçek PowerShell kurucu matrisi: **30/30 uygulanabilir vaka geçti**, **4 karşılaştırma C4 ile byte-identical olduğundan uygulanamaz**. Toplam **82 PowerShell komutu**; C4/paket girdileri değişmedi. Linux yürütme ortamı, gerçek geçici dosyalar ve çalıştırılmayan sentetik oyun PE'leri kullanıldı.
- Ürün ZIP'i: **2.208 dosyada** CRC ve üye hash denetimi. Kaynak ZIP'i: **8.748/8.748** Git dosyası, bayt/kip eşleşmesi ve temiz çevrimdışı restore; `git fsck --full --strict` geçti.
- Bağımsız paket incelemesi: **11 bileşen / 1.180 runtime yolu** korunuyor; üç INI C4 ile aynı. Katalogda değişen payload'lar core, NR runtime ve MFG DLL'leri.
- R1'in 28/31 CPU sonucu, stale fixture onarımları ve önceki native/kalibrasyon başarısızlıkları kanıt ZIP'inde ayrı korunur.

## Sürüm kapsamı

MFG Unlocker **1.7.2 / 1.7.2.19**; native derinlik sahipliği ve çift yakalama düzeltmesi; sürdürülen boşlukla sınırlı OOM toparlanması ve doğru retry telemetrisi; RenoDX kısmi görüntü temizliği; Agility normal dosya koruması; kuyruk/timing/Vulkan hata düzeltmeleri; aynı çözünürlükte F5 Match hesap azaltımı ve exposure texel-center düzeltmesi.

NR çözünürlüğü, model/kalite, Fast/Interleaved ve FG çarpanı varsayılanları değişmedi. Yeni FG/NR motoru, HUD yapay zekâsı veya NVIDIA'ya ait standalone XeMFG yolu AMD üzerinde doğrulanmış yeni özellik olarak eklenmedi. MFG lisans/NOTICE ve mevcut export/yükleme sözleşmeleri korundu.

**Fiziksel kabul açık:** RX 9070 XT, tam ürün DLL'inin oyuna yüklenmesi, özel Daniel modeli, oyun HDR/ghosting, FPS/1% low, gecikme ve VRAM kazancı ölçülmedi. `final` teslim kimliğidir; `stable_release_accepted=false` korunur. Native WARP, yazılım Vulkan ve CPU sonuçları fiziksel oyun kabulü yerine geçmez.

## Kaynağı geri kurma

Tam kaynak ZIP'i bağımsız Git geçmişi ve `restore.py` içerir. ZIP'i açıp yeni bir dizine geri kur:

```sh
python3 restore.py --out /yeni/bos/lemmylevni-2.3
git -C /yeni/bos/lemmylevni-2.3 rev-parse HEAD
git -C /yeni/bos/lemmylevni-2.3 fsck --full --strict
```

Mevcut doğrulanmış C4 deposu için `source-after-c4.bundle` alternatifidir. Önce temiz bir C4 kopyasında bundle önkoşulunu doğrula; sonra yeni bir dalda getir:

```sh
git bundle verify source-after-c4.bundle
git fetch source-after-c4.bundle HEAD
git switch -c release/lemmylevni-2.3 FETCH_HEAD
```

- Bundle: **336.650 bayt**, SHA-256 `d752f1c4c5711be87a257df32ab608c03ec1c28e9ba49f3dcd5c79a77aabf02f`.
- Sıkıştırılmış binary patch: **365.622 bayt**, SHA-256 `799872a5bac5686deabb19b6b603dc693b2cbddb3d6f534bd10f5bb91a8d718c`. Tam Git geçmişi için bundle/ZIP tercih edilir.
- Kaynak ZIP'i: SHA-256 `1792435d89162a7b0ee1f257f6797d95d1e0004598a81ab1852747b2650b6bfb`.

Tarihsel özel 2.1 ağacının erişilemeyen son bölümü ve iki tanı shader'ının özgün GLSL kaynakları bulunmuş sayılmaz. Mevcut doğrulanmış kurtarma tabanı ve shader başlıkları kaynak ZIP'inde korunur; `SOURCE-RECOVERY.md` köken sınırlarını açıklar.

## Bu dizindeki makbuzlar

`evidence/`: tam son CPU sonucu, final kurucu sonucu, kaynak arşivi incelemesi, bağımsız paket incelemesi, native/software final kaynak eşlemesi ve son teslim kapısı. Ham kaynak çıkarımları, Windows log/readback'leri ve önceki başarısız denemeler test kanıt ZIP'indedir.
