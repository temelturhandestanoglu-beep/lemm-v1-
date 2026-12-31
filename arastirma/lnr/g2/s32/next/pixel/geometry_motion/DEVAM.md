# Yeniden başlatma ve eksik kanıt

İşler `arastirma/lnr/g2` kökünden, araştırma dalında yürütülür. Buradaki .work yolları lokaldir ve Git'e alınmaz. Eski SDK ve model dizinleri salt okunur. Arayüz ve paket kullanımı için [oyun yönergesine](live/KULLANIM.md) bakın.

```sh
G=s32/next/pixel/geometry_motion
W=.work/geometry_motion
export PYTHONPATH="$PWD/$G:$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -B "$G/lnr.py" doctor
python3 -B "$G/lnr.py" continue --one
python3 -B "$G/lnr.py" continue
python3 -B "$G/lnr.py" report
```

**Yerel gereksinimler.** Eğitim için korunmuş ray2 ve Light32 önbellekleri, oyunda derleme için yerel `.work/lumen/game` SDK'sı, derleyici, SDL2, Mesa ve özel Xvfb gerekir. Bu ortamın Python'u `../.work/fresh/bin/python3`. Tek iş modu her çağrıda en fazla bir eğitim, yakalama veya ölçüm tamamlar. İş kimliği uyuşmazlığında yeniden kullanmaz. İki ardışık çağrının D05/D01, daha sonra D28a/D28b ve D34/D35 ürettiği kayıtlar `experiments/queue.json` içindedir. Eğitimci RNG, örnekleyici, zamanlayıcı, Adam ve katsayıları atomik kaydeder. `recovery.py` düzeltilmiş D25 ile 400→1200 devamını doğrular. D15 kaydı önceki veri sürümüne aittir. Hatalı, eski veya yarım kayıtlar başarı sayılmaz.

| Yerel yol | İçerik |
|---|---|
| `$W/train-c2004088f126`, `$W/dev-e6f1b5368758` | Doğrulanmış dizi bankaları, görüntü kaynaklarından türetilen satırlar |
| `$W/runs`, `$W/restart25` | Ara ağırlıklar, yeniden başlatma, kayıp ve gradyanlar |
| `$W/game`, `$W/extra`, `$W/masked-build` | Derlenmiş oyun, yerel çapraz derleme, ilk özel kareler, test günlükleri |
| `$W/paired-train`, `$W/train-single`, `$W/train-masked` | Eski ve maskeli eğitim girdileri, hata kayıtları, bazı kayıtların özetleri |
| `$W/measure`, `$W/ref`, `$W/spent` | Ölçer günlükleri, özel kayıt alanı, açılırsa kalıcı sınav makbuzları |

Geçici oyun görüntülerinin çoğu ölçüm sonrasında otomatik kaldırılır. Bir oturumun aynı karelerini kesin olarak üretme garantisi yoktur. Dondurulmuş oturumun istatistiklerini kendi özetleriyle tekrar hesaplayın.

## Denenmiş ek işler

```sh
python3 -B "$G/train_live.py" collect
python3 -B "$G/train_live.py" fit
python3 -B "$G/budget.py"
python3 -B "$G/two_lamps.py" collect
python3 -B "$G/dual.py"
python3 -B "$G/stratified.py"
python3 -B "$G/paired_fit.py" D37 full
python3 -B "$G/paired_fit.py" D38 full
python3 -B "$G/masked_check.py" D37 stone
python3 -B "$G/masked_check.py" D37 1080
python3 -B "$G/masked_check.py" D37 1440
```

Ölçüm dosyasını değiştirmemek için var olan çıktı adıyla yazan bir denemeyi zorlamayın. D37 kaynak paketinin üreticisi `masked_pack.py`. Özgün D16 üreticisi `live/pack.py`. İkisi için `live/cross.sh` yerel Zig, PowerShell Core, Windows SDK ve sağlanmış test önbelleğini kullanır. Windows x64 PowerShell 5.1 ve gerçek donanımdaki kurulum döngüsü ayrıca gereklidir.

## Bir sonraki araştırma

Mevcut otomatik akış açık sonuçlara göre kayıp çıkarma, gerçek oyun denetimi, iki aydınlatma hedefi ve kota deneylerine geçer. Bu serilerin sonuna varıldı. Yeni bir mimariyi kendiliğinden yazmaz. Tamamlanmış çalışmada `continue` mevcut durumu denetler ve eksik kaynakları bildirir. Kalıcı görev kurulmadı.

İlk yeni deney aynı duvarın dönen metal önünde aydınlatma değişimini, gözlenebilir ışık ipucu bulunan ve bulunmayan ailelere önceden ayırmak. Eğitimde kullanılanların dışında bağımsız malzeme, kamera ve ışık dizileri gerekir. Tam ve düşük ışık çiziminde aynı pozdan X, D, V, önceki yüzey ve doğrulanmış ışık hedefi alınmalı. Özdeş tam girdiye iki farklı hedef geldiğinde iki hedefin de tam geri kazanımı mümkün değil. Bunun hemen dışındaki gözlenebilir olaylarda derinliğin yanlış negatiflerini ve karışık kenarlarda önceki yüzey desteğini birlikte düzeltmek gerekiyor. Sadece gücü azaltan adaylar fiziksel eşikler nedeniyle veto edilmeli.

Gerçek geliştirme kıyaslaması için [kayıt protokolüne](reference/README.md) göre her ailede iki ayrı, yetkili Silver Optimized Quality + Sade V3 2.00 Original oturumu gerekir. `$W/ref/dev/authorized.json` yalnız izinli açık geliştirme klasör adlarından oluşan JSON listesidir. Yeni kanıtı donmuş karara eklemeyin. Yeni aday ve karar kimliğiyle ölçün. Bağımsız fiziksel, geometri, oyun ve Silver sınavı için daha önce kullanılmamış ailelerin bildirimlerini dışlamalarla doğrulayıp ayrı ayrı mühürlemek gerekir. Mevcut açık vetolar kalkmadan sınav hedeflerini okumayın. Kaynak ve model değişirse yeni mühür gerekir.

Oynanabilirlik için fiziksel Windows x64 RX 9070 XT, gerçek ekran gecikme ölçümü, iki çözünürlükte AB/BA/AB ve iki ayrı 1.800 saniyelik çalışma eksik. [Kurulum](live/KULLANIM.md) ve [zamanlama](live/README.md) yönergelerinde işlem sırası yer alıyor.
