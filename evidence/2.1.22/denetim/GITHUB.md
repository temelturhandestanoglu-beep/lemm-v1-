# GitHub kimliği, envanter ve bakım önerileri

## Sabit başlangıç

29 Aralık 2026 UTC. Başlangıçta tam geçmişli temiz `ana` ağacında HEAD ve uzak ana ucu `f7e4da160dd6db77a618a00b6581572adeb66b11` idi. `origin` alma ve gönderme adresi `https://github.com/temelturhandestanoglu-beep/lemm-v1-.git`. `git rev-parse --is-shallow-repository` sonucu false. Karar kuralı 16.38.18'de yerel kayıtta sabitlendi. İnceleme dalı başlangıçta yoktu.

| Kontrol | Sonuç |
|---|---|
| [Latest](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/latest) ve [sürüm](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.22) | 2.1.22, tam kurulum varlık kimliği 966120317 |
| kaynak/2.1.22, work/lemmylevni-2.1.22 ve lemmylevni-2.1.22 etiketi | [63312fbb6eed0e4ce8f803119dc171c88f5ac9be](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/63312fbb6eed0e4ce8f803119dc171c88f5ac9be) |
| kaynak/2.1.21 | [9532cdcd5d791e10b106ff6b1c886a3a044bd35a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) |
| work/lemmylevni-2.1.22-503-blok | `8bb2d7434e5489f8343a2138b3d175406759a7af`, beş benzersiz kayıt |
| Ürün ile yayın tanımı ayrımı | Yayımlama koşusunun ana kaydı `9b376533cd33281c2e281249dc18081187ce2f27`. Derleme ürünü 63312fbb. |
| İlgili iş çıktıları | Ana paket 18159712774, denetim 18154918025. Denetim çıktısının SHA-256 özeti `560e4bad2224806f0c56bbe7bdd1e8508fc9e20881e621a403186e687e5ac36f`. |

Ürün sürümleri için kaynak karşılaştırması `git diff --name-status 9532cdcd 63312fbb`, `git diff --numstat` ve `git rev-list --count 9532cdcd..63312fbb` ile yapıldı. [329 yolun tamamı](degisim.tsv) 143 ekleme, 183 düzenleme, 3 kaldırma. 128 commit, +35.588 / −2.413 satır. Birincil sınıflar 136 ürün, 7 kurucu, 12 derleme ve paket, 3 kaynak bağımlılığı, 128 test ve CI, 43 belge ve kanıt. Bağımlılık sınıfı iki emekli shader ve ONNX kaynak tarifidir. Alt modül işaretçilerinde değişiklik yok. Tek bir test ilişkisinden bir dosyanın her satırının çalıştırıldığı sonucu çıkarılmamalı.

## Okunan kayıtlar ve sınırlar

