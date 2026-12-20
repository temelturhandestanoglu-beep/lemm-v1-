# Hızlı geçiş için Vulkan ön hazırlığı

Hızlı modla başlayan veya tek geçişli ağa dönen RenoDX oturumlarında ağ kurulum işçisi, yeni aşamayı kullanıma vermeden önce Interleaved için 9, hareket verisi yokken kullanılan uzamsal yol için 1 işlem hattı hazırlıyor. Hızlandırılmış stil derecelendirmesi etkinse ilgili varyant da hazırlanıyor. Bu işlem sırasında gönderim ve ayar kilitleri serbest. Yeni iş parçacığı, GPU komutu veya kare görüntüsü oluşturulmuyor. Sürücü derlenmiş programlar için bellek kullanabilir.

Hazırlık ağın hazır olmasını geciktirebilir. İlk açılışta normal tek geçiş seçiliyse varsayılan olarak bu süre ödenmez. Aynı ağ içinde ilk kez normal tek geçişten hızlıya dönülürse derleme o karede yapılabilir. Hareketli yolda 9 işlem hattı, hareket bilgisi olmayan yolda 1 işlem hattı gerekiyor. Hızlı yolun görüntüleri her durumda ilk kullanımda ayrılıyor.

| `LEMMY_217_FAST_WARMUP` | Davranış |
|---|---|
| Tanımsız | Hızlı açılış ve tek geçişli ağa geçiş sırasında hazırla |
| `0` | Ön hazırlığı kapat |
| `1` | Normal tek geçişli ilk açılışta da hazırla |

İptal, iki derleme arasında denetleniyor. Bir programın uzmanlaşmış varyantları eksik kalırsa o programın nesneleri temizleniyor. İlk kullanım eksik programı yeniden deneyebiliyor. `RenoDX fast warmup` ve `RenoDX fast first use` satırları CPU süresini gösteriyor.

## Geçmiş ve görüntü ömrü

Hareket girdisi kaybolduğunda veya normal moda dönüldüğünde önceki sonuç geçersiz kılınıyor. İlk geçerli karede iki yuva yeniden hesaplanıyor. Aynı boyut ve preset ile geri dönülürse mevcut 64 kayıtlık bekleme süresinde aynı görüntüler kullanılabiliyor. Hızlı modlar arasında sürekli gidip gelmek her seferinde yeni bir kopya biriktirmiyor. Uzun süre kullanılmayan görüntülerin serbest bırakılması, kayıt sınırının yanı sıra GPU tamamlanma koşuluna bağlı. Çözünürlük veya preset değişiminde uyumsuz görüntüler ayrıca kullanımdan çıkarılıyor.

Hareket bilgisi yokken 10 numaralı işlem yalnız giriş ve ağ çıkışını okur. Kılavuzlu filtrenin hesaplama ve kutu filtresi işlem hatlarını yüklemez. Vulkan aynı shader içindeki diğer dalların bağlarını da geçerli görmek istediğinden bunlara ayrı birer 1 × 1 görüntü verilir. Önceki adayın bu işlem için ayırdığı ham görüntü boyutu 3840 × 2160 ağ girişinde 4 × 3840 × 2160 + 6 × 16 × 960 × 540 = 82.944.000 bayttı. Şimdi yedi bağ toplam 100 baytlık ham piksel alanı kullanır. Sürücü hizalaması ve sayfa maliyeti eklenir. Bu hesap oyun VRAM sayacındaki düşüşü göstermez.

Karşılaştırmada 11040b2 sürümündeki boyutlandırma ile yeni 1 × 1 bağları aynı SPIR-V üzerinde çalıştırıldı. İki işlevde, tamamen eksik ve aralıklı hareket verisiyle toplam 288 karedeki 7.962.624 RGB baytının tamamı eşleşti. Vulkan eşzamanlama ve nesne doğrulamasında hata yoktu.

## Test sonuçları

- [fast_warm217.py](../../tests/lemmylevni2/fast_warm217.py) gerçek kayıt kodunu Vulkan çağrı benzetimiyle 2128 × 1200 boyutunda çalıştırdı. İlk Interleaved kaydında oluşturulan işlem hattı sayısı 9'dan 0'a düştü. Ön hazırlık sırasında ek görüntü sayısı 0. İptal, üçüncü derlemede hata, yeniden deneme, normal 1 → hızlı, normal 2 → 1 → hızlı, 128 normal mod değişimi ve 128 hareket kesintisi sınandı. Aralıklı 2, 3, 8, 32 ve 63 karelik kayıplarda ek görüntü oluşmadı. Tamamlanmamış GPU işi varken 70 kayıt boyunca önceki görüntüler korundu. Tamamlanınca bırakıldı. AddressSanitizer ve UndefinedBehaviorSanitizer açıktı. Yerel LeakSanitizer kapalıydı.
- [fast217.cpp](../../tests/fast217.cpp) Mesa lavapipe, üretim SPIR-V kodu ve sentetik ağla 128 × 72 çözünürlükte çalıştı. Hareket vektörleri mevcutken, yokken, kesintiliyken ve her karede geçmiş sıfırlanırken dört ayrı 72 karelik dizide ön hazırlık açıkken ve kapalıyken 2.654.208 pikselin tamamı eşleşti. Khronos ve eşzamanlama doğrulamasında hata görülmedi.
- İki gereksiz işlem hattı kaldırılmadan önceki adayda, yazılımsal Vulkan ile örnek bir koşuda ilk Interleaved kullanımında işlem hattı bölümü 983,683 ms sürdü. Ön hazırlıkla aynı bölüm 0,001 ms ölçüm çözünürlüğünün altında kaldı. Hazırlık aşamasında Interleaved 1.002,544 ms ve stil dahil uzamsal bölüm 1.490,625 ms sürdü. Bu süreler işin hangi aşamada yapıldığını gösteriyor. Fiziksel ekran kartında oyun kare zamanı veya model kalitesi ölçülmedi.

Vulkan başlıklarının bulunduğu dizini `LEMMYLEVNI_VULKAN_HEADERS` ve derlenmiş RenoDX programlarının dizinini `SPV_DIZINI` olarak tanımladıktan sonra depo kökünden çalıştırılabilir.

```sh
python3 -I -B tests/lemmylevni2/fast_warm217.py
bash tests/fast217.sh "$SPV_DIZINI" --prior-auto
```
