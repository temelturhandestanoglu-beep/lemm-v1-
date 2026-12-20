# 2.2.1 · Son görüntüden AMD MFG hazırlama ve üretim

2.2'de FSRFG geri çağrısı, yükseltici bulunmadığında yalnız OpenFG için son görüntü kılavuzlarına izin veriyordu. Bu yüzden hazır hareket ve derinlik kaynakları bile tek başına AMD kare üretimini başlatamıyordu.

## Kareyi kabul etme koşulları

Her iki DXGI oluşturma yolunda da özel AMD sağlayıcısı bağlanamazsa son görüntü isteği `false` döndürür. Bu yolda standart FSR bağlamı oluşturulmaz. Sağlayıcı bağlandıktan sonra `EvaluateState` artık standart FFX modülünün hazır olmasını beklemez.

Kaynak kareyi hazırlarken `Dispatch`, iki kılavuzun da o kare için kabul edildiğini doğrular. Duraklama sonrası doğrudan güncel yuva seçilir. `FinalInputs221` kaynakların ayrı olduğunu, kare numarasını, ekran boyutunu ve RG16F hareket ile R32F derinlik biçimlerini denetler. Süre için kaynak kare aralığı kullanılır. Bu yolda hareket çevirme, asenkron çalışma ve yeniden izdüşüm kapalıdır.

FFX hazırlaması ve komut listesinin kapatılması başarılı olduktan sonra liste kuyruğa gönderilir. Ardından `PreparedFrames221` kare numarasını, giriş türünü ve geçmiş sıfırlama kararını saklar. Bir yuva yeniden kullanılırsa veya bağlam kapanırsa eski hazırlama sonucu o yuvaya yazılamaz. Kaynaklar bırakıldığında, özellik kapatıldığında ve bağlam kurulurken bekleyen kayıtlar silinir.

Geri çağrı tam kare numarasını bir kez tüketir. Geciken çağrı yeni karenin kılavuz bayrağını kullanmaz. Eksik kayıt, tekrar, sıra gerilemesi, sahip değişimi, kapanış veya geçersiz çıktı durumunda üretilen kare sayısı sıfırlanır. Oyun yükseltici kullanmaya başlarsa normal yükseltici kontrolleri korunur. İlk gerçek kare henüz yokken üretim yapılmaz.

## CPU doğrulaması

İlk denetim 2.2 kaynaklarında AMD son görüntü bağlantısını bulamadı. Yeni `tests/lemmylevni2/finaldispatch221.py` üretim kodundan giriş denetimini, yuva yönetimini, geri çağrının ilgili bölümlerini ve sağlayıcıya gönderimi alıp C++20 ile derler. Aygıt ve sağlayıcı taklit edilir. Linux üzerinde GCC, ASan ve UBSan ile aşağıdaki denetimler geçti.

| Denetim | Sonuç |
|---|---|
| Geçerli ve hatalı kılavuzlar | 100.000 kabul, 1.200.000 ret |
| Gecikme, tekrar, giriş geçişi ve sağlayıcı hatası | 10.000 döngü |
| 22 iptal koşulu | 220.000 iptal, aynı sayıda başarısız yeniden deneme |
| `cadence22.py` ile uyumluluk | 1 milyon AMD kuyruk işlemi, 2.000 yeniden boyutlandırma, 42 bellek ayırma hatası, XeFG ve OpenFG denetimleri geçti |

```bash
python3 -I -B tests/lemmylevni2/finaldispatch221.py
AMD22_SRC=../amd221 python3 -I -B tests/lemmylevni2/cadence22.py
```

İkinci komut, uyarlanmış AMD sağlayıcısının kaynak dizinini kullanır. Bunlar CPU testleridir. DX12 komutlarının GPU'da tamamlandığını, sentetik derinliğin görüntü kalitesini, gerçek kare çarpanını ve sunum aralıklarını doğrulamaz. Bunlar için oyunda ölçüm gerekir.
