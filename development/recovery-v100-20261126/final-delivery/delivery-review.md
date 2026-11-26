# Lemmylevni 1.0 — son teslim incelemesi

**Sonuç: GEÇTİ.** Tamamlanmış makbuzlar, kanıt dosyaları ve nihai arşiv salt okunur olarak karşılaştırıldı. Yeni test çalıştırılmadı; kaynak, paket ve önceki kanıt hazırlığı değiştirilmedi.

## Teslim kimliği

- Ürün: **1.0**, NR dahil.
- Kaynak, binary ve kurulum kaynağı: `caadef6a691b1e7758b3612127760f76db24d363`.
- Git ağacı: `636e511f7ed071f789bfbf7324652143b2944f0d`.
- Kanonik kaynak SHA-256: `37f61ea008aaff0a9a5fe79b7c4fa32707cab3d0fe067a22a0efd46d84fbeb00`.
- Derleme/paketleme öncesi ve sonrası kaynak kimliği eşit: 9,420 dosya, 492,674,550 bayt, 267 commit; tam geçmiş.
- Arşiv: `Lemmylevni-1.0-NR-Dahil.zip`, **517,590,435 bayt**.
- Gerçek arşiv baytları yeniden okunarak bulunan SHA-256: `530a5cc047f62800e7becc496bb2ee840de2e563da8a1779825ab08c9029d116`; iki teslim makbuzuyla eşleşiyor.
- Açılmış ürün envanteri: **1,963 dosya**, **859,811,391 bayt**.
- Paket manifest SHA-256: `a9abc9e23b2d0873c1d9356eb781fdea9648932dfcf5e29c38c0390df7115468`.
- Kritik mühür SHA-256: `f72fb0e24183295373b28f71410642a940056984c2831cde11e72dd74038ba0e`.
- Dosya envanteri SHA-256: `a763765b935297447ba77d73bf8ce17839d990c185461a2819d8561e6f2b9a0c`.

PE sürüm makbuzu gerçek kabul edilmiş OptiScaler.dll için ürün sürümünü `1.0.0.0`, ürün metnini `1.0 final`, upstream dosya sürümünü `10.0.0.1` olarak kaydediyor. DLL: 36,366,336 bayt; SHA-256 `e5babf692d2a1a00edcd525593a1426de3bd7634a1e5e9b95d40873bc09c9093`. Kaynak/binary/installer kimlikleri ve yaşam döngüsü paket kimlikleri tutarlı.

## Gerçek kurulum sayımları

| Kayıt | Koleksiyon | Komut | Çıkış 0 | Beklenen ret |
|---|---|---:|---:|---:|
| main_matrix | `commands` | 82 | 60 | 22 |
| x64_lifecycle | `commands` | 9 | 9 | 0 |
| x86_lifecycle | `commands` | 5 | 5 | 0 |
| x64_settings_retry | `phases` | 4 | 4 | 0 |
| x86_settings_retry | `phases` | 4 | 4 | 0 |
| **Toplam** | | **104** | **82** | **22** |

Ana matriste **34 değerlendirilen vaka** var: **30 uygulanabilir**, **4 aynı bayt nedeniyle uygulanamaz (N/A)**. 22 sıfır olmayan dönüşün tamamı `exit_code=1` ve başarılı `rejected_before_write` vakasıyla eşleşiyor. Beklenmeyen hata yok. N/A adları: `mixed-host`, `mixed-proxy`, `mixed-d3d9-proxy`, `mixed-opengl-proxy`. Bunlar çalıştırılmış ret komutu sayılmadı.

104 sayısı ana matris, mimari yaşam döngüleri ve ayar tekrar denemelerinin toplamıdır. Ayrı başarılı INT4 argüman doğrulaması, 16 kaynak ayrıştırması ve 42 CPU iş akışı bu toplama eklenmedi.

## Önceki 2.3.8.2 ile geçiş

