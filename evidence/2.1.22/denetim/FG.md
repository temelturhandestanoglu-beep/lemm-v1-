# OpenFG bekleme koruması

2.1.22 (`63312fbb6eed0e4ce8f803119dc171c88f5ac9be`) ve 2.1.21 (`9532cdcd5d791e10b106ff6b1c886a3a044bd35a`) aynı hatayı verdi. Etki, yalnız isteğe bağlı 4×–6× Anti-Lag 2 beklemesinde kullanıcının oturumunu koruyan otomatik kapatmanın gecikmesi veya devreye girmemesi. Varsayılan ayarda bu bekleme zaten kapalı. İki testteki bütün kırmızılar aynı nedene ait.

## Tekrar

Her sabit kaynağın kökünden çalıştırın. TEST değişkeni bu testlerin dizinini, SONUC yeni çıktı dizinini göstersin. Her iki komut CSV dosyasını yazdıktan sonra hata varken 1 döndürür. Komutları ayrı çalıştırın.

```sh
python3 -IB "$TEST/fg_probe222.py" --out "$SONUC/fg.csv"
python3 -IB "$TEST/fg_holds222.py" --out "$SONUC/holds.csv"
```

Linux, g++ ve C++20 kullanıldı. İki kaynak için ayrı ayrı aynı 340 satırdan 30'u ve aynı 105 satırdan 15'i başarısız. Birinci test `openfg_latency221.py`, `xefg_al2_217.py` ve `xell217.py` hazırlığını, ikinci test ilk hazırlığı kullanıyor. Testlerin derlediği karar kodu o çalıştırmanın ürün ağacından gelir. Her senaryo yeni süreçte başlar. Açık ve kabul edilen istekte sahte AMD Update işlevi sanal saati verilen süre kadar ilerletir. CSV’de `virtual_elapsed_us` ve `virtual_us` bu sanal süredir. Bunlar fiziksel bekleme, gösterim veya giriş gecikmesi ölçümü sağlamaz. DX11 ve DX12 aynı sahte işlevi paylaşır. DX11 bağlamı yalnız koşul dalı denetimidir.

## Kök neden ve çağrı yolu

- `OptiScaler.ini` 71–78 ve `OptiScaler/Config.cpp` 216 ile FrameGen bölümünde OpenFG 4×–6× ve `OpenFGAntiLagAt4X=true` seçilebilir. `OptiScaler/low_latency/input/input_reflex.cpp` 125 ve `input_common.cpp` 648–661 aktif girişten teknolojiye çağrı yoludur. `OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp` 254–274 ayarı alır ve uyku işlevini çağırır. Diğer giriş 277–290'daki simülasyon işaretidir.
- Aynı dosyanın 91–104. satırlarındaki açıklama ve ürünün kapatma mesajı, 10 saniye içinde 1,5 gerçek kareyi aşan beş orta bekleme sonrası korumayı tarif eder. 95–98'de beş hücreli diziden üzerine yazılacak eski zaman okunuyor. Beşinci kayıt da ilk kez boş bir hücreyi doldurduğu için karşılaştırma altıncıda başlıyor. 51–64'te bir sonraki SDK isteğine yansıması gereken kapatma eksik kalıyor. `OptiScaler/framegen/openfg/OpenFG_Pacer.cpp` 2886–2910 durum 1'i açık, 2'yi oturum için kapalı olarak bildiriyor.
- `fg_holds222.py` gerçek `set_sleep_mode`, `is_enabled`, `sleep`, `al2_sleep`, dokuz Evaluate aralığı medyanını hesaplayan blok ve gerçek durum kaydını çalıştırır. Sürücüye kadar ulaşan `enable` ve hemen sonraki `next_enable` ayrı gözlenir. Sahte DX12 sürücüsü her isteği kabul eder. Giriş ayarı açık, FPS sınırı 0. Araya normal çağrılar girer. Her olay öncesi medyan 16 ms'dir.
- 4×, 5×, 6× için 160 ms arayla beş kez 25 ms bekleyince beşincide gözlenen durum 1, sonraki istek açık. Beklenen 2 ve kapalı. Altıncı bekleme de istendikten sonra koruma devreye girdi. 2.000 ms arayla beş olay 8 saniyeye sığdı. İlk ile altıncı arasındaki süre tam 10 saniyeye ulaştığı için yedinci olayda dahi kapanmadı. 514, 638 ve 762. çağrılarda uyku hâlâ açıktı. 24 ms eşitlik, 2.512 ms aralıkla pencere dışı ve varsayılan kapalı kontrollerinin tümü geçti.
- `fg_probe222.py` 2×–6× sabit ve dinamik durum, istek kapalı, SDK reddi, 60 FPS sınırının iletilmesi ve 2.999/3.000 ms yeniden etkinleşme sınırını denedi. İki adet 70 ms ile ayrı uzun bekleme koruması geçti. XeMFG satırları yapay sunum sayısına göre işaret sayısını, kuyruk durumunu ve erken tek sunumda açık gerçek kare işaretini sınar. R ve G sürücüye verilen sınıflandırmalardır. Fiziksel kare sırası bilinmiyor. XeLL çarpan almıyor. Ayrı üç çağrıda başarı, ret, başarı için işaret sayıları 1, 0, 1 oldu.

## FG-01 · P2 · N’ye bir kez dahil

[2.1.22](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570445805/job/162660833981) ve [2.1.21](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/52570445805/job/162660834724) için iki betik de çıkış 1 verdi. [Kırmızı testler](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/3a0c7726). İki sürümde [ana dosyanın](../../../OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp#L91-L105) SHA-256 özeti aynı, `7f5820453e433d41f15afbd9e6148b4f3b7f58973b8ce3775bc1992c52831970`. İki sürüm için ayrıntılar byte düzeyinde eşleştiğinden birer [çarpan](fg.csv) ve [orta bekleme](holds.csv) tablosu saklandı. CSV satır sonları Git'te LF. Genel testteki DX11 ve DX12 sahte bağlamları aynı nedeni sınar. Ürün yolu için esas kanıt, [ikinci sınamada](../../../tests/lemmylevni2/fg_holds222.py) DX12 bağlamında 4×, 5× ve 6×'in üçünde de beşinci bekleme sonrasında hâlâ iletilen açık istektir. Bu, orta bekleme korumasının işlev kaybıdır. İki uzun bekleme ve çarpan düştükten sonraki geçişler ayrı kontrol edildi. Ürün düzeltmesi yapılmadı.
