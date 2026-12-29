# 2.1.23 geliştirme günlüğü · 30 Aralık 2026

[2.1.22 kaynak tabanı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) · [2.1.20 kararlılık referansı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ad0e36ff6a0ab158e46c557c46843413590fe635) · [Yayın arşivi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/ana/docs/arsiv/2026-12-30)

Bu dalın ilk aşaması hata bildirimlerini ve deneylerin girdilerini düzeltir. 2.1.22’nin oyunlardaki bütün kararsızlıklarının giderildiği sonucuna varılamaz. Yeni kurulum paketi üretilmedi.

## Yerelde tekrarlanan iki hata

| Bulgu | Önce | Düzeltmeden sonra |
|---|---|---|
| [D3D12 kuyruğunda başarısız bekleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/053184d244c9895786b3a0e89a27c36eaed57bd2) | 2.1.20 ve 2.1.22 kaynaklarında 23 kontrollü durumun dördünde yanlış hata kodu. Başarısız bekleme, zaman aşımı olarak kaydedildi. | Adaydaki 23 durumda beklenmeyen HRESULT sayısı sıfır. Gerçek zaman aşımı 0x800705B4, geçersiz tanıtıcı 0x80070006, hata kodu yoksa 0x8007001F. |
| [#503 durum çelişkisi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/33deb860f065c6dee638ff4741565f82ccd7ebf9) | 2.1.22’de eski kare ile yeni ağ bilgisinin çelişebildiği kontrollü durumda hem Silver gerektiği hem #503 + Boiling gösteriliyordu. | Etkinlik satırı yalnız doğrulanmış model ve engel bulunmadığında gösterilir. Hazırlık, başarısızlık, sıfır kare ve 999/1000 ms sınırı dahil 24 ek arayüz senaryosu geçti. |

İlk bulgu her iki kaynakta da var. Kuyruk bekleme süreleri, bilinmeyen tamamlanma durumunda kaynakları elde tutma ve cihaz kaybı işlemi korundu. İkinci düzeltme menüye ait. #503 görüntü algoritması, Sade, Silver ve kare üretimi ayarları değişmedi.

## Test girdileri

[Kayıtlı paket okuyucu](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/73355cbca8d6de391dfd91b015cd94923dc7c671) tam sürüme karşılık gelen Actions paketinin boyutunu, yayın SHA-256 değerini ve ZIP kökünü denetler. İki yerel birim testi geçti. Dört sürümün her birinde doğru dosya, kısa dosya, yanlış özet, iç içe ZIP, kalıcı indirme hatası ve geçici hata denendi. Paketler süreli olduğundan bu yöntem sürekli erişim sağlamaz. 2.1.20’nin yayını ayrıca korunuyor. Tarihi sürümlerin yerini başka bir sürüm alamaz.

[GitHub üzerinde gerçek paket ve kaynak doğrulaması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52619254226) yalnız bu geliştirme dalı için çalışır. Diğer ajanların dallarındaki eski indirme adımları bu dalın değişikliğiyle güncellenmez. Aynı yardımcı alınırsa indirme için ilgili işte actions okuma izni yeterlidir.

## Tekrarlanabilirlik ve sınırlar

Linux, GCC ve denetimli dönüş değerleri kullanıldı. Gerçek C++ işlevleri ve Dear ImGui çalıştırıldı. Bellek ve kuyruk simülasyonunda 100.000 iptal ve tahliye çevrimi, 33.554.449 baytlık kontrollü okuma, Cronos senaryosunda 100.000 dönüşümlü kaynak değişimi geçti. Bu sonuçlar oyun FPS’si, Windows sürücü davranışı veya fiziksel VRAM sızıntısı ölçümü değildir. Yerel ortamda LeakSanitizer çalışmadığından adres ve tanımsız davranış denetiminde sızıntı taraması kapalıydı.

```sh
python3 -IB tests/lemmylevni2/installer_artifact_test.py
python3 -IB tests/lemmylevni2/drain_wait223.py
python3 -IB tests/lemmylevni2/cronos216.py
python3 -IB tests/lemmylevni2/status222.py
python3 -IB tests/lemmylevni2/timing_review217.py --restore-tree
```

## Bağımsız çalışmalar

[Ayar danışmanı ilk önizlemesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/b6919c04815a3e6580cdbc34ab31786b551ddbe8/evidence/2.1.23/oyun-ayari) ayrı bir araştırmadır. Üretim dalına alınmadı. Hale ve NR hareket izleri ayrı karşılaştırılmalıdır. Birleştirmeden önce her deney kendi üst kaydı üzerinde açık ve kapalı sınanmalı. Özellikle ortak Config, menü, çalışma zamanı ve kaynak denetimi değişiklikleri aynı dosyanın farklı kayıtlarını bekleyebilir. Birebir ters farkı doğrulamadan kaynak denetimini değiştirmeyin.
