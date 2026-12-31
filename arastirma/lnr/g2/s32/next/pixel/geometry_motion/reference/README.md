# Silver karşılaştırması ve tek kullanım

**F.closer ve F.appearance ÖLÇÜLMEDİ.** İzinli iki gerçek oturum bu bilgisayarda yok. `capture.cpp` bağımsız Windows x64 D3D12 oynatıcısıdır. `record.py` her oturumda yeni bir süreçte oynatıcıyı çalıştırır. Linux’ta iki C ABI başlığıyla 9.216 baytlık PE32+ DLL üretildi, dört dışa aktarımı doğrulandı. Windows ve lisanslı çalışma zamanı yokluğunda DLL’in yürütmesi sınanamadı. Oyun, hazır DLL, resim ve dış ağırlık depoya girmez.

## Yerel sınama

Aşağıdaki komutlar `g2` dizininde çalışır. Model, ölçülecek LGM1 ağırlığıdır.

```sh
export PYTHONPATH="$PWD/s32/next/pixel/geometry_motion:$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -B s32/next/pixel/geometry_motion/reference/bridge.py doctor
python3 -B s32/next/pixel/geometry_motion/reference/bridge.py compare
python3 -B s32/next/pixel/geometry_motion/reference/bridge.py rehearse --model "$MODEL"
python3 -B -m unittest discover -s s32/next/pixel/geometry_motion/reference
```

`rehearsal.py` iki yeni süreçte altı karelik açık, sentetik bir sinyal işler. Dördüncü indiste kesme, toplam üç kararlı kare, bağımsız statik ve hareketli ölçüm alanları vardır. Her aktarımda 768 geçerli piksel kullanılır. R ve R2 eşit sonuç dönebilir. Tekrarlanan aynı oturum reddedilir. Bu prova gerçek okuyucunun sentetik kaynak yasağını da sınar. İki F kararı açık kalır.

`neverball.replay(model, archive, ids)` tanı kopyasında kaydedilen aynı gerçek kareleri dosyadan çıkarıp diske açmadan okur. `archive` özel ZIP içinde frames.csv ve her kare için X.rgba, .now, .prev, .pose, .depth ve .tag verilerini taşır. Birinci kare geçmişi sıfırlayan ilk etkin sunum olmalıdır. Varsayılan derinlik ve pozlardan bağımsız FP64 izdüşüm ile seçilen kaynak örneklerinde en çok 0,05 piksel ve bağıl 0,001 derinlik sapması aranır. Eski tampon tam olarak bir önceki sunum olmalıdır. İlk yerel denemede D00 tanısından 33, 34, 35 karelerinde D05 çevrimdışı hesaplandı. 34 ve 35 için 64’er izdüşüm noktası doğrulandı. Kamera/dünya ve bağımsız nesne sayıları geçerli önceki pozu olan örneklerdir. Görüş alanı dışındaki konumlar modelin kendi eşleme adımında elenir. Bu çalışma Silver oturumu sayılmaz.

İlk prova `prova.json` içinde, D16 için aynı kaynaklardan tekrarlanan deney `d16-rehearsal.json` içindedir. Sentetik prova iki aktarımı da kullandı. sRGB8 oyun kaydında D16’nın sıralı ve doğrudan hesapları eşleşti. Son iki gerçek karede hareket kaynağı doğrulanan bağımsız nesne piksellerinin sayısı 1.956 ile 1.910 oldu. Bu sayılar önceki yüzeyin kapanmasını sınamadan önceki kapsama aittir. Deney, çevrimdışı veri akışını doğrular. Canlı hız ve görünüm için ayrı ölçüm gerekir.

## Ayrı bilgisayarda kayıt

İzinli fiziksel Windows x64 makinede, ana oyundan ayrı araştırma klasöründe çalışılır. Araç ağdan dosya indirmez. Python 3.12, NumPy, karşılaştırmada CPU PyTorch ve aynı daldaki korunmuş A1/G2 kaynakları gerekir. Derleme için yerel Zig ile `63312fbb6eed0e4ce8f803119dc171c88f5ac9be` altındaki `OptiScaler/dlssnr/backend/mochizuki_runtime` klasöründen yalnız iki sabit genel ABI başlığı kullanılır. Özetler `build.py` içinde sabittir. Ticari çalışma zamanı ve kullanım hakkı ayrı temin edilmiş olmalıdır.

