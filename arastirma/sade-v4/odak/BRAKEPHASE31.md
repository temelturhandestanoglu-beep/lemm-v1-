# Harbor · fren sırasında koyu zeminde 1.837 renk adımı

**En büyük kayıp, gölgenin gelmesinden bir kare sonra görülüyor.** 24 Hz gölge koşulunun 3→4 aralığında 1.509 olay var. Bunların 1.242'sinde Shuttle'ın bir çıkış kanalı pozitif bir değerden sıfıra iniyor. Aynı yerde örtücüsüz Shuttle eşinde sıfıra inen kanal yok. Ana ağda mavi, alt ağda kırmızı öne çıkıyor. Ham RGB8, sıfırın hangi iç işlemde oluştuğunu tek başına göstermiyor.

Bu tanı [ilk Harbor ölçümünü](evidence/harbor28_score.json) ve [hareket ayrımını](evidence/harborphase30.json) değiştirmeden kullanır. İlk 3,00 koşulu, iki ağ ve dört sahne. Dünya adresinde kamera frenlerken koyu zeminin RGB8 girdisi iki uçta aynı olan 46.752 adım var. **Payda, V3'ün örtücülü renk adımı tam sıfır olan 11.540 adım.** Bunların 1.837'sinde (%15,92) Shuttle'ın R−G veya B−G adımı 1 kodu aşıyor. V3'ün RGB üçlüsü de 1.833 olayda sabit. Sıfırdan numaralanan fiziksel kareler ile birden başlayan açık yaşları ayrı tuttuk.

## Hareket ve ışık zamanı

| Hız | Kareler | Sahne zamanı q | Önceki → güncel kamera kayması | Gölge olay / payda | Işık olay / payda |
|---|---|---|---|---:|---:|
| 24 Hz | 3→4 | 6→8 | 6→5 px | 1.509 / 3.827 | 1 / 16 |
| 24 Hz | 4→5 | 8→10 | 5→1 px | 173 / 1.431 | 7 / 50 |
| 48 Hz | 7→8 | 7→8 | 3→2 px | 86 / 1.037 | 8 / 1.051 |
| 48 Hz | 8→9 | 8→9 | 2→1 px | 26 / 2.751 | 27 / 1.377 |

Işık q=6'da başlıyor. 24 Hz'de ilk fren adımının sol ucu ışığın değiştiği kare. 48 Hz'de araya bir görüntü daha giriyor. Önceki kareden sol uca gelirken **örtücüsüz duvarın** RGB'si değişmişse 1.510/3.831, aynı kalmışsa 327/7.709 olay var. İlk açık yaşın öncesinde örtücü görülebileceğinden bu ayrım yalnız fiziksel zemine ait.

| Açık yaş | V3 sabit | Olay | Shuttle temiz adımı da >1 | Olay eksi temiz adımı >1 |
|---|---:|---:|---:|---:|
| 1→2 | 2.176 | 1.176 | 880 | 1.032 |
| 2→3 | 3.114 | 590 | 326 | 584 |
| 3→4 | 2.556 | 61 | 23 | 56 |
| 4→5 | 1.397 | 8 | 3 | 5 |
| 5→6 | 2.297 | 2 | 0 | 2 |

## Hangi adım temiz eşte de var?

Her uçta Shuttle'ın örtücülü ve örtücüsüz RGB üçlülerinin birebir eşliğine bakıldı. Kendi temiz eşiyle iki uçta da aynıysa 75/3.878, yalnız solda aynıysa 1.195/3.321, yalnız sağda aynıysa 120/1.150, ikisinde de farklıysa 447/3.191 olay görüldü. V3'ün **temiz** rengi de sabitken 161/6.638, değişiyorken 1.676/4.902 olay var. V3'ün olaylı renginin sabit kalması, temiz eşinin de sabit olduğunu garanti etmiyor.

İşaretli renk vektörü (R−G, B−G). Shuttle'ın örtücülü adımı S, temiz adımı C ve eşe göre iz adımı H = S−C. 1.837 olayın 1.094'ünde hem C hem H eşik üstünde. Yalnız C'nin aştığı 138, yalnız H'nin aştığı 585, ikisi de tek başına aşmazken toplamın aştığı 20 olay var. Dolayısıyla temiz eşte de görülen 1.232 olayın tamamını ortak değişim saymak yanıltıcı. Kareler toplamında 38.845 = 16.266 + 29.023 − 6.444 kod². Son terim 2 C·H toplamı. İki katkı 1.067 olayda çapraz terimi negatif yapıyor.

Gölge 24 Hz 3→4 aralığındaki 1.509 olayın tamamında V3'ün temiz rengi değişiyor. 1.379'unda Shuttle'ın adımı bu değişimle ters yönde. Shuttle'ın temiz adımı 1.226, iz adımı 1.374 olayda eşiği aşıyor. Girdi sonraki karede de sabitken 1.266 olayın yönü dönüyor. 724'ünde Shuttle bir kez daha 1 kodu aşıyor, temiz eşte bu sayı 19. Bu son ölçüm ilk olayı izliyor ve sonraki adım için ayrıca V3 sabitliği aramıyor.

## İki uç ve aradaki tek kare

