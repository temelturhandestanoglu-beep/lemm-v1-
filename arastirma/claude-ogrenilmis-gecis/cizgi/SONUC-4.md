# Sonuç 4: 3,00 görülmemiş sahnelerde (23 Aralık 2026, 04:21)

Yazılımsal ölçüm: Mochi'nin gerçek büyük ağı, 640×384, yazılımsal Vulkan, görülmemiş 10 sahne, tek puanlama. Oyun ve RX 9070 XT değil. Tam çıktı `sinav4-sonuc.txt`, sınırlar `ON-KAYIT-4.md`.

## Üç zorunlu ölçü, 3,00

| Ölçü | Üçüncü sınavın sahneleri (görülmüş) | Yeni sahneler (görülmemiş) |
|---|---|---|
| Ortalama kenar izi | 2,815, sınır 2,836: **geçti** | 1,860, sınır 1,808: **kaldı** (%3) |
| Açık duvar izi | 0,866, sınır 1,000: **geçti** | 0,890, sınır 1,000: **geçti** |
| Kask arkasındaki ton farkı | 1,322, sınır 1,351: **geçti** | düz koyu duvar 1,198 / 1,584: **geçti**; tuğla duvar 1,588 / 1,242: **kaldı**; yavaş dönüş: açılan şerit çok dar, ölçülemedi |

Kayıtlı sınırlara göre 3,00 dördüncü sınavdan **kaldı**. 2,00 bütün sınırları geçti (kenar izi 1,768, Gerçek 2 1,808).

3,00'te bir sınır daha kıl payı aşıldı: bir sahnede kontrast ilk Sade'nin 1,0103 katı (sınır 1,01). Azalma değil, artış.

## Sahne sahne kenar izi, 3,00

| Sahne | İlk Sade | Önceki kural | Bu kural | Gerçek 2 (2,00) | Gerçek 3 (3,00) |
|---|---|---|---|---|---|
| kask-koyu | 1,783 | 0,943 | **0,731** | 0,818 | 1,010 |
| kask-tugla | 3,709 | 3,184 | **2,851** | 3,074 | 4,599 |
| acik-duvar2 | 2,563 | 1,054 | **0,890** | 0,920 | 1,256 |
| kamyon | 0,987 | 0,508 | **0,476** | 0,478 | 0,717 |
| capraz | 2,871 | 2,083 | **1,895** | 1,820 | 2,555 |
| sutun | 6,909 | 6,272 | **5,986** | 5,172 | 6,690 |
| sis | 1,291 | 0,510 | **0,409** | 0,603 | 0,932 |
| asagi | 2,526 | 1,867 | **1,643** | 1,581 | 2,532 |
| **Ortalama** | 2,830 | 2,053 | **1,860** | 1,808 | **2,536** |

Son sütun puanlamadan **sonra** eklendi: Mochi'nin ağı aynı sahnelerde kare başına üç kez gerçekten çalıştırıldı. Sınırlar 2,00'lik Gerçek 2'den alınmıştı, çünkü 3,00'ün gerçek karşılığı elimizde yoktu. Bu sütun geçti saymak için değil, 3,00'ün gerçek yöntemde de ne kadar iz bıraktığını görmek için.

Bu kural 3,00'te, sekiz sahnenin sekizinde de gerçek üç geçişten az iz bırakıyor (ortalama %27 az).

Tuğla duvarda ton ölçüsü 2,00'lik görüntüye göre alınıyor. İlk Sade orada şeridi 2,00 gücünde bırakıyordu; ton farkı az, şeridin çizgisi fazlaydı (3,709). Gerçek üç geçişe göre ölçülünce bu kural 4,639, ilk Sade 5,524. Sekiz sahnenin ortalaması 3,195 ve 3,551; yalnız `kask-koyu`'da ilk Sade önde (2,731 / 2,883). Bu da sınavın sınırını değiştirmiyor.

## Ekstrapolasyon'a göre (puanlamadan sonra ölçüldü)

Hedef yalnız Gerçek 2'yi değil, Ekstrapolasyon'u da geçmekti. Aynı sekiz sahnede kenar izi:

| Sahne | Sade 2,00 | Ekstrapolasyon 2,00 | Sade 3,00 | Ekstrapolasyon 3,00 |
|---|---|---|---|---|
| kask-koyu | **0,735** | 0,751 | **0,731** | 0,872 |
| kask-tugla | 2,674 | **2,318** | **2,851** | 2,895 |
| acik-duvar2 | **0,820** | 0,918 | **0,890** | 1,187 |
| kamyon | 0,477 | **0,376** | 0,476 | **0,440** |
| capraz | 1,765 | **1,428** | 1,895 | **1,737** |
| sutun | 5,694 | **3,874** | 5,986 | **4,576** |
| sis | **0,415** | 0,419 | **0,409** | 0,504 |
| asagi | 1,564 | **1,241** | 1,643 | **1,619** |
| **Ortalama** | 1,768 | **1,416** | 1,860 | **1,729** |

Ortalamada Ekstrapolasyon önde: 2,00'de %20, 3,00'te %7. Kask ve düz duvarda Sade önde ya da eşit; fark en çok hızlı geçen sütunlardan geliyor (3,00'te o sahne çıkınca Sade 1,271, Ekstrapolasyon 1,322). Görüntüde Sade önde: 2,00'de Gerçek 2'ye uzaklık 1,743 ve 2,538 kod, renk farkı 0,621 ve 0,933.

## 2,00'nin üstünde ne kaldı

En kötü sahne `sutun`: üç yakın sütun arka plandan hızlı kayıyor, her karede 36 piksellik şeritler açılıyor. 2,00 de orada Gerçek 2'nin üstünde (5,69 / 5,17).

## Denenip alınmayanlar

Hepsi 3,00, üçüncü sınavın sahneleri; kenar izi ortalaması.

| Deneme | Kenar izi | Neden alınmadı |
|---|---|---|
| Yeni açılma bilgisi yalnız dönen kamerada (03:55'teki kural) | 2,820 | yürüyen nesnenin arkasında güç şeridi bırakıyor (2,57 kod) |
| Duvar bulunmasa da kendi payını sönümle | 2,777 | parmaklıkta kontrast %1,3 düşüyor |
| Duvar bulunmazsa kendi payı tam | 2,981 | sınırın üstünde |
| Çevresi de yeniyse kendi payı tam | 2,846–2,875 | sınırın üstünde |
| Çevresi de yeniyse kendi payı kısmen | 2,828 | ani ışıkta kontrast sınırın üstünde |
| Tuğlada daha temkinli duvar tahmini (dördüncü sınavın sahneleri) | 2,310 / 2,332 | tuğla tonu 1,588 → 1,490, sınıra yetmiyor |

## Pakete giren

Bu kural. Ürün sınamasının 9 bölümü geçti (`tests/sade217.cpp`).
