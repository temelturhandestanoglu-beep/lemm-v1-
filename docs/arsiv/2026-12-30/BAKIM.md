# 30 Aralık 2026 yayın düzenlemesi

[Çalışmalar, raporlar ve 11 özgün yayın notu](README.md) · [Yayın kimlikleri ve SHA-256 değerleri](yayinlar.json) · [İşlem kaydı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52617543071)

GitHub Releases listesinde yalnız [2.1.20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.20) kaldı. Tek seferlik bakım görevi önce bu ZIP'i indirip boyutunu ve SHA-256 değerini doğruladı. Ardından arşivle eşleşen diğer 10 yayını ve bunların kurulum eklerini kaldırdı. Tüm 34 etiketin hedefi ve sabit kaynaklar korundu. Bu arşiv kaynak ve araştırma kayıtlarını içeriyor. Kaldırılan kurulum dosyalarını içermiyor.

Yeni sürüm [2.1.22 kaynak kodu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) üzerinde geliştiriliyor. [2.1.20](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ad0e36ff6a0ab158e46c557c46843413590fe635) kararlılık karşılaştırması ve geri dönüş için korunuyor.

## Karşılaştırma testleri

2.1.19, 2.1.21 ve 2.1.22 yayın bağlantıları kaldırıldı. Bu kurulumları kullanan testlerde aynı sürümün kayıtlı dosya özeti doğrulanmalı. Farklı sürümü aynı dosya adıyla kullanmak karşılaştırmayı geçersiz kılar.

| Test girdisi | Koşu ve geçici Actions kaydı | Son geçerlilik (UTC) |
|---|---|---|
| 2.1.19 | [51842246547](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51842246547) · `17873061821` | 2027-01-08 21:18 |
| 2.1.21 | [52257634392](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52257634392) · `18039665034` | 2027-01-11 09:38 |
| 2.1.22 | [52541181277](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52541181277) · `18159712774` | 2027-01-12 15:58 |

Bakım gününde geçici kayıtların SHA-256 değerleri arşivdeki paketlerle eşleşti. Süre dolduğunda kaynak kodunu sabit kayıttan derleyin. Aynı dosya özeti doğrulanmadıkça yeni derlemeyi ayrı bir test girdisi olarak raporlayın. Orijinal paket zorunluysa ona bağlı sınavı eksik olarak işaretleyin.