Aynı iki fren geçişinin paylaştığı kare yalnız bir kez değiştirildi. 24 Hz'de kare 4, 48 Hz'de kare 8. Kaydedilmiş RGB8 değerleriyle yapılan ilk karşı hesapta bu karenin tüm RGB'si Shuttle'ın kendi temiz eşinden alındı. İkincisinde yalnız önceki açık karede pozitif olup şimdi sıfıra düşen kanallar temiz eşten alındı. Önceki açık görüntü yoksa ikinci hesap hiçbir şeye dokunmadı. Kaynaklar yeniden işlenmedi. İki yanın özgün V3 paydaları sabit tutuldu.

| Çevrimdışı karşı hesap | Taraf | Önce | Giden | Yeni | Sonra |
|---|---|---:|---:|---:|---:|
| Tüm kanallar | Önceki adım | 1.604 | 423 | 1.993 | 3.174 |
| Tüm kanallar | Sonraki adım | 233 | 35 | 824 | 1.022 |
| Yalnız yeni sıfıra inen | Önceki adım | 1.604 | 838 | 113 | 879 |
| Yalnız yeni sıfıra inen | Sonraki adım | 233 | 25 | 66 | 274 |

Tüm kanalları değiştirmek toplamı **4.196** olaya çıkarıyor. Yalnız sıfıra inen kanalı değiştirmek toplamı **1.153** olaya indiriyor ama sonraki tarafta 41 net kayıp var. Bu ayrım, sıfıra inen kanalların ölçü üzerindeki etkisini sınar. Temiz eş uygulamada erişilemez. RGB8 değişikliği geçmişi güncellemediği için sonuç yeni bir yöntemin puanı sayılamaz.

### Geçici düşüş ile kalıcı sıfırı ayırmak

Gölge 24 Hz 3→4'te ana ağın 310 olayının 299'unda B−G baskın. Olayların 133'ünde mavi sıfıra iniyor ve **133'ü de** ertesi kare pozitif oluyor. Alt ağın 1.199 olayının 1.197'sinde R−G baskın. Kırmızı 1.109 olayda sıfıra iniyor. Ertesi kare yalnız 323'ü pozitif oluyor, 786'sı sıfırda kalıyor. Aynı iki uçta V3 kırmızısı 1.193 olayda zaten sıfır.

Alt ağda dünya adresi (68,107), ekran sütunları 56→51. Duvar girdisi (6,7,9) olarak sabit. V3 iki karede de (0,8,7). Shuttle (22,7,8) → (0,10,9), temiz eş (6,7,8) → (2,8,8). Kırmızı kanalda sol uçta zaten 16 kod fazlalık var. Sağ uçtaki sıfırı tek başına engellemek sol uçtaki taşmayı çözmüyor.

**Sınanacak hipotez.** Sabit dünya renginde ışık değişiminden sonraki iki yuvayı birlikte incelemek gerekiyor. Merkezdeki ölçülen katkı ve tahmin edilen diğer katkı ayrı izlenebilir. Önce yalnız tahminin bir kanalı alt sınıra taşıdığı anları ve daha önceki karede tahminin ters yönde büyüdüğü anları ayırmak yararlı olur. Aynı merkez için güvenilir bir ölçüm varsa büyütülmüş tahmin yerine bu katkıyı korumak, hem ilk uçtaki fazlalık hem sonraki sıfır için sınanabilir. Bu testte V3, gelecek kare ve temiz eş yalnız değerlendirme içindir. Kalıcı sıfırların fazlalığı nedeniyle alt sınırı doğrudan yükseltmek önerilmiyor.

### Aynı dünya uçlarında hız karşılaştırması

Ek tanıda q=6 ve q=8 uçlarında iki hızda da açık ve izde bulunan aynı dünya adresleri eşleşti. Gölge için iki ağda toplam 3.904 eş var. Bunların yalnız 73'ünde iki hızın da V3 olay rengi iki uç arasında sabit. Bu küçük ortak paydada 24 Hz'de 48, 48 Hz'de 39 eşik aşımı var, 27'si aynı adreste. 48 Hz karşılığı iki fiziksel adımın uçlarını birleştiriyor. Bu sayılar özgün tek adım ölçüsüne katılmıyor. Ortak payda küçüldüğü için hız tek başına neden olarak gösterilemez.

## Tekrar

İlk [kayıt](evidence/harbor28_record.json), [puan](evidence/harbor28_score.json), [girdi](evidence/harbor28_input.json), yöntem sırası, her ham iz ve günlük, tüm yöntem blokları, dünya adresleri, katmanlar, maskeler ve ekranda izlenen sütunlar SHA-256 ile denetleniyor. `harborrun29.B` içindeki düzeltilmiş C++ kalan kuralı kullanılıyor. [Kanıt](evidence/brakephase31.json) koşulları, paydaları, örnekleri ve karşı hesapları içeriyor.

```bash
source /workspace/scratch/env.sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 3 nice -n 10 python3 -B -m unittest -v test_brakephase31.py
taskset -c 3 nice -n 10 python3 -B brakephase31.py
```

Betik `/workspace/scratch/harbor28a/run` kayıtlarından yeniden hesaplayıp eşlik arar. `--save` yalnız henüz olmayan yeni kayıt içindir. Vulkan başlatılmaz.
