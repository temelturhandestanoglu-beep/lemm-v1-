# Lemmylevni 2.1.21 · Yayın ve test raporu

[Kurulum ve ayarlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/lemmylevni/OKU.md) · [2.1.20’den bu yana değişiklikler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/compare/ad0e36ff6a0ab158e46c557c46843413590fe635...9532cdcd5d791e10b106ff6b1c886a3a044bd35a) · [Teknik inceleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/evidence/2.1.21/README.md) · [Paket taraması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/9532cdcd5d791e10b106ff6b1c886a3a044bd35a/evidence/2.1.21/PAKET-TARAMASI.md)

## Yayın

[2.1.21 sürüm sayfası](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.21) · [Tam kurulum ZIP’i](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.21/Lemmylevni-2.1.21-Tam-Kurulum.zip) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.21)

[Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52271901720) 2.004 dosyanın içeriğini bağımsız kurulumla karşılaştırdı. Taslaktaki tek ZIP tekrar indirilerek doğrulandı. GitHub’daki son sürümün başlığı, notları, dosya adı, boyutu ve SHA-256 özeti denetlendi. `lemmylevni-2.1.21` etiketi ile `kaynak/2.1.21` dalı test edilen `9532cdcd` kaydında.

Tek seferlik başlangıç kaldırıldı. Yayın akışı tekrar yalnız elle başlatılabilir.

## Test edilen paket

[`9532cdcd`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) için [15 işin tamamı geçti](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392). [Tam paket denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161621863754), indirilen ZIP’in dosyalarını ve içerik listesini bağımsız hazırlanan kurulumla karşılaştırdı.

| Kayıt | Değer |
|---|---|
| Kurulum | `Lemmylevni-2.1.21-Tam-Kurulum.zip` · 425.775.609 bayt · 2.004 dosya |
| GitHub yayını ve kurulum dosyası | `500721726` · `957897991` |
| ZIP SHA-256 | `c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea` |
| SHA256SUMS.txt dosyasının SHA-256 özeti | `fff2fa79b66c675f08de96502e0d1a460789788e449ed95565a2eb492741489d` |
| Derleme, çalışma zamanları ve kurulum dosyası kimlikleri | `18034937872` · `18033524509` · `18039665034` |
| Yayın denetimi | [52271901720](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52271901720) · [İş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/dbdf1e335a3484d13b5ee48798d1ce68bb79e1ad/.github/workflows/surum-yayimla.yml) |

## Doğrulama

36 birim testi, 51 bozuk paket örneği ve 20 kurulum-kaldırma döngüsü geçti. Renk ve sahne kontrolleri 1440p ve 4K çözünürlüklerde çalıştı.

| Denetim | Sonuç |
|---|---|
| [Kurulum ve geri alma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161603499204) | Windows PowerShell 5.1’de kurucu yalnız listelenen dosyaları taşıdı. Kesilen 32 bit köprü değişimi geri alındı. Kullanıcının DLL’si korundu. Yarım kalan kurulum, kaldırma ve model onarımı sınandı. |
| [Yükseltme ve kaldırma](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161621863754) | 2.1.19 ve 2.1.20’den 32 ve 64 bit yükseltmeler geçti. 2.1.20’den geçişte ve kaldırmada düzenlenmiş profil, oyun kaydı, ReShade ve REFramework dosyaları korundu. |
| [NR dosyaları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161621863754) ve [ağ geçişleri](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161603499246) | İki model dahil 2.324 NR dosyası 2.1.19 ile aynı. Kurucu her iki mimaride 863 kopyayı hatasız oluşturdu. RDNA 4 için 232 dosya ve 88 ACO kaydı doğrulandı. Yazılımsal Vulkan’da 100 geçiş sonunda testin izlediği tüm bellek alanları serbest bırakıldı. Bu deneyde FP8 ağı çalıştırılmadı. |
| [Görüntü ve kare üretimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161603499163) | İki hale filtresinin aynı kareye uygulanmasını önleyen kural, ten maskesi ve yükseltme sonrası hareket verisi sınandı. OpenFG’de 2×–6× menü geçişleri ve 2.000 HUD döngüsü denendi. Bellek ayırma işleminin yarıda kaldığı 9.000 senaryoda geçici kaynaklar serbest bırakıldı. |
| [Sistem](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161637985785) · [Hata ayıklama katmanı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161637985815) · [32 bit köprü](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392/job/161637985770) | Üç WARP açılış testi de geçti. Insert menüsü 1280 × 720 ve 960 × 540’ta görüntü üzerinden doğrulandı. Menü kapanınca klavye girdisi uygulamaya döndü. |

## Oyunda doğrulanacak noktalar

RX 9070 XT’de Silver OPTIMIZED ve Sade 2,00 ile hareketli kenarlardaki iz, ani ışık değişimi ve koyu yüzeyler aynı sahnede karşılaştırılmalı. World at War’da patlama sırasında NR’nin kesilip kesilmediği henüz doğrulanmadı. Bu sürümün fiziksel kartta FPS, kare süresi, VRAM kullanımı ve fareden ekrana gecikmesi ölçülmedi.
