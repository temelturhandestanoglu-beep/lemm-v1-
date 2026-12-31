# LNR Piksel araştırması

**Araştırma sürüyor, kabul verilmedi.** Neverball 1.6.0 için tek karelik, HUD öncesi RGB çıkarımını yapan C++ ve OpenGL kodu, öğrenilmiş ağırlıklar ve denetimler bu dizinde. [Sonuç ve sınırlamalar](SONUC.md) · [Aynı girdide ölçümler](OLCUMLER.md) · [Devam](DEVAM.md) · [Açık gerileme](assess/gerileme-28.md) · [Oyun](screen/SONUC.md).

## Son araştırma modeli

[P20 tek ağırlık dosyası](wide/p20.lnp) 6.136 bayt. SHA-256 `8189d5646c818124dd33506de9166e795b6fe58d51cb26d9fb59a86cfed08bf3`. Aynı gövde yakın ve geniş çevrede birer kez çalışıyor. Beş yeni katsayı yalnız parlaklık farkını ölçekliyor. [Linux P20 çalıştırıcısı](wide/MOTOR.md) ve [aynı oyun karelerinde CPU karşılaştırması](wide/OYUN.md) ayrı. P20'nin Windows paketi yok. P07m ve P17 arşivleri kendi kimliklerini taşır.

## Bugün deneme

Önceki R42 paketi [yerinde](../delivery/r42-win-source.zip). Ayrı klasörde denemek için en kapsamlı zinciri olan [P07m Windows x64 kaynak paketi](engine/p07m-win.zip) var. [P17](engine/p17-win.zip) ışık deneyi için ikinci seçenek. İkisinin de Windows üzerinde çalışması ve donanım performansı doğrulanmadı. P07m çapraz bağlandı. P17 kaynak bütünlüğü ve komut ayrıştırması denetlendi. İkisi farklı model, aynı kurulumun içine açmayın.

| Arşiv | SHA-256 |
|---|---|
| P07m | `cfc0d56ec73b511277d4aafe88c16018d86fb4bb9daa4e5837e8ee23c08be8d1` |
| P17 | `00e6e9536f79b746715ada5cf1b38eca008097aa58e06d29e67f3a7c1b9441b2` |

Windows PowerShell 5.1 x64'te önce `Get-FileHash .\p07m-win.zip -Algorithm SHA256` ile karşılaştırın. Boş ve yazılabilir kısa bir klasöre açın. Kişisel oyun klasörüne kurmayın. İlk kurulum internet ve disk alanı gerektirir. Kullanılan açık kaynak oyun dosyaları, araç zinciri ve SDK arşivin içinde yoktur. Paketin kendi klasöründe şu sıra önerilir.

```powershell
.\LNR.ps1 Kontrol
.\LNR.ps1 Kur
.\LNR.ps1 Dogrula -Offline
.\LNR.ps1 Oyna -Level easy -Height 1080 -Offline
```

Başlangıç kapalı. Oynanışta F3 ile açıp kapatın, başlıktaki adı, özeti ve ON/OFF işaretini izleyin. Çıktıdan sonra `.\LNR.ps1 GeriAl -Offline`, özgün oyun için `.\LNR.ps1 Asil -Offline`, yeniden kurulum için `.\LNR.ps1 Kur -Offline`. [Ayrıntılı kurulum, başarısızlıklar ve performans komutları](engine/KULLANIM.md). Ekran görüntüsü ve kayıtlar yereldir.

## Araştırmayı çalıştırma

Aşağıdaki komutlar g2 kökünde, Python 3.12, NumPy 2.3.5, CPU PyTorch 2.8.0, Pillow ve proje bağımlılıklarının bulunduğu Linux ortamında çalıştırıldı. Derleme denetimleri C++ derleyicisi, ekran aracı testi Node.js kullanır. Kabul amacıyla yalnız veri ve kod kimliği doğrulanan çıktılara güvenin.

```sh
python3 -B s32/next/pixel/lnr.py doctor
python3 -B s32/next/pixel/lnr.py verify
python3 -B s32/next/pixel/lnr.py test
python3 -B s32/next/pixel/lnr.py continue --one
python3 -B s32/next/pixel/lnr.py continue
python3 -B s32/next/pixel/lnr.py report
```

İlk iki tek adım P01 ve P02 eğitimini yaptı. Hazır çalışmalar bitince ardışık iki çağrı ters iz ve nötr bölge karşı örneklerini eğitti. Sonraki çağrılar karşıt güncelleme, doğrusal çözüm, doğal çözünürlük ve mesafe ölçümleri yaptı. Sıradaki işlem yerel ilerlemeye bağlıdır. İkinci yazıcı reddedilir. Yalnız açık veri kullanılır. Her çağrı sonludur. Bekleyen işin sürmesi için açık bir süreç gerekir.

## Veriyi yeniden üretme