```powershell
$code = "s32/next/pixel/geometry_motion/reference"
$local = ".work/geometry_motion/ref"
python -B "$code/build.py" $zig $headers
python -B "$code/record.py" profile $runtimeSha $recorderSha
python -B "$code/record.py" collect $runtimeSha $recorderSha --input "$local/open-source" --out "$local/open-pair"
python -B "$code/bridge.py" compare --model $model --input "$local/open-pair"
```

`$zig` çalıştırılabilir Zig dosyası, `$headers` doğrulanmış başlıkların bulunduğu klasördür. `$runtimeSha` yetkili MochizukiNrRuntime.dll için bağımsız doğrulanmış SHA-256, `$recorderSha` kontrol edilen derlemenin özeti. İki DLL ve izinli dlssnr-amd dizini yalnız `.work/geometry_motion/ref/licensed` içinde bulunur. Yazılabilir ayrı klasör kullanılır. Çalışma zamanı kendi özel önbelleğini ve günlüğünü üretebilir. İki oturumun kayıpsız girdileri, sonuçları ve geçici teslimler için diskte kare başına yaklaşık 100–130 bayt/piksel alan planlayın. Başarısız veya eksik oturumu yeni bir klasörde başlatın.

`profile` aynı çalışma zamanından varsayılan ayarları okuyup Original profilinin bağımsız kayıt için kullanılacak tam kontrol özetini verir. `collect` yalnız açık geliştirme kaydı içindir. Kopyalanmış kayıttan çalıştırılabilir kod almaz. `source.json`, `x.npy`, `valid.npy`, `skin.npy`, `hud.npy` ve `mv.npy` için dondurulmuş [R1 teslim sözleşmesi](../../../silver/README.md) ve [ilk şema](../../../../../../docs/referans.md) geçerlidir. Profilin `settings` alanı, iki bağımsız özet ve etkin `model_size` birebir eşleşmelidir. Kaynak süreleri, gözlenen pozlama ve jitter kayıtları gereklidir. Bu kayıtçı kesintisiz, sıfırdan büyük kare kimlikli, HUD öncesinde `pre_sr` aşamasındaki akışları alır. Kesme ve ısınma desteklenir. Planlı atlama bulunan kaynak bu kayıtçıda reddedilir. Eski teslim doğrulaması atlanan kareyi ve geçmiş sıfırlamasını ayrıca tanır.

* Oyun dışındaki üretici, statik ölçüm ve model yollarından farklı olarak `mv.npy` etiketini okumaz. Lisanslı ağa gerçek, zaten jitter içeren piksel akışı ve aynı kayıpsız doğrusal RGBA32F yüklenir. Önceki gerçek poz yoksa akış dolgusu sıfırdır ve başlangıç/kesme bayrağı kullanılır. Sade 2.00 için fazladan güç kılavuzu bağlanmaz. depth_path etkin API değerinden gelir.
* İki D3D12 sürecinin adı aynı olabilir. Süreç kimliği, istek özeti, nonce, başlangıç, bitiş, oturum, çıktı dosyası ve etkin günlükler ayrı doğrulanır. Her oturumdan sonra D3D12 kaynakları bırakılır. Bu çevrimdışı kayıtçı üretici ve tüketici listelerini ayrı gönderir, kuyruk tamamlanmasını bekler ve sonucu CPU’ya alır. Bu işlem oyun hızına dahil edilmez.
* ACO zorunludur. Sabit ABI’de ACO’nun doğrudan telemetri biti yoktur. Sabit kaynakta `PrepareRdna4` etkin ACO olmadığı sürece Optimized modeli kuramaz. Kayıtçı RX 9070 XT, donanım bağdaştırıcısı, etkin RDNA4 ağ kodu, `optimized=1`, sıfır deneysel model, geçerli RenoDX, taze kaynak kare, başarılı çağrılar ve hata yokluğu birlikte doğrulanınca ACO’yu bu koşullardan çıkarır. İstek tek başına yeterli değildir. Yeni veya doğrulanmamış çalışma zamanı bu çıkarımla kabul edilmemelidir. Sürüm ve izin için bağımsız inceleme gerekir.
* `MochizukiNrGetControlDefaults` sonrasında 624 baytlık kontrolün tamamı tutulur. Quality için istek katmanı sıfırdır. Sade yolunda 1, 4, 2, 2, 3 ve güç 2.00 uygulanır. Yeniden kullanım ile harici kişi, koruma, boiling, #503 ve keskinleştirme geçişleri kapalıdır. Ölçüm noktası bağımsız ağın SDR çıktısıdır. Sonradan başka işlemler açık olan ürün yoluna genellenemez. `GetInfo` en az 376 bayt döndürmelidir. Kararlı karelerde `pass_path=7`, iş başına geçerli `current_silver` ve sıfırdan büyük geçmiş kullanım yüzdesi gerekir. Bu son yüzde API’nin kayan penceresidir. Tek karede tam hangi geçmiş örneğinin kullanıldığını ispatlamaz.