Teslimin sabit önceki paketi **2.3.8.2**, kaynak `0971c53f3e23ab6bd5cbc286b2601902d38264e5`, kritik mühür `55fc979f522b2b3c852c4ddf39c19268f885ad581cdb0181e26e767884e26e2f`. x64 ve x86 yaşam döngüleri ile ayar tekrar denemeleri aynı önceki paket kimliğini kullanıyor. Ayar aşamaları `install-previous → upgrade → retry → rollback`; kaydedilen sürümler `2.3.8.2 → 1.0 → 1.0 → 2.3.8.2`, kaynak ve mühürler de aynı sırada doğru kimliğe dönüyor.

**Sayım ayrımı:** Genel 34 vakalık ana matris tarihsel **2.3.1** tabanını kullanıyor (`53b9e562554b82da8e551e7a71b0ae05b99b976a`). 2.3.8.2’den geçiş kanıtı ayrı x64/x86 yaşam döngüsü ve ayar kayıtlarıdır. Ana matrisin 82 komutunun tümü 2.3.8.2 yükseltmesi diye tanımlanmamalı.

## Doğrulama kapsamı

- Tamamlanmış yerel derleme makbuzu: **7 native rol, 42 CPU iş akışı grubu, 16 PowerShell kaynak ayrıştırması**, hepsi geçti.
- Gerçek PowerShell işlemleri Linux ortamında yürütüldü; Windows hedefli paket dosyaları ve çalıştırılmayan sentetik oyun PE dosyaları kullanıldı.
- **Windows işletim sistemi, fiziksel GPU, NeuralHub çalışması ve oyun çalıştırması yok.** Paketleme ve derleme makbuzları oyun içi FPS, gecikme, görüntü kalitesi veya gerçek NR/MFG görüntü başarısı kanıtı değildir.
- NR modeli dahil: `nvngx_dlssnr.dll` 310.9.16.0, x64, 266,424,944 bayt, SHA-256 `2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f`. Makbuz otomatik veri yolu ve geçerli mevcut NR kaydı bulunmama koşulunu koruyor; ilk kullanımda ağırlık çıkarma işlemi var.

## Önceden hazırlanmış kanıt dizini

`/workspace/scratch/a6603569f7b9/release-work/evidence-v100` mevcut. `BUILD-INVENTORY.json` **3,122 dosya / 14,202,647 bayt** tanımlıyor; envanterin kendisiyle toplam **3,123 dosya** bulunuyor. Listelenen bütün boyutlar ve SHA-256 değerleri eşleşti; eksik veya beklenmeyen ek dosya yok. Hazırlık derleme/kaynak/inceleme kapsamı için tamamlanmış. Kendi kapsamı gereği son paketleme kanıtlarını içermiyor; teslim sahibi bunları ayrıca eklemeli. Bu incelemede hazırlık dizinine dosya eklenmedi, kopyalanmadı veya değişiklik yapılmadı.

## Kabul edilen kayıtlar

- Son kabul: `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/package-execution.json`.
- Teslim makbuzu: `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/delivery/delivery-receipt.json`.
- Ana matris: `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/installer-evidence/results.json`.
- Mimari yaşam döngüleri: `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/x64-evidence/results.json` ve `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/x86-evidence/results.json`.
- Ayar tekrar denemeleri: `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/x64-evidence/settings-retry/results.json` ve `/workspace/library-files/lemmylevni-v100-a6603569f7b9/resume-01/x86-evidence/settings-retry/results.json`.

Ana paket dizinindeki ilk yarım kalmış çalışmanın sonuçları kabul sayımına eklenmedi. `resume-01` doğrulanmış mevcut derlemeyi kullanıp tam matris, iki yaşam döngüsü ve finalizasyonu başarıyla tamamladı.

**İnceleme bulgusu:** 0 kritik/önemli tutarsızlık. 35 makbuz ve envanter karşılaştırması uygun. Bu karşılaştırmalar yeni ürün testleri değildir.
