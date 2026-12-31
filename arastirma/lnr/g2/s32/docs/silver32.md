# S32 • Silver görünümü

**ÖLÇÜLMEDİ.** S32 ile aynı gerçek X için izinli ve doğrulanabilen iki ayrı Silver oturumu sağlanmadı. [Envanter](../evidence/silver32.json) eksikleri ve model kimliğini gösterir. Önceden üretilmiş hedefler, gri basamaklar ve test dizileri bu dosyaların yerini tutmaz.

G2 dizininde `PYTHONPATH=.:s32` ile çalıştırılır. A1'in özgün `tools/metrics.py` ve `tools/reference.py` dosyaları salt okunur bulunmalıdır. İlk komut kayıt verilmediyse on eksik dosyayı listeler. İkinci komut kaydedilmiş dokuz kaynağın özetlerini oluşturur. Üçüncüsü bütün klasörleri LNR-R1 doğrulamasından geçirir ve uygun çiftleri ölçer.

```sh
python3 s32/silver32.py --model models/s32.g2
python3 s32/silver32.py --prepare .work/R/a
python3 s32/silver32.py --model models/s32.g2 .work/R/a .work/R/b
```

## İzinli yerel veri hazırlama

Bu araç Silver çalıştırmaz. İzinli karşılaştırma makinesinde X dizisini değişmeyen zaman bilgisiyle iki bağımsız temiz oturumda oynatın. Her oturum için etkin çalışma telemetrisi gerekir. Menü görüntüsü ve yalnızca istenen ayar yeterli olmaz. Dış veriler Git'e eklenmez.

1. [LNR-R1](../../docs/referans.md) içinde tanımlanan `x.npy`, `r.npy`, `repeat.npy`, `mv.npy`, `valid.npy`, `hud.npy`, `skin.npy` dosyalarını aynı sırada yazın. Dizi doğrusal, tam aralıklı Rec.709 float32. Hareket şimdiden önceki yüzeye, piksel cinsinden. Kare etiketleri bağımsız olmalıdır.
2. `r.json` ve `repeat.json` günlüklerine özgün sözleşmedeki tüm alanları ve aynı `pair` nesnesini ekleyin. Ek olarak her günlükte `synthetic=false`, `clean_start=true`, ayrı pozitif tamsayı `started_ns` ve farklı `session` gerekir. `pair` içinde `jitter_xy` her karenin iki bileşenli gerçek jitter listesi, `mv_scale=[1,1]`, `mv_direction=current_to_previous_px`. Görüntü dosyası aynı pikselleri içerebilir. Tek dosyayı iki oturum gibi bağlamak reddedilir.
3. `capture.json` için geri kalan dokuz dosyanın özetlerini `--prepare` ile hesaplayın. LNR-R1 üst bilgisine `synthetic=false`, bağımsız aileyi belirleyen `scene_family` ve `split=dev` veya `split=exam` ekleyin. Sentetik şema denemelerinde her zaman `synthetic=true` kullanın. Bu alanın eksikliği de gerçek görünüm doğrulamasını durdurur. İzin ve günlük kaynağının doğruluğu dışarıdan ayrıca doğrulanmalıdır. Dosya özeti tek başına kayıt kaynağının kimliğini ispatlayamaz.
4. Açılmamış sınav için önceden kilitli JSON içinde `split=exam`, `model` ve `tool` alanlarına aday ve silver32.py SHA-256 değerleri, `captures` alanına sıralı capture.json özetleri konur. Aynı komuta `--split exam --lock kayıt.json` eklenir. Ön kayıt, üretici kimliği, kaynak kodu, izin ve bağımsız küme denetimi ayrıca yapılmalıdır. Geliştirme klasörü olumlu nihai karar veremez.

A1 doğrulayıcısı orijinal ayarları, etkin optimized=1 ve pass_path=7 yolunu, başlangıcı, ısınmayı, atlamayı, zaman sırasını ve iki günlüğün eşleşmesini zorunlu tutar. Model yalnız X alır. Sadece kararlı, geçerli ve HUD dışı konumlar kullanılır. A1'in `_appearance` ölçüleri ve kareler arası toplamlar korunur. Aynı X, sahne, aile veya oturumun tekrarı bağımsız örnek sayılmaz.

## Karar

`appearance.groups` sabit ve hareketli alanları ayırır. Hareket uzunluğu 0,05 piksele kadar sabittir. `rows` her maskenin payda ve kapsamını içerir. Aile ortalaması, aileler arası p95, yüzde 95 aralık, en kötü marj ve tekrar gürültüsü ayrıca saklanır. `worst` kabul edilmiş kayıtlar içindeki sıfır tabanlı sıradır. Bir alt grupta 64 geçerli konum ve sekiz bağımsız aile yoksa olumlu karar çıkmaz.

Uzaklıklar için marj min(0,01, 0,25 × X uzaklığı) eksi aday uzaklığı. Kazanç 0,90–1,10, enerji 0,81–1,21, kosinüs en az 0,95, dik RMS en çok 0,005, zayıf alanda ortalama değişim en çok 0,002. Etki sınırı 0,01 RGB normu. İlgili sınıra kalan uzaklıktan R2'nin ideal değerden sapması düşülür. Bu ihtiyat payı ile sınır ayırt edilemiyorsa BELİRSİZ. Bu pay eklense bile ihlal varsa KALDI. MAE kazancının aile bazlı güven alt sınırı 0,0001'i ve tekrar gürültüsünü aşmalıdır. Doğrulanmış çift yoksa ÖLÇÜLMEDİ.

Bu karar yalnız §11D görünüm sınırlarına ilişkindir. On dosyalı şema bütün malzemeleri, oyun etkisini, izleri veya hale korumasını tek başına doğrulamaz. §16F için bağımsız ek kanıt gereklidir. Kırpma veya iz Silver'da görülse bile eğitim hedefi sayılmaz.
