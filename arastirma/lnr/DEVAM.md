# Son doğrulanmış durum

**A1, mod 0.** 20261231T100545Z-evaluate-035cccdd koşusu, temiz 8e3c848ea4e5f1422c4365191a5d1a4861c76504 kilidiyle açılan ilk sınavdır. Tekrar için hazırlanmış Linux ortamında araştırma dizininden şu komut kullanılabilir.

```bash
. .work/fresh/bin/activate && python lnr.py verify && python lnr.py replay --model model/A1.lnm --input data/example.lnr
```

Yeni kurulum [README](README.md) ile başlar. Eğitimden yeniden üretim `python lnr.py train --stage A1 --preset full`. Beklenen SHA-256 `ffce5e0da7689ad92ac1eb67cee2903ff3f2fdb801d7ac1104848b66a87226bb`. A2 veya A4 için bu koşunun last.pt dosyası gerektiğinde tekrar oluşturulabilir. Son ağırlık yerine seçilen 400. adım başlangıçtır. Tam kurulumun sağlam deneyleri, elenen koşular ve ilk hatalar [sonuç](SONUC.md) ve [günlükte](evidence/hatalar.md).

## Bir sonraki karar

Yeni geliştirme sahnesinde **tek sabit A1** ile izinli bir X, R, tekrar kaydı alındığında aşağıdaki komut görünüm açığını ölçer.

```bash
python lnr.py evaluate --reference .work/capture --model model/A1.lnm --mode 0
```

[Biçim](docs/referans.md). İlk soru hareketli yüzeylerde düşük kalan etkinin gerçek Silver Optimized Quality + Sade V3 2,00 hedefi için de zayıf olup olmadığı. Eksik koşullar için sentetik T sonucu kullanılmayacak. Eş kaydı olmadan görünüm kararı açık. Kabul için yeterli bağımsız sahne ve fiziksel ölçüm ayrıca gerekecek. Gelecekte eğitim, eşik veya kod değişirse lacquer ve trellis artık kör sınav değildir. Yeni bir aile ayırın. Ürün değişikliği, yayın veya çalışan oyuna bağlantı bu deneyin parçası değildir.
