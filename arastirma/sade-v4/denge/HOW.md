# Sade V4 3.00 araştırmasını yeniden çalıştırma

V3 ürün kodu sabit. Örnekler yazılımsal Vulkan ve CPU hesaplaması. Kurulum dosyası veya çıkarım modeli içermez. Klasörleri koruyarak arşivi açın. İlk denetim için yalnız Python 3.11 veya üzeri ve bir C++20 derleyicisi yeterli. Doğrulamada Python optimizasyonunu açmayın.

```bash
sha256sum -c SHA256SUMS
cd denge
python3 -B red.py
python3 -B score.py
python3 -B summary.py
python3 -B verify.py
g++ -std=c++20 -O2 exhaustive.cpp -o /tmp/sade-reversal
/tmp/sade-reversal
```

red.py --require-clean önceki Weave bulgusunu kasıtlı olarak reddeder. verify.py başarısı verilerin tutarlı olduğunu ifade eder. Adayın bütün eşikleri geçtiği anlamına gelmez. summary.py ayrıntılı ortalamayı, en kötü koşulu ve gerileme sayısını evidence/scores.json içine yazar. Eşitlik toleransı 1e−10. Her sahne ve ağ eşine aynı ağırlık verilir. Küçük değer her zaman iyi değildir. Örneğin ayrıntı genliği bir hata ölçüsü değildir.

## CPU

NumPy ve Pillow yüklü, yazılabilir bir kopyada denge klasöründen çalıştırın. Kayıtları yeniden üretir. Kaynak JPEG'ler arşivdeki data ve textures dizinlerinde. Bunlar ana deponun parçası değildir. İlk komutun denetimleri yukarıdaki denetimleri de çalıştırır.

```bash
bash repeat.sh data textures
```

proxy.py için eksik destek sıfır, geçerli komşu desteği bir. Duvar onarımı ve Look geçmişi CPU karşılaştırmasında yok. clipsoft iki orta örneğin ortalamasıdır. shortlist.py yalnız keşif içindir. Akıştaki artışları yorumlamak için FLICKER.md ve REVERSAL.md belgelerine bakın. ablation.py tanı için ağırlığı ilk ölçüm karesinden alır. Gerçek adaylar ek geçmiş saklamaz. realtex.py kaynak görüntülerde 60 piksel kenarı dışarıda bırakır. 280 adet 128 × 46 bölgenin parlaklık sıralamasında yüzde 20 ve 50 konumlarını alır. Sonuç, hareket kaydı ile karşılaştırma değildir.

## Vulkan

Tam depo ve V3 SPIR-V dosyaları gerekir. Hazırlık için arastirma/sade-v4/TEKRAR.md ve .github/workflows/sade-v4.yml içindeki Ubuntu adımlarını kullanın. C++20, Vulkan başlıkları, glslangValidator, spirv-val ve libshaderc.so.1 gerekir. Aşağıdakiler depo kökünden çalışır.

```bash
h=arastirma/sade-v4/denge
sha256sum -c arastirma/sade-v4/v3.sha256
bash "$h/static.sh" split band leanfix
GEN=edge bash "$h/static.sh" clip2 clip1 clipsoft
GEN=center bash "$h/static.sh" calm bound balance
python3 -B "$h/cost.py"
bash "$h/replay.sh" "$V3_SPV" "$(mktemp -d)"
```

Ana veri ile test çıktıları karşılaştırılır. Farklı derleyici ve yazılımsal sürücü sürümlerinde birebir eşleşme beklenmeyebilir. Hata enjeksiyonu, okunan B katkısını iki bölgede kasıtlı olarak değiştirir. Bu hata gerçek oyundaki görülme sıklığını ölçmez. Deneylerde geçici confirm/run.sh çağrısı çalıştı ve kaynak içeriği eski durumuna getirildi. Hazırlık testleri ve başarısız derleme kare sayısına katılmaz.
