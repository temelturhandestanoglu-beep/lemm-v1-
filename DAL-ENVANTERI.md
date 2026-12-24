# Lemmylevni depo envanteri

## 22 Aralık 2026 · Lemmylevni 2.1.17 · Ana sürüm

[Tam kurulum](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/download/lemmylevni-2.1.17-ekstrapolasyon/Lemmylevni-2.1.17-Tam-Kurulum.zip) · [Yayın](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17-ekstrapolasyon) · [Sabit kaynak](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/kaynak/2.1.17-ekstrapolasyon) · [Derleme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50884838852) · [Yayın denetimi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/50897779156) · [Testler](evidence/2.1.17-ekstrapolasyon/README.md)

Sonraki çalışmaların temeli `kaynak/2.1.17-ekstrapolasyon`. `lemmylevni-2.1.17-ekstrapolasyon` etiketiyle aynı [`470134b9f015f512f67a7b077c7961140f268a57`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/470134b9f015f512f67a7b077c7961140f268a57) kaydına bağlıdır. Geliştirme dalı `work/lemmylevni-2.1.17-ekstrapolasyon`. Yayın 491862533, dosya 917897971, boyut 417.640.888 bayt.

- ZIP SHA-256 `75558fefbe540597f057a036d81c46296d581f3fa17085d40e44993d67d2a617`
- SHA256SUMS.txt SHA-256 `f8ddf66ca13f67a957e797d1c82a7500030e889ba0e85ef69a51865c6385ae48`

Yeni paket Latest olarak doğrulandı. 2.2 yayını 491696824 kaldırıldı. 2.2 kaynak dalı ve etiketi, eski test kayıtları ve [ilk 2.1.17](evidence/2.1.17/README.md) korundu. [Geri dönüş ve kurulum deneyi](evidence/2.1.17-ekstrapolasyon/kurulum.md)

## Çalışma alanı

| Amaç | Konum |
|---|---|
| 2.1.18 adayı | [Geliştirme](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.18) · Başlangıç `ea48b704` · Yayın için ayrı onay bekleniyor |
| Oyunda denenen temel | [Sade ve Ton ve renk eşleme (test) dalı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.17-sade-test) · [Durum ve paket](evidence/2.1.17-sade/README.md) |
| Sade’nin ölçümleri | [Ön kayıtlar, sınavlar ve ham sonuçlar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/arastirma/claude-ogrenilmis-gecis/arastirma/claude-ogrenilmis-gecis) |
| Yayımlanan sürümün dalı | [Ortak Hızlı ve Ekstrapolasyon](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/work/lemmylevni-2.1.17-ekstrapolasyon) |
| Oyun raporları ve testler | [Rapor dizini](evidence/README.md) |
| Kurulum karşılaştırması | [İlk 2.1.17](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.17) ve [2.1.16](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.16) |
| Önceki paketler | [2.1.15](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.15) · [2.1.14](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.14) · [2.1.9](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.9) |

Oyunda denenen [5dba0cd5](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/5dba0cd57ce243dc2ac42d4a2297559881c7886e) paketinin [24 Aralık ölçümleri](evidence/2.1.17-sade/oyun-analizi/24-aralik.md) bu adaya ait değildir.

## 24 Aralık 2026 · Temizlik sonucu

İşlem öncesinde 44 dal, 29 etiket, 6 yayın, 1.654 çalışma ve 833 Actions dosyası vardı. Aday dalıyla birlikte dal sayısı 45 oldu.

- Silinen eski test paketleri `17753178081`, `17766331975`, `17768507276`, `17770629846`, `17773617365`, `17780757029`, `17782705828`. İlk beşinde açılış hatası var. Son ikisi aynı ürünün yeniden paketlenmiş kopyaları. Oyunda kullanılan `17775763972` korundu.
- Çalışma kayıtları için başlangıçtaki 44 dalın uçları esas alındı (`ana` → `740c016c`). 24 Aralık 2026 saat 20.30 TSİ öncesindeki kayıtlar arasından `lemmylevni-2.yml`, `surum-yayimla.yml`, `smooth.yml`, `just_build*.yml` ve `release_debug.yml` çıkarıldı. On bir haneli kimliği herhangi bir metin dosyasında geçen kayıtlar da çıkarıldı. Kalan 1.065 kaydın 256’sı `clang-format.yml`, 809’u diğer işler. 330 çalışmanın 446 bağlı dosyası vardı. Depo sahibi 1.065 kaydın tümünün ve bu kayıtlarla birlikte kaldırılan 446 bağlı dosyanın silinmesini ayrıca onayladı. Diğer 735 kayıtta dosya yoktu.
- Aşağıdaki uçlar `arsiv/tum-dallar-20261130` geçmişine [203033a0](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/203033a00b499bd3af9b42950ee201640e5f0822) ile eklendi. Yalnız `DALLAR.md` değişti. Üç uç da `git merge-base --is-ancestor` sınamasını geçti. Silmeden hemen önce üç dalın da aynı kayıtta olduğu yeniden doğrulandı. Üç dal silindi.

| Dal | Son kayıt |
|---|---|
| `work/latency-212` | `9e646f829d9e07571339341cbda979b306fd0c4f` |
| `work/lemmylevni-1.1.7.3` | `687b1ad80a1e0c8fcd95bc159c9f616049d287cf` |
| `work/lemmylevni-1.1.8` | `61cc70bb006323d4c0de9a2bf0bab8ef504830af` |

### Sayıların doğrulanması

[Tek seferlik temizlik çalışması](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51636570290) silinen kimlikleri başlangıç listesiyle karşılaştırdı. Onay dışı silme veya atlanan hedef yok. Geçici iş akışı işlem bitince kaldırıldı.

| Aşama | Dal | Etiket | Yayın | Çalışma | Actions dosyası |
|---|---:|---:|---:|---:|---:|
| Başlangıç | 44 | 29 | 6 | 1.654 | 833 |
| Silme öncesi | 45 | 29 | 6 | 1.655 | 833 |
| Eski test paketlerinden sonra | 45 | 29 | 6 | 1.655 | 826 |
| Arşivlenen dallardan sonra | 42 | 29 | 6 | 1.655 | 826 |
| Çalışmalar silindiğinde | 42 | 29 | 6 | 591 | 384 |

Başlangıç listesinden 589 çalışma ve 380 dosya korundu. Son sayımda ayrıca temizlik çalışması ve [adayın ilk testi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/51637408972) ile bu testin dört dosyası vardı. Toplam 1.065 çalışma ve 453 dosya silindi. Yeni testlerle son iki sütun değişebilir.

[Önceki envanter ve temizlikler](docs/arsiv/DAL-ENVANTERI-20261224.md) · [Eski dallar](docs/arsiv/ESKI-DALLAR.md) · [1.1.8 araştırması](docs/arsiv/1.1.8-ARASTIRMA-VE-YOL-HARITASI.md)
