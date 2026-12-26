# Testleri yinelemek

Sade V4 araştırması, temel d6266332. Tüm adaylar geçici kopyada üretilir. Yeniden çalıştırma yazılabilir bir araştırma klasöründe sonuç JSON'larını yeniler. Kurulum, oyuna atılacak shader veya model ağırlığı içermez.

## Hazır ölçümleri inceleme

Arşivin kökünde SHA256SUMS bulunur. Açılmış dizinde Python 3.11+, NumPy ve Pillow ile çalıştır.

```bash
sha256sum -c SHA256SUMS
cd isik
python3 -B first.py
python3 -B report.py
python3 -B test_records.py
python3 -B check_light.py
python3 -B check.py
```

first.py --require-clean özgün hibritin önceden bilinen hatasında kasıtlı olarak başarısız olur. test_records eksik kare sayısını, tekrarlanan koşulu, değişen referans değerini, tutarsız ortalamayı, geçersiz sayıyı, kilit ihlalini ve bozuk yaş kaydını algılamayı sınar. check.py başarısı kayıtların beklendiği gibi olduğunu gösterir. Başarısız adaylar da bu beklentiye dahildir.

CPU deneylerini ve fotoğraftan hesaplanan sayısal karşılaştırmaları yeniden oluşturmak için isik dizininde `bash repeat.sh data` çalıştırılır. Deney arşivindeki dokuz JPEG olduğu gibi kullanılır. Depoda büyük CPU dökümleri, ara taramalar, kaynak görseller ve derlenen programlar yoktur. GitHub'daki kayıtlardan report.py ve check.py ile özetler kontrol edilebilir. Ham CPU incelemesi için deney arşivini veya tekrar komutunu kullan.

## Vulkan ve derleme

Depodaki kaynaklar gerekir. V3 SPIR-V dosyalarını üretmek için ../TEKRAR.md ve .github/workflows/sade-v4.yml içindeki Ubuntu hazırlığına bak. Test düzeneğinde libshaderc.so.1, glslangValidator, spirv-val, Vulkan başlıkları ve C++20 derleyicisi kullanıldı. Aşağıdaki komutlar depo kökünden başlar.

```bash
h=arastirma/sade-v4/isik
sha256sum -c arastirma/sade-v4/v3.sha256
bash "$h/static.sh" shade join ridge
GEN=second bash "$h/static.sh" repair chroma lean
GEN=third bash "$h/static.sh" weave agree resolve
python3 -B "$h/cost.py"
bash "$h/replay.sh" "$V3_SPV" "$(mktemp -d)"
```

replay.sh sıfırdan üretilen işaretli ölçümleri kayıtlarla bayt bayt karşılaştırır. Farklı sürücü ve derleyicide değişiklik olursa çıktılar ayrı klasörde kalır. Deneylerde üç betik ayrı ayrı çalıştırıldı. Her ikili için 1.00 ve 2.00 karşılaştırmaları aynı örneklerde yapıldı. Test ağı tests/fast217.comp. Hata enjeksiyonu sınaması okunan B katkısını iki alan üzerinde kasıtlı olarak kaydırır. B'nin normalde ne sıklıkta yanlış olduğu bu yolla öğrenilemez.

## Ölçüm alanları

- KROW anahtarları koruma/read_ci.py içindeki K ve D'dir. Koyu düz yüzeyin dört hızı ve iki ağı var. Diğer hareketli zeminlerin kesintili ve kesintisiz hâlleri ayrı tutulur. Efektlerde ilk iki kare near1 ve near2. İz alanı, bir kanalda iki kodu aşan fark bulunan piksellerin payı. Kontrol cisim tarafından hiç kapatılmayan bölge. İkinci hareket deneyinde quiet uzaktaki aynı tip alanı temsil eder.
- AROW başlıkları AFIELDS satırındadır. Hareket için altı kare boyunca sürekli açık kalan 11.172 ve 4.746 piksel, ışık için 77.044 piksel kullanılır. Dört ışık olayı üç yüzey ve iki ağ ile 24 koşul verir. AAGE sadece üçüncü turda tutuldu. İki karelik parlama 5. veya 6. indekste söner. rise ve fall aynı hedefe farklı geçmişlerden döner. Bazı çıktılar birbirinin aynısıdır. Her koşul bağımsız örnek sayılmaz.
- PROW, koruma/read_pan.py sütunlarını kullanır. Giriş kayması 0,125–0,75 piksel ve 1–2 tam piksel. Zamansal hatada iki tam vekil geçişe göre fark, önceki kareden hareketle taşınan karşılığından çıkarılır. stop duruşu ve tekrar harekete geçişi de içerir. Örnek içermeyen açılma maskeleri ortalamaya girmez.
- IROW, ICOLOR ve IACTIVE, bkontrol/measure.py üzerinden okunur. spill bozulmuş B alanının dışındaki bir piksellik şerittir. IROW alan yüzdesi, KROW ve AROW alan oranlarından farklı olarak yüzdeye çevrilip saklanır.
- N3 ve N1 aynı sahnenin NVIDIA DLL karşılıklarıdır. Üst 192 satır dışarıda. 32 bölgenin her birinde 108 × 108 ölçüm pikseli vardır. Koyu piksel için işlem uzayında 0,25R + 0,5G + 0,25B ≤ 0,105 kullanıldı. Koyu kenar maskesi ayrıca giriş ile komşu ortalaması arasında en az bir kanalda 5/255 fark ister. Renk hatası R−G ve B−G farklarının hedef hatasından RMS olarak hesaplanır.
- CPU deneyleri Sade'nin tam işlem sırasını yeniden üretmez. Güven, duvar onarımı ve eksik destek burada sabit varsayımlarla temsil edilir. Onarımsız vekilde repair ve hybrid, sabit görüntü vekilinde weave ve agree aynı formüle indirgenir. Onarım ve taze katkı etkisini Vulkan karşılaştırır. Uzun akışta ikinci yarı karanlık ve değişen yerel ışık içerir. A ve B'de ayrıca kontrollü okuma hatası uygulanır. Adayların tekrarları adım sayılarına eklenmez.
- GitHub değiştirme geçmişinde yalnız deney düzeneğinin çalıştırılması için confirm/run.sh sonuna geçici çağrı kondu. Doğrulamadan sonra başlangıç içeriğine döndü. Ana ürün dosyaları aynı kalır.
