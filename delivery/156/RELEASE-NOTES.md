Tam ana paket ve tam kaynak kodu. ChatGPT'de teslim edilen arşivlerle **birebir aynı dosyalar**; yeniden derleme veya farklı aday değildir.

Kaynak commit: `d534b7083ad0b2836b5a7cc6d2436064376d9678` — [kaynak dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/source/1.5.6).

- ANR V.B15, Streamline 2.14.16 ve eksik resmi SR taşıyıcısı birlikte kurulur.
- BO2/x86 yardımcı-host yolunda ANR↔XeMFG canlı geçişi ve hata geri dönüşü eklendi. Bu kapsam tüm native DX12 oyunlarını içermez.
- NR gerçek derinlik aktarımı, Interleaved etkinlik bilgileri ve bekleme ölçümü düzeltildi.
- 82 yazılım komut kontrolü ve final metadata testi geçti. Son dosyalarla Linux PowerShell'de 10 kurulum senaryosu / 24 beklenen komut sonucu geçti; ayar/model koruma, yükseltme ve geri alma kapsandı.

**Bu ön sürümde gerçek Windows/RX 9070 XT oyun oturumu, ANR GPU başlatması, uzun süreli stabilite ve FPS artışı doğrulanmış değildir.** Paket tam ana pakettir; fiziksel kabulün açık olması nedeniyle GitHub ön sürüm olarak işaretlenmiştir.

Kurulum: ZIP'i oyun klasörü dışında tamamen çıkar, oyunu kapat, `KUR.bat` ile oyun EXE'sini ve **Kur veya yükselt** işlemini seç. Ayrı yama gerekmez. NR ağırlıkları dahil değildir; mevcut modeller korunur.

| Dosya | SHA-256 |
| --- | --- |
| Lemmylevni-1.5.6.zip | `19813a200a94887c0525bf1bde38d889e4516d68c4f9195a21e38da52eb02499` |
| Lemmylevni-1.5.6-Kaynak.zip | `846e6da8a4bfa606b24972b5e890b71958daa0290ad203c452712f36aec1fc4b` |

Eski teslimat raporundaki “GitHub'a henüz yüklenmedi” ifadesi raporun yazıldığı andaki durumdur. Bu yayın ile dosyalar aktarılmıştır. Aktarım doğrulaması ayrıca eklenmiştir. `release-156.yml` kaynakta korunur; bu aktarım çalışması yeni bir oyun/GPU testi yapmaz.