## Geometri ve kararlar

`geometry.stamp(folder, meta, observations)` ek kayıt olarak `geometry.json` üretir. Dosyaları yazmadan önce bağımsız alan işaretleri, kaynak yetkisi ve gerçek pozlama zaman çizelgesi hazırlanır. `neverball.stage` aynı işi tanı arşivinden yapar. LNR-DV1 için F×H×W boyutunda float32 `d.npy` ve `z.npy` sırasıyla pozitif kamera Z ve noktanın önceki kameradaki beklenen Z değerleridir. `v.npy` son ekseni iki olan float32 üst sol başlangıçlı, sağa ve aşağı pozitif piksel akışıdır. `valid_d.npy` ve `source.npy` uint8’dir. Geçerli derinlik 1, hareket kaynağı geçersiz 0, dünya 1, bağımsız nesne 2. Geçersiz eleman dosyada sıfır, model girişinde NaN olur. Geçerli sıfır hız korunur.

Her gözlemde `id, prev_id, time_us, phase, physics, camera, viewport, jitter_xy, anchors` bulunur. Kamera tam satır sıralı 4×4 dönüşüm, viewport tam görüntü olmalıdır. İzdüşüm noktaları `[x,y,qx,qy,D,Zprev]` düzenindedir. Kare ve kaynak başına varsa en az 16 ayrı konum istenir. Zaman, birim, eksen, X, D, V, geçerlilik, önceki kare, model veya kontrol uyuşmazlığı ölçümü durdurur. Her dosya için bütün SHA-256 ve her kare için kanalların kendi özeti kilitlidir. Veri toplama sırasında henüz bilinmeyen R veya R2 ağ girişine gidemez.

`bridge.evaluate(paths, model)` yalnız açık veriyi işler. `bridge.exam(paths, model, package, exclude, lock)` ise yalnız bildirimlerden mühür üretir. Bağımsız inceleme ile aile soyunda `lineage` altına geometry, material, route, lamp ve bilinen target özetleri beklenir. Hiçbir sınav hedefi bu adımda okunmaz. İkinci çağrıya önceki `seal` ve doğrulanmış adayı denetleyen `eligible(binding)` eklenir. Bu işlev açık koşullar sağlanırsa tam olarak True döndürmelidir. `locks.py` fiziksel görüntü, geometri, oyun ve Silver alanları için ayrı tek kullanımlık kilitler kurar. Her aile ve alan ilk okumadan önce `.work/geometry_motion/spent` altında kaydedilir. Aynı verinin farklı kilit yolundan tüketilmesi de engellenir. Başarısızlık ve çökme bu kaydı geri almaz. Dört gerçek sınav henüz açılmadı.

Karşılaştırma, her aile ve renk aktarımı başında geçmişi temizler. X, D, V, önceki gerçek D ile beklenen Z dışındaki etiketler yalnız ölçümde kalır. P07m, R42, R50, R52, S32, G32 ve P20 kendi RGB yollarında çalışır. Statik sınır tam 0,05 pikseldir. Çiftli güven aralığı, R2 payı ve görünüm marjları dondurulmuş ölçerlerden gelir. En az sekiz aile ve her grupta 64 piksel aranır. Güvenilir X→R paydası varsa kapanan ham hata payı ve aynı 4.000 çekimden aralığı hesaplanır. sRGB8’e dönüş X’i değiştirirse bu bölüm sadece tanısaldır. Kusur alanları kopyalanarak iz sınavı geçilemez.
