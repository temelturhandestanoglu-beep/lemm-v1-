# 2.1.22 çalışmasının başındaki uzak dallar ve geçici dosyalar

**28 Aralık 2026, 22.25 UTC.** [51 dalın tam dökümü](DALLAR.tsv) · [497 Actions dosyası](GECICI.tsv) · [Çalışma dizini](README.md)

Bu kayıt çalışmaya başlarken alınan uzak uçları gösterir. Düzenleme ve test dalı `work/lemmylevni-2.1.22`, başlangıç kaydı [d0cff7863364c86dece00a3cd44921d6da5492aa](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa). Son yayın [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/releases/tag/lemmylevni-2.1.21), sabit kaynağı [9532cdcd5d791e10b106ff6b1c886a3a044bd35a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a). Ürün dalı bu kaydı ve ardından gelen 39 kaydı içeriyor. `kaynak/2.2*` altında saklanan yedi dal daha eski denemelere ait. Bu uçların her birinde etkin dalda bulunmayan 11–43 kayıt var. Yeni taban seçilmedi.

## Dal sahipliği ve koruma

Depo varsayılanı [ana](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/15e507b7179f1be2d587bc23fd3fc2257544cf3c). O uçtaki [proje kuralı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/15e507b7179f1be2d587bc23fd3fc2257544cf3c/AGENTS.md) ve [envanter](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/15e507b7179f1be2d587bc23fd3fc2257544cf3c/DAL-ENVANTERI.md) amaçları açıklıyor. GitHub dal yanıtlarında 51 dalın tamamı için `protected=false` geldi. Bu bilgi, kimlerin yazabileceğini veya sorumluluğu belirlemez. Dökümdeki kullanıcı bilgileri son Git yazarı ve listelenen 750 koşuda görülen başlatıcı hesaptır. Çizgi, gözlenmiş başlatıcı olmadığını belirtir. Sahip ataması veya silme izni çıkarılmadı.

| Dal grubu | Adet | Bu çalışmadaki karar |
|---|---:|---|
| Yönetim | 1 | Ana dala yalnız güncelleme taslağı hazırla. |
| Sabit kaynak | 33 | Yayın ve tarihsel kaynakları koru. Bir uçla tam eşleşen etiketler TSV’de ayrı. |
| Geliştirme | 5 | 2.1.22 üzerinde ilerle. Dört tamamlanmış dalın sabit kaynakla eşitliği aşağıda. |
| Bağımsız araştırmalar | 5 | Üç araştırma dalı ve 2.1.19’un iki Sade dalındaki sonuçları ayrı tut. |
| Yama kayıtları | 4 | 1.1.3–1.1.6 aralığını kanıt yedeği olarak koru. |
| Arşiv ve test verisi | 3 | İki arşiv ve paket doğrulama girdisini salt okunur tut. |

## Aynı uçlar ve farklı çalışmalar

GitHub dalları ve `git ls-remote --heads origin` aynı adları ve tam kimlikleri verdi. Sığ olmayan Git geçmişinde 2.953 ayrı kayıt, 46 farklı uç ve 46 farklı uç ağacı bulundu. Aşağıdaki çiftlerde iki yönde de dışarıda kalan kayıt sayısı sıfır. Her çiftte Git ağacının özeti de eşit.

| Birinci dal | İkinci dal | Ortak tam kayıt |
|---|---|---|
| `kaynak/2.1.18` | `work/lemmylevni-2.1.18` | [4f4caf75cc7c102290cd331e74d5c32c5a9f095f](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/4f4caf75cc7c102290cd331e74d5c32c5a9f095f) |
| `kaynak/2.1.19` | `work/lemmylevni-2.1.19` | [08e6440e1a0250d5216ef05683cd36f4d92cb896](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/08e6440e1a0250d5216ef05683cd36f4d92cb896) |
| `kaynak/2.1.20` | `work/lemmylevni-2.1.20` | [ad0e36ff6a0ab158e46c557c46843413590fe635](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/ad0e36ff6a0ab158e46c557c46843413590fe635) |
| `kaynak/2.1.21` | `work/lemmylevni-2.1.21` | [9532cdcd5d791e10b106ff6b1c886a3a044bd35a](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/9532cdcd5d791e10b106ff6b1c886a3a044bd35a) |
| `kaynak/2.2.1-ana` | `kaynak/2.2.1-ara1` | [dc3148bfe20efb498e0c5aecc302fe87ecb717eb](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/dc3148bfe20efb498e0c5aecc302fe87ecb717eb) |