- Uzak uçlar `git ls-remote --symref`. Yeni denetim dalından **önce** [53 dal](dallar.tsv), 34 etiket. Her dal için kendi HEAD'inden erişilip kalan 52 dalın hiçbirinden erişilemeyen commit sayısı ayrıca hesaplandı. 12 dalda toplam 1.233 böyle commit var. Etiketler bu hesapta dal yerine geçirilmedi. Bir dalın tekil sayısının 0 olması kaldırma önerisi değildir.
- 16.40 envanteri. GitHub REST `per_page=100` ile koşular 8 sayfa, 793 benzersiz kimlik. 7 Kasım–29 Aralık UTC. Çıktılar 6 sayfa, 530 benzersiz kimlik, 46.529.934.868 bayt, alındığında süresi geçen 0. Sürümler 1 sayfa, 11 yayımlanmış sürüm. Açık PR listesinde tek boş sayfa, açık PR sayısı 0. İş akışı listesi denetim sürerken ayrıca okundu. Görev başlamadan önceki tarihsel sayılar denetim dalı koşularıyla toplanmadı.
- Başlangıçta bir koşu sürüyordu. Son durumu yeniden okunan 52561062029 dahil [başlangıç kümesinde](gecmis.tsv) 532 başarılı, 166 başarısız, 95 iptal. 781 tek denemeli, 10 iki, 1 üç, 1 dört denemeli koşu. Aynı dal, olay, SHA ve dosyada birden fazla ayrı koşu kimliği yok. Tekrar denemesi ayrı bir koşu kimliği değildir.
- Asıl 2.1.22 çalışma dalında ana 8 geçti, 19 kaldı. İzole 18 geçti, 9 kaldı, 2 iptal. Bu 30 olumsuz koşu için tüm denemelerin [iş ve etkilenen adımları](eski-kirmizi.tsv) okundu. 63 başarısız, 2 iptal iş kaydı. Bunlar geliştirme tarihçesidir. Örneğin hareket 12, izole Boiling 7 başarısız işte yer aldı. Tarihsel her başarısızlığı aynı üründe yeniden üretme veya tüm eski dalların ham günlüklerini indirme yapılmadı.
- `ana` üzerindeki README, AGENTS, proje rehberi, dal envanteri, kanıt README ve GitHub geçmişinde [419 Markdown bağlantısı](baglantilar.tsv), 310 ayrı hedef. 57 göreli dosya, 111 ağaç/dosya, 158 commit, 7 karşılaştırma, 41 koşu, 28 sürüm bağlantısı, 1 sayfa içi başlık ve 16 harici proje. Git hedefleri tam geçmişte, koşular alındıkları liste ve altı ayrı iş kimliğiyle, sürüm dosyaları varlık listesiyle doğrulandı. README içindeki Kurulum başlığı mevcut. 15 harici GitHub projesi REST üzerinden çözüldü, GitLab hedefi HTTP 200 verdi. Bu kümede kayıp hedef bulunmadı. Tüm siteyi, 53 dalın bütün tarihsel metinlerini, her satır çapasını veya diğer sürümlerin dosya içeriklerini HTTP üzerinden doğrulama yapılmadı.

## Korunacak

Sabit kaynaklar, etiketler, 2.1.19 model kaynağı, geçmiş sürümler, araştırmalar, kanıt ve yama dalları, elle tutulan yedekler ve 503-blok korunmalı. [Ana ve izole özgün adımlar](ozgun-test.tsv), [yayın sonrası adımlar](ozgun-yayin.tsv) ve yeni test çıktıları ayrı kimliklerle saklanmalı. Aynı adlı farklı dallar, çıktılar ve farklı sağlayıcı sürümleri birbirinin yerine geçirilmemeli.

## Güncellenecek · P3, N dışında

