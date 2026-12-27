# Shuttle 3,00 · gölge kapanırken (229, 146) neden sıçrıyor?

**Kırmızı sapma 7. karede oluşuyor. 8. karede kaybolması, 1.522 kod² hareket hatasını doğuruyor.** Gölge altındaki ağ girdisinin kırmızısı her iki akışta da tam sıfır. Örtücülü akışta yalnız 0,00353 kodluk taze artım, iki gösterim hesabında sırasıyla 13,49 ve 23,45 kod oluyor. Temiz eşte bu artım sıfır kalıyor.

Bu, [Fener](FENER27.md) ve [Shuttle](SHUTTLE28.md) kayıtlarında saptanan alt ağ, `shadow/fps30` sahnesinin tekrar tanısı. V3 önceki kayıttan karşılaştırma için okundu. Bu tanıda yalnız özgün Shuttle ile ara değerlerini yazan kopyası, tek sahnede ve aynı ışığı gören örtücüsüz eşiyle çalıştı.

## İki geçişi ayıran ham baytlar

Sıfırdan sayılan 5. karede uzaktaki örtücü bu noktayı kapatıyor. 6. karede yüzey açılıyor. Artık iki girdi de aynı dokulu zemini görüyor. Duvarın hareket vektörü sıfır. 7. kare tek karanlık kare, 8. karede gölge kalkıyor.

| Kare ve yaş | Giriş RGB8 | Shuttle olay | Shuttle temiz | Olay − temiz | V3 olay − temiz |
|---|---|---|---|---|---|
| 6 · 1 | 55,51,45 | 12,58,43 | 13,58,42 | −1,0,1 | 0,1,2 |
| 7 · 2 | 16,15,13 | 54,16,13 | 16,16,12 | 38,0,1 | 5,1,2 |
| 8 · 3 | 55,51,45 | 13,58,43 | 14,58,43 | −1,0,0 | 0,−1,0 |

Hareket ölçüsü, olay ve temiz arasındaki **işaretli hata adımının** RGB kareler toplamı. Shuttle'da 6→7 adımı (39, 0, 0) ile 1.521, 7→8 adımı (−39, 0, −1) ile 1.522 kod². V3'te 25 ve 33 kod². 7. karede R−G ve B−G hatalarının kareler toplamı Shuttle'da 1.445, V3'te 17 kod². Özgün kayıtta azami mutlak hareket hatası 8. karede, V3'e göre en büyük artış ise 7. karede.

## Kırmızı kanaldaki işlem

7. karede iki akışta da yuva 1, `g_new=1`, `v4_gap=0`, çevre geçersiz, merkez güveni sıfır. `flatR26` ve `goT` açık. `trustT` kapalı ve uygun komşu bulunmuyor. Duvar ile merkez düzeltmesi devreye girmiyor. Olayda `g_here=0,8330`, temiz eşte sıfır. 6 ve 8. karede olayın `goT` yolu kapalı.

| 7. kare · kırmızı | Olay | Temiz eş |
|---|---:|---:|
| Merkez X, kod | 15,999756 | 15,999756 |
| Ağ girdisi I = g_into, kod | 0 | 0 |
| F = obsT, kod | 0,00352621 | 0 |
| v(I), kod | 0,00392157 | 0,00392157 |
| G = gainL, boyutsuz | 0,899184 | 0 |
| İlk ek dT, kod | 13,487563 | 0 |
| İlk cevap P, kod | 29,487318 | 15,999756 |
| İkinci ek nextT, kod | 23,451996 | 0 |
| İkinci cevap Q, kod | 52,939314 | 15,999756 |
| Kayıt öncesi gösterim, kod | 54,188596 | 16,291457 |