12 dalda diğer 50 dalın hiçbirinden ulaşılamayan kayıtlar var. 39 dalın ucu en az bir başka dalın geçmişinde bulunuyor. Birden çok adın işaret ettiği ortak kayıtları topluca kaldırmak yine de tarihsel veri kaybına yol açabilir. Örneğin iki 2.2.1 adı aynı uca bağlıyken bu uç 2.1.22 geçmişinde bulunmuyor.

**Sade V4.** [893643c64a5e2bc5eddf53a68085bb364ae68736](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/893643c64a5e2bc5eddf53a68085bb364ae68736) kaydı, ilk iki kare çalışmasının [0fd3100e7dde7ee846a47f2370daf38501f117ec](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/0fd3100e7dde7ee846a47f2370daf38501f117ec) ucundan erişilebilir. Devam çalışmasının 10, ayrı izlek dalının 8 tekil kaydı var. Bu araştırma sonuçlarını ürüne katılmış saymadık.

**Eski etiketler.** 1.1.3 ve 1.1.4 etiketleri karşılık gelen yama dalı uçlarına işaret ediyor. 1.1.6 etiketinin kaydı [eca534c70e9998cb696571ae5510b1766c082d3c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/eca534c70e9998cb696571ae5510b1766c082d3c). Bu üç etiketin hiçbiri aynı numaralı sabit kaynak ucuyla birebir eşleşmiyor. Kimlikler olduğu gibi korundu.

**Yeniden denetim.** Dökümdeki SHA değerleriyle `git rev-list --left-right --count DAL...AKTİF` komutunun ilk sayısı yalnız DAL, ikincisi yalnız AKTİF yönündeki kayıtları verir. `git rev-list --count DAL --not DİĞER_50_UÇ` tekil kayıtları sayar. Her kapsama örneğinde `git merge-base --is-ancestor DAL ÖRNEK` başarılı ve `git rev-list --count ÖRNEK..DAL` sıfırdır. Bu kontroller kayıt geçmişini karşılaştırır. Başka kimlikle aynı içeriği taşıyan bir yamayı veya sonradan geri alınmış bir değişikliği tek başına ayırmaz.

## Başlangıçtaki test ve paket durumları

İşlerin bir önceki eksiksiz turu [52371071230](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52371071230), [decfce1565ad63823c585db06166e53c002d928c](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/decfce1565ad63823c585db06166e53c002d928c). Yeni başlangıç ucu [d0cff7863364c86dece00a3cd44921d6da5492aa](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/d0cff7863364c86dece00a3cd44921d6da5492aa) için ana koşu [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) ve ayrı deney [52388406235](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406235). Bu tablo envanter anındaki adımları gösterir. Son sütun yalnız o andaki durumu bildirir. Teslimin nihai SHA ve koşusu son Actions özetinde izlenir.

| Aşama | Son başarılı koşu | Uç | Açık durum |
|---|---|---|---|
| Testler ve karşılaştırma | [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) | `d0cff7863364` | Açık hata yok |
| Windows, hareket ve renk | [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) | `d0cff7863364` | Açık hata yok |
| İzole WARP ve XeFG deneyi | [52388406235](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406235) | `d0cff7863364` | Altı iş geçti |
| Derleme ve çalışma zamanları | [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) | `d0cff7863364` | Açık hata yok |
| Tam paket ve yeniden indirme | [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) | `d0cff7863364` | Açık hata yok |
| Kurulum ve yükseltme, tam paket adımı | [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) | `d0cff7863364` | Açık hata yok |
| Açılış, üç kip | [52371071230](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52371071230) | `decfce1565ad` | Başlangıç anında sürüyordu |

Önceki [52342309737](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52342309737) koşusunda `90f4ec11ac3a` için hareket kılavuzlarının WARP karşılaştırması başarısız oldu. [52298992944](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52298992944) ve [52298993069](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52298993069) koşularında `0a0e2c04599d` için menü, aygıt kaybı, çalışma zamanı ve izole deneylerde hatalar görüldü. Daha sonraki başarılı koşular yukarıda. Önceki başarısız sonuçlar saklandı.

