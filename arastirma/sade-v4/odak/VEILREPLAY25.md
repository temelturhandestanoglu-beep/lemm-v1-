# Sade V4 · Ayrılmış 25. seri sınavını yeniden hesaplama

Sonuçlar [PHASEVEIL25.md](PHASEVEIL25.md) belgesinde. 3,00 gücünde Witness'ın aday olarak önceden sabitlenmiş tek sınavı. V3 karşılaştırma referansıdır ve kullanımda kalır.

Arşivi açın. Python 3.10 veya üstü ve NumPy ile arşiv klasöründe şu komutu çalıştırın.

```
python3 -B veilreplay25.py > tekrar.csv
```

Kod 2 ham RGB8 kaydının ve puan dosyasının SHA-256 değerlerini denetler. Her konum ve maske yeniden hesaplanır. Sonra 12 koşul ve 7 yöntemin sayısal ölçümleri, 5×5 pencereleri, yörünge dilimleri ve renk sıçramaları tekrar hesaplanır. Satır sırası dahil 84 sonuç measurements.csv ile eşleşmelidir. Önceki çalıştırmanın C++ günlükleri yalnız belgedir. Betik yeni Vulkan, ağ veya oyun çalıştırmaz. İkili özetleri ilk ölçümü tanımlar, arşivde çalıştırılabilir dosya veya sürüm paketi yoktur.

Bu bağımsız sınavın ardından aynı sahnelerde yapılacak çalışmalar geliştirme sayılmalıdır. Ayrı 25. seri geliştirme paketi diğer koşulları içerir.
