# Normal matrisin ikinci satırı · ölçüm öncesi düzeltme

[İlk plan](PAIRWEIGHT-PLAN.md) 743decb. Amaç fonksiyonunun son terimi wρ² ‖q − p‖². Türevi her iki köşegene de wρ² ekliyor. Planın ilk köşegeni doğru. İkinci köşegende bu terim atlanmış. Doğru denklem

    a = 1 + ρ²
    d = 2 − w + wρ²
    k = (1 − w)ρ + wρ²
    Δ = ad − k²
    p = (dU + kwV) / Δ
    q = (kU + awV) / Δ

d ≥ 1 ve k² ≤ ρ² olduğundan Δ ≥ 1. w=1 için köşegenler eşit ve çözüm Balance ile aynı. w=0 için eski Coupled çözümü korunuyor.

Ölçüm öncesinde ilk formülün [bağımsız artık sistemi](test_pairweight.py) ilk kümede 98.304 sayının 89.300’ünde uyuşmadı. En büyük mutlak fark 0,31887569. Uç değer sınavında 89.271 fark, tepe 1,96374425. Simetri ve kaynak yapısı testleri geçti. Başlatma komutu test başarısızlığında kesildiği için ilk formülle GPU çalıştırması veya sahne sonucu yok. Ana sonuç dosyaları etkilenmedi.

Aynı 16.384 girdi, 1e−13 mutlak eşik ve sıfır bağıl tolerans korunuyor. Hipotezler ve güven katsayıları ilk plandaki gibi. Yalnız yukarıdaki cebirsel terim ve onu kullanan uygulama düzeltildi.
