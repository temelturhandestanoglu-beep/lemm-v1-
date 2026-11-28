# HF4 son düzeltme incelemesi

**Kaynak hazır.** Kritik 0, önemli 0, küçük 0. Önceki incelemenin tek küçük bulgusu kapandı.

`64eb916841dab051fd268a6f8592b1a07419dedf` ile `06222f809475575e7edabd990bdbf56f089eaabc` arasında iki dosya değişti. `packaging/v110/test_historical_contracts.py` içinde güncel fork sürümüne ilişkin üç beklenen değer ve bir yorum HF4 ile eşleşiyor. Geçmiş sürüm fixture’ları, ürün/dosya sınırları, ABI kontrolleri ve karşılaştırma biçimleri korundu. `provenance/mochi110-upstream.json:10010` artık başlığın aynı preset ve kurulu kapasite içindeki yeniden kullanım sözleşmesini belgelediğini doğru aktarıyor.

Önceki 60 dosyanın 59’u birebir aynı. Yeni JSON, temel HF3 revizyonundan itibaren değişen 61 dosyanın güncel SHA-256 değerlerini içeriyor. HEAD ve temiz çalışma ağacı kontrol edildi. Kaynak değiştirilmedi. Bu incelemede testler tekrarlanmadı. Son Windows derlemeleri, iş akışları, PE ve ZIP doğrulamaları teslimin ayrı koşullarıdır. Fiziksel oyun/GPU davranışı ve eski 187 ms aralığındaki iç çağrı değerlendirme dışıdır.
