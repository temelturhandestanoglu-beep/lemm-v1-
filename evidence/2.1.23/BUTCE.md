# Odaklı NR ve bellek sınırı

[Asıl 67 çağrı deneyi](GECIS.md) sabit maliyetli işçi kullanır. [Ek deney](../../tests/lab222/grid_budget223.py) üretimin `NetworkEstimate`, `NetworkBytes`, `FrameBytes`, `VramAdmits`, `SelectGrid`, `EnsureFrameNetwork`, `EnsureNetwork`, çalışma boyutu ve geçiş sayısı kararlarını aynı sürücüde birleştirir. [GCC sonucu](budget-gcc.txt) ile [Clang sonucu](budget-clang.txt) tüm sınır durumlarında aynı.

## Bulgular

**KALDI** · Doğrudan istek, bellek boşluğunun geri dönmediği basınç deneyinde çalışan ağı bırakıp yenisini de başlatamadı. İlk istekte `Drain` ile `ReleasesDone` ikişer defa çağrıldı. Her ikisi de denetimli sayaçtır. Buradan saniye cinsinden bekleme çıkarılamaz. Sanal saatte 9.999 ms’de tekrar denenmedi. 10.000 ms’de yeterli alan sağlandığında işçi başladı ve kontrollü tamamlanma ardından 70. çağrıda 70 kimlikli sonuç alındı. Bu deney gerçek Black Flag oturumunun aynı bellek baskısını yaşadığını göstermez.

| Yeni ızgara için gerekli ek alan | Hareket RG16F | Jitter dönüşümü RG32F |
|---|---:|---:|
| Ağ | 1.296.695.296 | 1.296.695.296 |
| Kare tamponları | 102.629.376 | 102.629.376 |
| Güvenlik payı | 67.108.864 | 67.108.864 |
| Doğrudan ağ kabul eşiği | 1.466.433.536 | 1.466.433.536 |
| Present için ilave döndürülmüş yüzeyler ve kılavuzlar | 25.657.344 | 42.762.240 |
| İlk tam boy FP16 geri dönüş yüzeyi | 20.428.800 | 20.428.800 |
| Present ile yeni ve eski ağı birlikte tutma eşiği | 1.512.519.680 | 1.529.624.576 |

Tablo bayt cinsinden **kabul tahminidir**. Eski ağın 1.542.688.768 baytlık tahmini mevcut kullanıma dahildir. Doğrudan istek, çalışma ızgarası seçildikten sonra yalnız kendi işçi maliyetini sorgular. Present ise ileriye dönük ilave yüzeyleri de hesaba katar. İki satırın farkı fiziksel bellek kazancı olarak yorumlanamaz. Gerçek tepe ve yerleşik bellek **ÖLÇÜLMEDİ**.

- İki hareket biçimi ve kapalı / otomatik DRS için Present yolunda toplam 32 senaryo çalıştı. 12 istekte eşik karşılandı, 20’sinde eski ızgara korundu. 2.176 çağrının tümünde giriş ve sonuç kimliği aynıydı. Hiçbirinde boş cevap, `Drain` veya `ReleasesDone` çağrısı saptanmadı. Eşiğin 1 bayt altı, tam eşik ve 1 bayt üzeri, tek kuyruk, bilinmeyen bütçe, sıfır kullanım ve tahminden 64 MiB fazla ölçülmüş ağın iki sınırı sınandı.
- Doğrudan yolda eşik karşılandığında ve bütçe bilinmediğinde işçi başlatıldı. İşçi ilk 67 çağrı sonuna kadar tutuldu. Çalışan ağ yoktu. Tamamlamadan sonra ilk güncel sonuç 68. çağrıdaydı. Eşiğin 1 bayt altında ve 64 MiB fazla ölçülmüş ağla basınç sürünce 8 senaryonun tamamında ilk istekten itibaren ağ yoktu. 67 sayısı deney girdisidir.
- Oturum, bütçe, D3D12 kaynakları, işçi ve saat benzetimdir. Görüntü ya da oyun kaydı kullanılmadı. Varsayılan 16 GiB bütçenin %90’ı içinde kalan kullanılabilir alan ayarlandı. RGBA8 2128×1200 → 1856×1152, hizalı hareket, derinlik yok, tek üretici, RenoDX hızlı yöntem, tam ölçek, INT4 ve Original istek bitleri, katman 0, FP16 ikiz ağ kapalı. Gerçek model yüklenmedi. İş parçacığı, kuyruk ve gerçek bellek sürelerini ancak kart üstünde ölçmek mümkün.

## Tekrar

2.1.22 `63312fbb` ve geliştirme dalında kullanılan kaynaklar ile temel düzenek aynıdır. Linux x64, Python 3.12, GCC 14.2 veya Clang 19.1.7, C++20, -O2, ASan ve UBSan. Temel test önce değiştirilmeden yürür. Tüm sayaç ve kimlik denetimleri geçince ek test 0 döndürür. Bu, riskli durumun yeniden üretildiği anlamına gelir. Ürün davranışı değişmedi.

```sh
CXX=g++ python3 -IB tests/lab222/grid_budget223.py
CXX=clang++ python3 -IB tests/lab222/grid_budget223.py
```
