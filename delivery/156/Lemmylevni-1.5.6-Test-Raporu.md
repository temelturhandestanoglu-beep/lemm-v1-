# Lemmylevni 1.5.6 — teslimat ve test raporu

Tam ana paket ve kaynak kodu. Kaynak kimliği: `d534b7083ad0b2836b5a7cc6d2436064376d9678`.

## Değişiklikler

- ANR başlangıcında eksik olan resmi `nvngx_dlss.dll` taşıyıcısı eklendi; ANR V.B15, Streamline 2.14.16 ve VC++ x64 pakette. Streamline başlangıcındaki tekrar giriş engellendi. ANR ve XeMFG ayrı alternatiflerdir.
- BO2 gibi x86 → x64 yardımcı host kullanan yolda ANR/XeMFG seçimi için oyun/host işlemini koruyan canlı geçiş eklendi. Başarısız geçişte geri dönüş ve güvenli düz sunum var. Bu özellik tüm native DX12 oyunlarına uygulanmış değildir; gerçek işletim sistemi/sunum hataları yine yeniden başlatma gerektirebilir.
- NR için yapay sabit derinlik gerçek derinlik sayılmıyor. FG kapalıyken de köprü gerçek güncel derinliği yakalıyor.
- Interleaved seçimi ile gerçekten çalışan durum ayrıldı. Gerçek pass, motion/depth, reset ve kare bilgileri gösteriliyor; mevcut GPU beklemesi ayrıca ölçülüyor.
- Kurulum/yükseltme kaydı 1.5.6 kimliğiyle yenilendi. Ayarlar ve kullanıcı model dosyaları korunuyor. Eski model kalite ayarları düşürülmedi.

## Doğrulama

82 yazılım komut kontrolü başarılı. Bunlar `1819f9e` üzerinde yeniden çalıştı; sonraki tek fark kurulum metadata kodu ve onun testidir. Üretim kaynakları birebir aynı; son `d534b70` metadata testi de geçti. SwiftShader Stage denemesi gerçek model veya fiziksel GPU testi değildir.

Son DLL dosyalarıyla **10/10 kurulum senaryosu, 24 beklenen komut sonucu** geçti: 32/64 bit temiz kurulum, 1.5.5'ten yükseltme, geri alma, tekrar yükseltme/kurulum, kaldırma, INI/model koruma, eksik/bozuk SR/çekirdek/host reddi. Bu testler Linux PowerShell'de gerçek kurulum kodu ve DLL baytlarıyla, çalıştırılmayan örnek oyun EXE'leri üzerinde yapıldı.

Çekirdek 276 nesnelik tam derlemeden, yalnız değişen sürüm/menü/derleme kimliği yeniden derlenerek bağlandı. Son runtime, yardımcı host ve replay aynı kaynak kimliğiyle tekrar derlendi. Tüm kaynak/build/manifest kimlikleri ve ZIP CRC/SHA-256 doğrulandı. Eski x86 proxy DLL'leri sabit hash ile korundu.

**Bu sürümde gerçek Windows DLL yükleme/ANR GPU başlatma, RX 9070 XT/BO2, uzun oyun oturumu, FPS kazancı ve görüntü kalitesi doğrulanmadı. Düşük FPS sorununun çözüldüğü henüz kanıtlanmadı.** Önceki 1.5.5 Windows CI sonuçları yeni sürümün testi sayılmadı.

## Kurulum

ZIP'i oyun klasörü dışında tamamen çıkar. Oyunu kapat; `KUR.bat` → oyunun EXE dosyası → Kur veya yükselt. 1.5.5 varsa aynı EXE'yi seç. Ayrı düzeltme yaması gerekmez. NR model ağırlıkları ZIP'te yok; mevcut modeller korunur. Yalnız FG için NR modeli gerekmez.

Önceki sürüme dönüş için KUR.bat içindeki ilgili işlem kullanılabilir. `lemmylevni-h024-history` klasörünü silme.

## İndirme bütünlüğü

| Dosya | SHA-256 |
| --- | --- |
| Lemmylevni-1.5.6.zip | `19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499` |
| Lemmylevni-1.5.6-Kaynak.zip | `846e6da8a4bfa606b24972b5e890b71958daa0290ad203c452712f36aec1fc4b` |

Ayrıntılı kanıtlar ana pakette `evidence/1.5.6` altında. Kaynak ZIP 8173 dosya içerir; ana manifest 1654 dosyayı doğrular.

## GitHub ve devam

1.5.6 GitHub'a henüz yüklenmedi. Kaynak/CI gönderimi otomatik onay incelemesinde özel depo hedefi ve içerik kapsamı yetkilendirmesi gerekçesiyle engellendi. Hazırlanan workflow kaynakta bulunur, çalıştırılmadı. Yerel kaynak ve bu paket sonraki Claude/Codex çalışması için esas alınmalı.