| Kimlik ve kanıt | Etki ve öneri |
|---|---|
| GH-01 · [ana kanıtı satır 94](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f7e4da160dd6db77a618a00b6581572adeb66b11/evidence/2.1.22/README.md#L94) ek sonuçların daha sonra yazılacağını söylüyor | Yayımlanmış ZIP'in durumu ile sonradan kalan iş karıştırılabilir. Metin önerisi aşağıda. |
| GH-02 · [İş akışları](akislar.tsv), [kaynak ağacı](../../../.github/workflows). Eski üç just_build tanımı, release_debug ve smooth başka hedef veya elle başlatma kullanıyor. clang-format elle devre dışı. | Benzer adlar güncel kapıyla karıştırılabilir. Dallara göre görev, girdiler ve eski tetikleyiciler işaretlenmeli. Ana dalda yalnız yayın tanımı yer alıyor. Eski akışları silme veya ayar değiştirme yapılmadı. |
| GH-03 · [Ana akış satır 1–11](../../../.github/workflows/lemmylevni-2.yml#L1-L11) ve [deney akışı satır 1–5](../../../.github/workflows/deney222.yml#L1-L5) eski ürün dalını seçiyor. [Doğrulayıcı](../../../tools/yayin_kanit.py#L14-L66) aynı dalı ve özetleri gerektiriyor. | Denetim dalında bu 26 iş beklenmez. Özgün dal kayıtları doğrulandı. Yeni denetimler ayrı test akışlarında çalıştı. Kapsam atlamasını geçiş saymak ve yayımlama filtresini genişletmek uygun olmaz. |
| GH-04 · [Özgün kullanım belgesi](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/63312fbb6eed0e4ce8f803119dc171c88f5ac9be/docs/DENETIM.md#L5-L16) ve `reuse217.py` | Yalnız g++ ile başlatılan tam koşu Vulkan başlığında durabilir. [Yeni bölüm](../../../docs/DENETIM.md) alt modül, tam geçmiş, sabit başlık ve tam kapı komutlarını veriyor. |
| GH-05 · [Deneysel x64 OpenGL yolu](../../../INSTALL-DLSSNR.md#L244-L263) | Destek sınırı açık yazılmalı. [1.1.0 çökmesi](OPENGL.md) hem kurulum hem sorun giderme belgesinde görünmeli. |

### Ana belgeler için metin önerisi

> Yayın sonrası 13 işin 12'si geçti. DX9 classic ve Ex istemcileri 108 aşamayı tamamladı. Ex yardımcısının günlüğünü okuma hatası nedeniyle 52561062029 kırmızı kaldı. İlişkili süreçleri ve kapanış kayıtlarını doğrulayan üç ayrı test aynı ZIP ile tamamlandı. Bu tekrarlar geçmiş koşunun durumunu değiştirmez. Donanım ve oyun sonuçlarının sınırları ile açık bulgular için denetim dalındaki rapora bakın.

Proje rehberine ve dal envanterine `work/lemmylevni-2.1.22-denetim` için “Yalnız test ve kanıt, ürün kaynağı 63312fbb” satırı eklenmesi önerilir. Bağlantıların kalıcı olması için belge birleştirmesinde doğrulanmış son denetim commit'i kullanılmalı.

## Yalnız olası temizlik adayları · GH-06 · P3, N dışında

Dört ara çıktı adına uyan 244 öğe 33.830.967.433 bayt. Başarısız veya iptal tarihçesinde kalan, aynı dal/akış/ad altında daha sonra başarılı karşılığı bulunan [22 öğe](ara-ciktilar.tsv) toplam 10.269.320.065 bayt. Bunların 16'sı 2.1.22 geliştirme çıktısı (9.669.518.028 bayt), üçer tanesi 2.1.21 ve 2.1.20'den. Her satır özgün ve karşılık gelen başarılı koşu, kimlik, SHA, boyut ve dosya özetini içeriyor. **Hiçbir çiftin SHA-256 değeri aynı değil.** Ad ve işlev eşleştirmesi yalnız ön inceleme için. Arşivlerin tamamen eşdeğer olduğu kanıtlanmış değil. Örneğin 18152218042 için karşılık 18153794356. Araştırma veya geri üretim ihtiyacı tek tek incelenmeden kaldırılmamalı.

[Önceden kaldırılan 49 öğe](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/f7e4da160dd6db77a618a00b6581572adeb66b11/evidence/2.1.22/gecici-dosyalar.tsv) ile mevcut envanterin kesişimi 0. Toplama tekrar girmediler. Dal, etiket, sürüm, çalışma ve çıktı silinmedi. Depo ayarları değiştirilmedi.

## Kapanış kontrolü

Denetim dalı eklendikten sonra uzak girişlerin tümü başlangıçla yeniden karşılaştırıldı. Eski 99 başvurudan hiçbiri değişmedi. Yalnız denetim dalı eklendi. 54 dal, 34 etiket, açık PR 0, taslak 0, yayımlanmış 11 sürüm. Latest 2.1.22 ve varlık 966120317 aynı boyut ve özetle duruyor. [Yeni koşu, iş, adım ve çıktı sayımı](README.md#son-ölçümler-ve-sayım) eski ara çıktı adaylarına eklenmedi.
