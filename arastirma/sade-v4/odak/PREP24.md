# 3,00 · Duvar, yansıma ve ilk açık kareler

**Ürün kararı değişmedi.** [23. serinin dört adayı](ORCHARD.md) elendi. Sonraki araştırma henüz tam CI serisi veya donanım denemesi değil. [Bağımsız hareket sahnesi](RETURNLIGHT-SCENE.md) ve [değerlendiricisi](RETURNLIGHT-EVAL.md) hazır. Hiçbir aday bu sınavda çalıştırılmadı.

## Hangi varsayımlar kaldı?

1. [Yansıma](ORBITBAND.md) ham renk değişimini türev sınırıyla denetledi. [Tek kanal testinde](ORBITBANDPROBE.md) P hareketinin RGB8 renk aşımı sayısı önceki Guard.turn'da 518, yeni 1/32 modelinde CPU'da 1.707 ve [yazılımsal Vulkan'da](REFLECTVK.md) 1.709 oldu. [Yeni 72 yüzey](BANDFIELD.md) daha düşük RMS'ye rağmen 46 yenilgi gösterdi. Yalnız ham renk denetimi yetersiz.
2. [Geçerli geçmişteki düzeltme](WALLCONTRAST.md) öncesine dönmek, sekiz koşulda da Plum’a göre izi azalttı. Geçiş anında yerel hata arttı. [Alt sınır](WALLSPAN.md) ikinci ağın düz 60 koşulunda erken iz toplamının bile V3'ün altı yaştaki toplamını aştığını gösterdi.
3. [İlk açık karelerde](EARLYCONTRAST.md) yalnız güncel katkıyı değiştirmek dokuda ve aydınlanmada iyi, düz duvardaki dalgalanma için kötü sonuç verdi. Güven sıfırdan pozitif değere geçerken açılma koşulu henüz sona ermemiş olabiliyor. Yalnız sıfır/pozitif değişimini geçmişin geçerli hâle gelmesi saymak doğru olmaz.
4. [Yedi çıktıdaki alt sınır](PATHLIMIT.md) erken geçişe müdahale edince toplamda düşüyor. İkinci ağın düz 60 koşulunda en iyi sırayla bile 861 adreste birleşik kayıp var. Bu tercih sıraları geleceğe ve olaysız eşe erişiyor. Gerçek yöntemin gerçekleştirdiği bir kazanç yok.

İki duvar çalışmasının her birinde 768 yerel yazılımsal Vulkan karesi var. Bunlar 379.776 CI karesine eklenmedi. Yerel veri V3 ve önceki aday karşılaştırmaları için önceki ölçümle kilitli. Ortalama FPS, düşük yüzdelikler, giriş gecikmesi, oyun kararlılığı ve donanım sonuçları eksik. Yalnızca 3,00 araştırılıyor.

## Kaydedilmiş sonuçları denetleme

[Kurulum ve ana testler](ORCHARD-REPLAY.md). Tam depoda, Odak dizininde şu komutlar çalışma kayıtlarını değiştirmez.

~~~sh
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for job in orbitband orbitbandprobe bandfield reflectvk wallspan pathlimit; do
  python3 -B "$job.py"
done
python3 -B -m unittest test_orbitband test_orbitbandprobe test_bandfield test_reflectvk \
  test_wallcapture test_wallcontrast test_wallspan test_earlycapture test_earlycontrast test_pathlimit \
  test_returnlight_eval test_returnlight_scene
~~~

## Tam tekrar

Hesaplamalar ayrı kopyada mevcut kayıtların üzerine yazabilir. Önceki deneyle aynı derleyici ve Mesa ortamı, dondurulmuş görüntü ve ikili dosyalar gerekir. DATA dokuz JPEG’in dizini. INIT, [Orchard üreticisinden](orchardshader.py) gelen derleme kaynakları. OLD, [önceki Orchard yüzey kaydının](ORCHARDSURFACE.md) klasörü. Hem ikililer hem kaynaklar ve ham ölçümler kontrol edilir. OLD üretmek için `orchardsurface.py --capture` kullanılır. Çalışma ortamına göre oluşan derleyici çıktısının önceki SHA-256 değerleriyle uyuşması gerekir. LATE ve EARLY yeni oluşturulacak iki boş yol.

~~~sh
set -eu
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
python3 -B orbitband.py "$DATA"
python3 -B orbitbandprobe.py --check
python3 -B bandfield.py --check
python3 -B reflectvk.py "$INIT/plum_clean.comp"
python3 -B wallcapture.py "$OLD" "$LATE"
python3 -B wallcontrast.py "$OLD" "$LATE"
python3 -B wallspan.py "$OLD" "$LATE"
python3 -B earlycapture.py "$OLD" "$EARLY"
python3 -B earlycontrast.py "$OLD" "$EARLY"
python3 -B pathlimit.py "$OLD" "$LATE" "$EARLY"
~~~

## Erken ve geç durum için tek denklem

[Üç ortak çözüm](CENTERLINE-PLAN.md) ayrıca 768 yerel yazılımsal Vulkan karesinde çalıştırıldı. [Doku ve hareket karşılaştırması](CENTERSTATS.md) ile [denetlenebilir RGB8 arşivi](WALLREADER.md) önceki iki tanıdan ayrı tutuldu. Tam depoda CENTER ve WEIGHTED yeni oluşturulacak dizinler olmak üzere aynı kurulumda şu komutlar çalışır.

~~~sh
python3 -B centerline.py "$OLD" "$CENTER"
python3 -B centerstats.py "$OLD" "$CENTER"
python3 -B -m unittest test_centerline test_centerstats test_wallreader
python3 -B pairweight.py "$OLD" "$WEIGHTED"
python3 -B weightstats.py "$OLD" "$WEIGHTED"
python3 -B -m unittest test_pairweight test_weightstats
python3 -B responsecost.py "$INIT/plum_clean.comp"
python3 -B wallpack.py Sade-V4-Duvar-24.zip "$OLD" "$LATE" "$EARLY" "$CENTER" "$WEIGHTED"
~~~