Hesabın içinde RGB değerleri [0, 1] aralığında. Tabloda katsayı dışındaki değerler 255 ile çarpıldı. `v(z)=z(1−z)+1/255²`. İlk ek `F × v(X) / v(I)`, ikinci ek `G × v(P)`, katsayı `G=F/v(I)`. Üç kanalda da `|F| ≤ v(I)` olduğu için `carry26` özgün artıma dönmüyor. [Echo'nun eski taşma örneğinde](PROBE26.md) G birden büyüktü. Burada **G birin altında kaldığı halde** sıfır girdide yalnız sayısal tabana dayanan oran, X ve ardından P için iki kez kullanılıyor. Gösterimden önce Q'da iki akışın kırmızı farkı zaten 36,94 kod.

## Aynı shader içinde bağımsız karşı hesap

En dar hipotez, düz yüzeyde yuva 1'in güvenilir geçmişi ve kabul edilmiş komşusu yokken, yalnız I tam 0 veya 1 olan kanallarda taşıma yerine ölçülen F'yi korumak. Sınır değerdeki ölçümden eğim çıkarmak bu örnekte güvenli görünmüyor. Bu pikselde yalnız kırmızı koşula uydu. Her iki akış için iki evre ayrı sınandı. İlk evre değişirse ikinci evre yeni P'den hesaplandı. Son gösterim işlemi tümüne aynı şekilde uygulandı.

| Yerel hesap | 7. kare olay | 7. kare temiz | 6→7 kod² | 7→8 kod² |
|---|---|---|---:|---:|
| Shuttle | 54,16,13 | 16,16,12 | 1.521 | 1.522 |
| Yalnız ilk taşıma yerine F | 27,17,13 | 16,16,12 | 145 | 146 |
| Yalnız ikinci taşıma yerine F | 34,15,12 | 16,16,12 | 363 | 362 |
| İki taşımada da uç kanalda F | 16,15,12 | 16,16,12 | 3 | 2 |
| Yalnız 7. karede bütün kanallarda iki kez F | 16,16,12 | 16,16,12 | 2 | 1 |

Son dört satır, yalnız tanı şeridine yazılan FP32 gösterimlerden, bu çalışmadaki FP16 ve RGB8 dönüşümüyle hesaplandı. Asıl gösterim ve geçmiş değişmedi. İzlenen 57 merkezde uç kanal kuralı yalnız hedefte hareket ölçüsünü değiştirdi. Bir ürün kazancı veya bütün sahne için kabul sonucu çıkarılamaz.

### Açıklamanın sınırı

8. karede ölçülen 6.505 merkezin sonraki en yüksek üç hatası da düz yüzey yolundan geliyor. Temiz eşte bu üç girişin kırmızısı sıfır, olayda pozitif. Uç kanala özel koruma üçünü de olduğu gibi bırakıyor.

| Adres | Olay I kırmızı, kod | G kırmızı | 7→8 kod² | 7. karede tüm kanallarda iki kez F ile |
|---|---:|---:|---:|---:|
| (232,132) | 3,115 | −0,539 | 289 | 9 |
| (219,145) | 5,058 | −0,538 | 256 | 26 |
| (232,145) | 1,883 | −0,540 | 256 | 4 |

Geniş hesap 57 adresin üçünde 7→8 hatasını artırdı. Örneğin (229,155) için 6'dan 11 kod²'ye çıktı. Özgün 8. kare hareket hatasının toplamı Shuttle'da 32.203, V3'te 30.215. Hedefteki farkın tamamı kaldırılsa bile bu karede başka kayıplar kalıyor. Bu çalışma önceki aşamada I'nın kırmızı kanalının neden sıfıra indiğini veya ağın neden o küçük F'yi ürettiğini belirlemiyor.

## Tekrar ve denetim

- Merkez ve çevresindeki 5×5, dört çapraz (±4,±4), dört eksen (±9) ve daha önce seçilmeyen, açılma karesi 6 olan en yüksek 7→8 kayıplı 24 konum. Toplam 57 adresin 6, 7, 8. kareleri iki akışta izlendi. Adresler sonuçlar görüldükten sonra seçildi.
- `lantern27.py` ile sahnenin iki tarafının renk, vektör ve derinlik baytları, 9.101 adres ve önceki çekimin kaynak ve iz özetleri doğrulandı. LLVM 20.1.2 llvmpipe, 400×224, 3,00. Kayıtlı, özgün ve ara değerleri yazan Shuttle'ın 9.101 × 6 × 2 × 3 = 327.636 RGB8 baytı birebir eşleşti.
- `Answer` üst şeridindeki 8–45. satırlarda float bitleri dört RGB8 konumuna ayrıldı. Ölçülen merkezler 55. satırdan başlıyor. İlk incelemenin ardından aynı sahne bir kez daha uç kanal karşı hesaplarıyla çalıştırıldı. [Son kayıt](evidence/shadeprobe30.json) ikinci çekimin 80 karesini ve `records[0]` içinde hedef pikseli içeriyor. Yalnız karşı hesapların saklama dönüşümü dolaylı. Ana RGB8 ölçümü özgün baytlardan geliyor.

Odak dizininden son izi aygıt açmadan doğrulamak için

```bash
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 4 python3 -B -m unittest -v test_shadeprobe30.py
taskset -c 4 python3 -B shadeprobe30.py --reuse /workspace/scratch/shadeprobe30/tmpp_0yuuio
```

Aynı yerel kaynaklarla yeni Vulkan izi alıp son kayda karşı denetlemek için

```bash
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 4 python3 -B shadeprobe30.py
```

Gerekli dizinler `/workspace/scratch/fener28a/run` ve `/workspace/scratch/shuttle28/shuttle`. Yeni geçici dosyalar `/workspace/scratch/shadeprobe30` altında kalır. `--out` yalnız yeni bir kayıt oluşturur.