Bunlar **temiz laboratuvarı yeniden oluşturma** komutlarıdır. Mevcut büyük veri bankaları korunarak kullanıldı. Yalnız train ve dev üretir. Temiz makinede birkaç GiB ek alan ayırın, eski arşivi ve kullanıcı kurulumunu değiştirmeyin. Yeni tam çalışma alanında `.work/pixel` boş olabilir. Veri üretimi bittikten sonra tek işi yeniden eğitmek için örnekteki adı kullanın. Ağırlık özeti arşivle karşılaştırılır.

```sh
export PYTHONPATH="$PWD/s32/next/pixel:$PWD/s32/next:$PWD/s32:$PWD"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LP_NUM_THREADS=1
python3 -B s32/next/pixel/reproduce.py images
python3 -B s32/next/pixel/reproduce.py train p07m
python3 -B s32/next/pixel/reproduce.py check
```

Eğitim ve karşılaştırma dosyaları `evidence` altında. Her temel deney için aynı adlı JSON, veri özeti, eğitim kaybı, katman ve tohum kaydı var. Ek denemeler için `research.py`, `conflict.py`, `cue_train.py`, `sensor.py` ve `receiver.py` kesin tarifleri taşır. P19 tek doğrusal çözümdür, Adam kullanmaz. Ara kayıtlar ve model dışa aktarımı atomiktir. P07 kesintisiz ve 400. adımdan yeniden başlatılmış sonuçlar [aynı](evidence/recovery.json). Yalnız CPU deterministik yolu denendi.

## Görüntü hattı

Tek geçişli SDR tam aralık sRGB8 çözümü → doğrusal Rec.709 → özellikler → piksel başına parlaklık ve iki renk farkı → sınırlı artık → kırpma → en yakın sRGB8. Alfa ve HUD korunur. HDR, geçmiş kare, poz bilgisi, hareket vektörü, fiziksel hedef, oyun adı ve öğretmen ağırlıkları oyun girdisi değildir. P07m ve P17, LNG3 v20, 1.502 FP32 parametre. P02 yalnız kare kontrolü. R42, R50 ve R52 davranışları eğitimde ayrı kısıtlarla sınandı. Kod ve ağırlıklar Silver çalıştırıcısı istemez.

Linux için [motor kılavuzu](engine/README.md), kaynak üretimi ve yalıtılmış kurulum komutlarını içerir. Yerel oyun SDK'sını yeni bir laboratuvarda hazırlama yolu, g2 içinden `python3 -B -c "from engine import runner as e; e.g.ensure(e.SDK)"`. Yerel karşılaştırıcı [ekran kılavuzundadır](screen/KULLANIM.md). İndeks ve fark görünümü yerel HTML üretir. Gerçek oyun görüntüsü, bağımlılık dosyaları ve kişisel yollar Git'e alınmaz.

## P20 sıfırdan okuma ve tanı

Bu kısa örnek bir doğru biçim ve giriş denetimidir. G2 kökünde yukarıdaki Python yollarını kullanın. `wide.model.sources` tek dosyayı okuyup o modelin C++ ve OpenGL kaynaklarını üretir. Dosya başlığı LNP1, yakın ve geniş adımlar 1 ve 3, Rec.709, FP32, gövde uzunluğu ve ek katsayı sayısı, ardından gövde ve beş katsayının SHA-256 özeti. Gövde tek kopya. Dosya bütünlüğünden sonra hesap çalışır.

```sh
python3 -B -m unittest wide.test_model wide.test_paired_game
python3 -B -c "from wide.model import ROOT,infer; import numpy as np; print(infer((ROOT/'p20.lnp').read_bytes(),np.full((48,72,3),.18,'f')).shape)"
```

Yeniden üretim sırası `python3 -B -m wide.learn`, `python3 -B -m wide.regress`, `python3 -B -m wide.identity_test`. Birincisi yalnız eski eğitim ailelerinden kalibrasyon yapar. Diğerleri açık veriyle inceler. Üçü de çalıştırıldı. Yeni çıktılar için boş yerel çalışma alanı kullanın. Oyun içinde kaynak üretiminde gömülen katsayılar, P20 dosyasından yeniden üretilen kaynaklarla testte birebir karşılaştırılır.

## Silver ve sınav sınırı

Kullanılabilir iki bağımsız lisanslı R ve R2 oturumu bulunmadı. [Önceki biçim ve teslim kuralları](../silver/README.md) aynı. Piksel ağı için aynı seçenekleri aşağıdaki giriş noktasına verin. Aşağıdaki boş karşılaştırma ölçüm yokluğunu gösterir. Gerçek geliştirme kayıtlarıyla `collect` ve `compare` seçenekleri kullanılabilir. Kör sınav açılmadı.

```sh
python3 -B s32/next/pixel/silver_pixel.py doctor
python3 -B s32/next/pixel/silver_pixel.py compare --model s32/next/pixel/models/p07m.lnr
```

`lock.json` geliştirme kimliklerini ve dört ayrı açılmamış sınavı gösterir. `sealed.py` tek kullanımlık ölçüm, aile desteği ve eşli güven aralığı alt yordamıdır. Yeni bağımsız veri veya fiziksel kabul sonucu içermez. `report` dondurulmuş olumsuz kararları yeniden hesaplar. Dışarıdan verilen bir JSON ile kabulü açmaz.
