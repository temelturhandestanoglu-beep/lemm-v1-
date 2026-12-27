# 29. dizi, 3,00 — eski sekiz koşuldaki destek reddi

**Tuck, Plait ve Twill reddedildi.** Özgün `transportstats.bind(plait29).verify(d)` çağrısı `base/dark/rise` koşulunda Twill için [test_centerstats.py, satır 98](test_centerstats.py#L98) üzerinde durdu. `outside=2084`, `control=0`, `control_total=0`. İlk sayı değişen kanal sayısıdır. Bu 2.084 kanal 801 piksel-yaşa karşılık geliyor.

Toplu çağrı ilk hatada kesildiğinden, iki özgün destek koşulu aynı ham kaydın her adayına ayrıca uygulandı. [Centerline](test_centerstats.py#L98) Plum'a göre Z, P ve W dışını sınar. [Transport](transportstats.py#L53) Variance'a göre yalnız Z ve P'ye izin verir. İki denetim de örtücüsüz kontrolün değişmemesini gerektirir. Ham eşte her karşılaştırmada değişen kanal sıfır.

| Aday | Plum dışı piksel-yaş / kanal | Satır 98 | Variance dışı piksel-yaş / kanal | Satır 53 | Karar |
| --- | ---: | --- | ---: | --- | --- |
| Tuck | 0 / 0 | Geçti | 1.925 / 2.257 | Kaldı | Ret |
| Plait | 0 / 0 | Geçti | 1.925 / 2.257 | Kaldı | Ret |
| Twill | 1.602 / 4.124 | Kaldı | 3.527 / 6.381 | Kaldı | Ret |

Altı açık yaşta 208.268 adres × 6 = 1.249.608 piksel-yaş incelendi. Bir RGB8 kanalının bile değişmesi o adres ve yaşı bir kez saydırır. Tuck ile Plait sekiz koşulda da aynı görüntü özetini verdi. Twill'in özeti yalnız iki `dark/rise` koşulunda ayrıştı.

## Hangi koşulda ve hangi yaşta?

| Ağ ve sahne | Geçerli geçmiş, boşluk sıfır, W, her aday | Geçersiz geçmiş, kısmi boşluk, yalnız Twill |
| --- | ---: | ---: |
| Ana · dark/rise | 385 | 801 |
| Alt · dark/rise | 1.004 | 801 |
| Ana · dark/walk30 | 214 | 0 |
| Alt · dark/walk30 | 322 | 0 |
| İki ağ · flat/walk30 ve flat/walk60 | 0 | 0 |

- **W alanı** Plum desteğinde kalıyor. Üç adayın Variance desteğini aşan ortak 1.925 piksel-yaşı bu alanda. Yaş 1–6 sırasıyla 0, 880, 448, 401, 133 ve 63. Hepsinde `g_new>0` ve merkez güveni pozitif.
- **Kısmi boşluk** iki desteğin de dışında. Twill'in 1.602 değişiminin hepsi yaş 1, yuva 0 ve `g_new>0`. Merkez güveni 214 örnekte sıfır (T), 1.388 örnekte pozitif (O). FP32 boşluk sıfır işareti kapalı. Boşluk baytı 66 örnekte 0'a yuvarlanmış, 1.536 örnekte 1–254 arasında. Hiçbiri 255 değil. Boşluğun sıfır olup olmadığını belirleyen özgün işaret kaybolursa bu 66 örnek yanlış sınıflanır.
- **Zaman adımları** ayrıca ölçüldü. Aday ve kontrolün iki ardışık yaş arasındaki işaretli RGB8 adımları karşılaştırıldı. Her iki uç da değerlendirme desteğinin dışındayken değişen adım sayısı Plum'a göre Tuck, Plait ve Twill için 0, 0, 384. Variance'a göre 1.364, 1.364, 2.841. Asıl denetim tek yaş sayımlarını kullanıyor.

Örneğin ana ağdaki `dark/rise` (215, 110) konumunda, fiziksel kare 6 ve yaş 1'de boşluk baytı 6. Variance RGB8 (26, 25, 16) iken Twill (19, 17, 4) üretiyor. Bu tanık destek dışı farkı gösteriyor. Yönü görüntü kalitesi açısından yorumlamak için başka ölçü gerekir.

## Ön kayıt ve tekrar

[Ön kayıt](PLAIT29-PLAN.md) merkez yaşı ile güvenini ayrıca sınamayı, Twill için kısmi boşluğa da açılmayı tarif ediyor. [Üretici](plait29.py#L60) `!v4_valid || g_here>0` ile geçerli geçmişi de kapsayabiliyor. Twill `v4_gap<1`, diğer ikisi `v4_gap==0` istiyor. Bulgular bu farklarla uyumlu. Kayıtlı işaretler tek tek dalların çalıştığını kanıtlamaz. Ön kayıt eski kabul sınırlarını genişletmiyor.

`evidence/reject29.json` içinde `verified=false`, `status=rejected` ve özgün ilk hata bulunur. Üst düzey `capture`, `records`, `differences`, `sources` ve `log` doğrudan toplama çıktısıdır. `rejection.cases` ve `rejection.candidates` ile ayrıntıları inceleyebilirsiniz. Dosya doğrulanmış puan kaydı olarak kullanılamaz. Betik eski dosyaları yalnız okur ve Vulkan başlatmaz.

```bash
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_reject29.py
taskset -c 4 python3 -B reject29.py
```

İkinci komut üç ham kaydı baştan toplar ve ret kaydını birebir denetler. İlk oluşturma için `--save` yalnız dosya henüz yoksa çalışır. `--root` varsayılanı `/workspace/scratch`. Göreli yollar ve SHA-256 değerleri `identities` içindedir.
