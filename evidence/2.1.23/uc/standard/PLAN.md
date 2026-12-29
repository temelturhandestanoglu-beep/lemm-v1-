# Standart Silver ile üç kaynağın ortak görüntü deneyi

Bu denetim standart Silver ağının son SDR çıktısına bakar. 320×320 boyutunda denetimli bir sahnede Sade V3 güçleri 1,00, 2,00 ve 3,00 ayrı ölçülür. Aynı koşullardaki son piksellerin eşitliği, Silver Optimized Quality veya gerçek oyun kabulü için yeterli değildir. Ürün FPS'si, fiziksel gecikme, ekran kartı kararlılığı ve doğal sahne kalitesi bu deneyde ölçülmez.

| Kol | Ürün kaynakları | Veri ve SPIR-V |
|---|---|---|
| 220 | `ad0e36ff6a0ab158e46c557c46843413590fe635` tek yayın, kararlılık ve geri dönüş referansı | Orijinal 2.1.20 ZIP |
| 222 | `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` geliştirme tabanı | Orijinal 2.1.22 ZIP |
| candidate | `--candidate` ile tam Git kimliği verilir. Kaynaklar bu kayıttan ayrı çıkarılır | Orijinal 2.1.22 ZIP |

[Denetim betiği](../../../../tests/lab222/standard_three223.py) her kolun çekirdek kaynaklarını, derleme tanımlarını ve test yardımcısını kendi arşivinden alır. ZIP özetleri [ortak planla](../PLAN.md) aynı. İki ZIP'te standart Silver `dlssnr.bin` SHA-256 değeri `2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd`. İki Sade V3 programı ayrıca doğrulanır. Ara yüzey okuması ve değişmiş shader kullanılmaz. Model, paket, kaynak ve çalıştırılabilir ikili dosyalar kanıt dizinine eklenmez.

## Ortak durum

* Sabit CPU sunucusu `e0aa05413f9da57d9d8dd0b14a1d62d4565efc5c` kaydındaki dört doğrulanmış dosyadan alınır. llvmpipe denetimi ve paylaşımlı DEVICE_LOCAL bellek için mevcut test uyarlaması yalnız geçici kopyaya uygulanır. Ağ, V3 ve renk işlemi değiştirilmez.
* Bu kopyada yalnız sahne üretimi, `8bfa168d8acf5b718d45518c34f2af0e6d537dc6` kaydındaki `wave223.py` dosyasının `SCENE` gövdesiyle değiştirilir. Test yardımcısı eski `scene=stripe` etiketini yazmaya devam eder. Gerçek giriş sahne gövdesinin, yeniden üretilen RGB'nin ve çıktıdan değişen piksel sayısının karşılaştırılmasıyla denetlenir.
* Üst yarıda sabit x=160, alt yarıda x=144/152/160/168 kenarı. Gri yüzeyler 40 ve 150, y=160–191 ve x=80–81 renkli çizgi. İlk karede hareket sıfır. Sonraki üç karede alt yarının sol yüzeyinde x hareketi −8 piksel. Derinlik girişi yok.
* Original görünüm için çekirdeğin doğrudan kimlik ayarı kullanılır. `look_mode=false`, çift taraflı koruma kapalı. 2.1.20'de bulunmayan Profile221 gerekli değil. Bu deney INI, menü ve profil aktarımını sınamaz.
* RDNA2 hesap yolu özel CPU sürücüsünde çalışır. Sadece llvmpipe, 32 şeritli gerçek çapraz okuma, senkronizasyon doğrulaması, standart Silver ve tam 153 ağ adımı kabul edilir. İlk kare 2 ağ çağrısı ve 306 gönderim, izleyenler 1 çağrı ve 153 gönderim gerektirir. Biriken geçmiş sayısı 0/1/2/3. Dört tam RGBA8 görüntünün alfa değeri 255 olmalı. Boş, atlanan veya yanlış boyutlu çıktı, uyarı ve doğrulama hatası başarısızlıktır.

## Tekrar ve karşılaştırma

A ve B ayrı süreçlerdir. Her kaynak ve güç için iki kez dört kare alınır. Önce aynı koldaki iki tekrar, ardından 220–222, 220–aday ve 222–aday eşleri karşılaştırılır. Toplam 18 koşu, 72 görüntü ve 72 kare karşılaştırması. En küçük fark bile raporda kalır. İlk hata sonrasında tamamlanmayan koşular başarılı sayılmaz. İsteğe bağlı `--wave` 2,00 ve 3,00 için `wave223.py` özgün düz kontrolüyle sekiz ek kareyi karşılaştırır. Ara yüzey ölçümü bu ayrı karşılaştırmada yer almaz.

Depo kökünde çalıştırın. `LAB` boş, depo dışı bir dizin olmalı. `PRIOR` sabit CPU yardımcısının çıkarıldığı dizin, `ZIP220` ve `ZIP222` doğrulanacak arşivler, `CANDIDATE` sınanacak tam kayıttır. Araçlar Python 3.11+, NumPy, Git, tar, C++20, Vulkan başlıkları ve yükleyicisi, glslangValidator, spirv-val ve spirv-dis. `build` komutu Vulkan başlatmaz.

```sh
tool=tests/lab222/standard_three223.py
nice -n 10 python3 -IB "$tool" --lab "$LAB" build --arm 220 --prior "$PRIOR" --archive "$ZIP220"
nice -n 10 python3 -IB "$tool" --lab "$LAB" build --arm 222 --prior "$PRIOR" --archive "$ZIP222"
nice -n 10 python3 -IB "$tool" --lab "$LAB" build --arm candidate --candidate "$CANDIDATE" --prior "$PRIOR" --archive "$ZIP222"
```

Özel CPU sürücüsü için `VERIFIED` değeri iki kez doğrulanmış `wavecheck.py` raporunu, `ICD` aynı sürücünün özel ICD dosyasını gösterir. Khronos doğrulaması ve eşzamanlama doğrulaması etkin olmalı. Tamamlanmış denemeyi üzerine yazmadan sürdürmek için `--power 2` veya `--attempt b` gibi tekil seçimler kullanılabilir. Karşılaştırma tüm zorunlu kayıtları arar.

```sh
for arm in 220 222 candidate
do
  nice -n 10 python3 -IB "$tool" --lab "$LAB" run --arm "$arm" --verified "$VERIFIED" --icd "$ICD" || exit 1
done
nice -n 10 python3 -IB "$tool" --lab "$LAB" compare
```
