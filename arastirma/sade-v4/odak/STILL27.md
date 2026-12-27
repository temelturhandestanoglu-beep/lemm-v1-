# Filament · güç 3,00 ve yerleşmiş merkez

**Filament'in yeni yüzey kuralı bu girişte devreye girmedi.** İki yuvada da yeniden hesaplanan gösterim bit düzeyinde Plum ile aynıydı. V3'e göre N3 ortalaması düştü. N1, koyu bölgeler ve koyu kenarlar kötüleşti. Bu sınav açılan yüzeydeki hareketli sonucu ölçmez.

[Seçim](evidence/selection27.json) · [Yöntemler](evidence/lantern27_method.json) · [Hesap](still27.py) · [Kayıt](evidence/still27.json) · [Test](test_still27.py)

## Girdiler ve kapsam

Seçim kaydı 12 yöntemin sırasını ve [Crest üreticisinden](crest26.py) gelen son yöntemi belirler. İlk yedi kontrol önceki listeyle aynıdır. Filament kaynak metni seçilen dizindeki `v.comp` dosyasından alındı. Yeniden üretilen metinle ve [ilk yakalamadaki](evidence/crest26stats.json) tam kaynakla eşleşti. İki tam SPIR-V modülünün özetleri de bu yakalama ve yöntem listesinde aynıydı. [Echo denetimindeki](ECHOSTILL26.md) eski ve düzeltilmiş üretim yolu ayrıca doğrulandı.

- Filament kaynak özeti `854c9b62ea17f963ebe8609ed8213bef6d28fc14e53d6b4eacdb8d493176b865`
- İlk SPIR-V özeti `3c09521ef97192e9c57a101a61e56c96912f0636e252a24c0e2958a21a949e00`
- İkinci SPIR-V özeti `84ce9c4096d25802827aeb544f7595d51dc617a18fd2e616f0c0cbe26cea3330`

[Dokuz sabit JPEG](../koruma/pins.json) tek bir The Witcher 3 sahnesini Standard, Natural ve Cinematic görünümlerinde gösterir. Her görünümde 3, 2 ve 1 numaralı gruplardan 32'şer adet 108×108 bölge kullanıldı. Grup 0 dışarıda kaldı. Toplam 288 bölge ve 3.359.232 merkez var. Önceden görülmüş bu panellerde yeni eğitim veya ayar yapılmadı. N1 ve N3, NVIDIA karşılaştırma panelleridir. Adaya yalnız X girişi, P ve Q çıktı çiftleri ile sabit durum bilgisi verildi.

Filament ve Plum'un kendi kaynaklarından çıkarılan gruplu `v4_picture` çekirdekleri ayrı ayrı derlendi ve llvmpipe LLVM 20.1.2 üzerinde yazılımsal Vulkan ile çalıştırıldı. İki gösterim çekirdeğinin SPIR-V özeti `1fdd3eab455e80ba057fe8e589702a9676c756bd0b7a4aba6b8dd82ae59eb891` oldu. V3, yerleşmiş FP64 karşılaştırma hesabıyla yeniden üretildi. Önceki JPEG sonuçları denetim için kullanıldı. Toplamlara bir merkez tek kere girdi. İki yuvanın tam bayt eşliği ayrıca sınandı. Sonuçlar tek sahne ailesiyle sınırlıdır.

## Hangi işlem etkili oldu?

Filament'in komşu seçimi için boşluk sıfır, yeni yüzey işareti pozitif ve geçmiş geçersiz olmalı. Bu sınavda boşluk, yeni yüzey işareti ve merkez değişimi sıfır, geçmiş geçerli. Bu nedenle yeni yüzey işlemi ve ona bağlı son düzeltme kapalı. Filament ile V3 arasındaki sabit görüntü farkı Plum ile paylaşılan gösterim hesabından geliyor. Gruplu geçmiş düzeltmesinin önkoşulu ise sağlanıyor. Önceki katkıya birinci yuvada P−X, ikincide Q−P verildi. Güncel katkılar da aynı olduğu için aradaki fark ve `deltaF` sıfır kaldı. Boşluk düzeltmesi de kapalıydı.

Ayrı tanı çekirdeği iki yuvada toplam 6.718.464 örneğin hepsinde geçmiş koşulunu doğruladı. Dış aktarım önkoşulunun sağlandığı, önceki katkının farklı olduğu veya geçmiş düzeltmesinin sıfırı aştığı örnek yoktu. Eski tanının bildirim kontrolü için ek yerel bayrağın adı yalnız metin denetiminde çıkarıldı. Asıl gösterim hesabı değiştirilmedi. Bu sayılar mantıksal koşulları ifade eder. Komşu araması, hareket kestirimi, ağ çağrısı, tam RenoDX, fiziksel GPU ve oyun süresi burada ölçülmedi.

## Hata ve kırpım

Birim RGB8 kodu. N1 ve N3 için RMS hata veriliyor. Saklamada önce FP16, ardından en yakın RGB8 kodu kullanıldı. Kayıp, bölgenin ortalama kare hatasının V3'e göre 10⁻⁹ kod² üzerinde artmasıdır.

| Çıkış | N1 | N3 | N1 kaybı | N3 kaybı | Koyu N3 | Koyu kenar | Yeni kırpılan kanal |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham V3 | 7,61032 | 4,05875 | 0 | 0 | 2,63045 | 3,95916 | 0 |
| Ham Filament | 7,62075 | 4,03031 | 82 | 188 | 2,72097 | 4,11858 | 0 |
| Saklanan V3 | 7,60752 | 4,06554 | 0 | 0 | 2,64152 | 3,96559 | 0 |
| Saklanan Filament | 7,62522 | 4,03870 | 86 | 195 | 2,73307 | 4,12622 | 0 |

Saklama sonrasında en yüksek N1 kaybı Cinematic 113'te 7,84746 → 9,92596, en yüksek N3 kaybı Standard 97'de 3,61467 → 4,31397 oldu. V3'te iç aralıkta kalan kanallardan uç değere yeni geçen yoktu. 2.837.575 merkezin saklanan RGB8 kodu V3'ten farklıydı.

Plum FP64 karşılaştırmasında 10.077.696 kanalda en büyük fark 0,0000283131 koddu. 0,0001 sınırını aşan kanal yoktu. FP16 değerlerinde 938, RGB8 değerlerinde 19 kanal ayrıldı.

## Yeniden çalıştırma

Odak dizininde ilk komut yalnız girdi ve kaynak kimliklerini sınar. İkinci komut verileri yeniden hesaplar ve JSON dosyasını bayt düzeyinde karşılaştırır. `--record` yalnız ilk kayıt için yeni dosya açar. Denetim hatasında kayıt yazılmaz.

```bash
source /workspace/scratch/env.sh
L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES" LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1 NR_RDX_DIRECT_READBACK=1
taskset -c 4 python3 -B still27.py /workspace/scratch/data --check-input
taskset -c 4 python3 -B still27.py /workspace/scratch/data
taskset -c 4 python3 -B -m unittest -v test_still27 test_echostill26 test_witnessstill25
```

11 test geçti. Yeniden ölçüm için sabit listedeki yöntem dizinleri, ilk Echo'nun `local26` dizini ve yanındaki düzeltilmiş `fix26` dizini gerekir. Yalnız kayıt testleri bu çalışma dizinlerine veya sürücüye ihtiyaç duymaz.