## Geçici Actions dosyaları

Depo genelinde 219 koşunun 497 dosyası toplam **38.491.614.672 bayt**. Bunların 44’ü etkin dala ait. GitHub’ın bildirdiği 497 SHA-256 değerinin tamamı farklı. Dosya adına bakarak birebir kopya sonucuna varılamaz.

Döküm, her dosya için kimlik, bayt boyutu, dal, koşu, tam kaynak SHA, GitHub özeti, oluşturma, güncellenme, otomatik süre sonu, yeni karşılık ve öneriyi içeriyor. Tarihler UTC. GitHub Actions dosya API’si son indirme zamanını bildirmiyor. Son güncelleme ve süre sonu ayrı gösterildi. Altı 2.1.22 tam paket koşusundaki 18 dosya için en son gözlenen indirme veya doğrulama adımının bitiş tarihi ve işi ayrıca verildi. Bu zamanlar dosyanın başka bir kullanıcı tarafından en son ne zaman indirildiğini belirtmez. Son kullanım bilinmiyor diye bir dosyanın kullanılmadığı varsayılmadı.

**317** dosyanın aynı dal, iş akışı yolu ve adla üretilmiş daha yeni, başarılı bir karşılığı var. Bu eşleşme rolü gösterir. Arşivlerin içeriğinin aynı olduğunu göstermez. Kalan 180 dosyada bu koşullar sağlanmadı. Yeni karşılığın kimliği ve koşusu yine aynı dökümde bulunabilir.

| 2.1.22 tam test ZIP’i | Kimlik | Bayt | Oluşum, UTC | Süre sonu, UTC |
|---|---:|---:|---|---|
| [52388406333](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52388406333) · `d0cff7863364` | 18091484131 | 391.963.227 | 2026-12-28T22:23:25Z | 2027-01-11T22:23:05Z |
| [52371071230](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52371071230) · `decfce1565ad` | 18085653776 | 391.960.295 | 2026-12-28T20:55:30Z | 2027-01-11T20:55:10Z |
| [52350091451](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52350091451) · `a6cc7771cc3b` | 18076709785 | 391.951.395 | 2026-12-28T18:58:55Z | 2027-01-11T18:58:31Z |
| [52345969644](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52345969644) · `ed33f8780f46` | 18078191844 | 391.951.479 | 2026-12-28T18:51:13Z | 2027-01-11T18:50:53Z |
| [52310528094](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52310528094) · `2e5005eb7409` | 18065585655 | 391.943.455 | 2026-12-28T15:53:49Z | 2027-01-11T15:53:29Z |
| [52301645069](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52301645069) · `3b4cd40ea6ce` | 18060148574 | 391.945.336 | 2026-12-28T15:11:01Z | 2027-01-11T15:10:36Z |

Önceki 2.1.22 test paketi `18085653776` aynı sürüm yükseltmesinde kullanılan eski kaynaktır. [Sınama](../../tests/lemmylevni2/upgrade222.ps1) arşiv özetini doğrular. Buradaki tarihsel ZIP’ler yeni teslim yerine kullanılmamalı. Büyük çıktılar mevcut sürelerine bırakıldı. Küçük denetim sonuçları bu çalışma dizininde tutuluyor. Hiçbir dal, dosya, koşu, yayın, etiket veya koruma ayarı bu envanter için değiştirilmedi.

Kaynaklar • [Dallar](https://github.com/temelturhandestanoglu-beep/lemm-v1-/branches) · [Actions koşuları](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions) · [Dosya listesi API’si](https://api.github.com/repos/temelturhandestanoglu-beep/lemm-v1-/actions/artifacts?per_page=100) · [İş akışı](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/d0cff7863364c86dece00a3cd44921d6da5492aa/.github/workflows/lemmylevni-2.yml) · [İzole deney](https://github.com/temelturhandestanoglu-beep/lemm-v1-/blob/d0cff7863364c86dece00a3cd44921d6da5492aa/.github/workflows/deney222.yml)
