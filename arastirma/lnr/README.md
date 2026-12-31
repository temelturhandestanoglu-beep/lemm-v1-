# LNR · bağımsız araştırma

```bash
. .work/fresh/bin/activate && python lnr.py pilot
```

Bu tek satır, hazırlanan Linux ortamında `arastirma/lnr` içinden doğrulandı (20261231T100656Z-pilot-06d0f35a). **Yeni klonda ilk kurulum ve pilot** için Python 3.12, C++17 derleyicisi, make ve pip erişimiyle aynı dizinde şu satırı çalıştırın.

```bash
python3 -m venv .work/fresh && . .work/fresh/bin/activate && python -m pip install -r requirements.txt && python lnr.py pilot
```

Her gerçek girdi için aynı zamana ve boyuta ait tek çıktı. Eğitim sıfırdan, yalnız kendi kontrollü sahnelerimizde. Başlıca sonuçlar [SONUC.md](SONUC.md) ve [ham tablolarda](evidence/tablolar.md). A1 sekiz kilitli sentetik dizide ortalama doğrusal RGB MAE'yi 0,036064'ten 0,011953'e indirdi. Ürün kalitesi ve donanım kabulü açık. Silver Optimized karşılaştırması bekliyor.

## Doğrudan motoru çalıştırma

Seçilen [model/A1.lnm](model/A1.lnm) 1280 bayt. [Şekiller ve SHA-256](model/A1.json). Örnek ilk dört braid-0 pilot karesinden 32×24 renk kırpması, kılavuz yok. Sıra başına 9.216 bayt doğrusal FP32 RGB. Aşağıdaki komutlar PyTorch veya oyunu çağırmaz. Çıktı dosyası önceden varsa yeni ad seçin.

```bash
cmake -S runtime -B .work/build -DCMAKE_BUILD_TYPE=Release
cmake --build .work/build --config Release -j2
.work/build/lnrcpu model/A1.lnm data/example.lnr .work/sample.rgb 0 0
```

Linux GCC 14.2 için örnek çıktının SHA-256 özeti `e959c3201cea380f6734988d61cdbbb835b9b36859a28950bdb9149d7263c16e`. Başka işlemcide sayısal eşdeğerliği [ön kayıt](ON-KAYIT.md) sınırlarıyla değerlendirin. Komut satırı da aynı oynatıcıyı başlatır.

```bash
python lnr.py replay --model model/A1.lnm --input data/example.lnr
python lnr.py replay --model model/A4.lnm --mode 2 --policy legacy --debug
python lnr.py doctor
python lnr.py test
python lnr.py clean
python lnr.py verify
python lnr.py report
```

Her koşu `.work/runs/<kimlik>/` içinde ayrıdır. `run.json` başlangıçta incomplete, başarıda complete, hatada failed olur. `pilot` küçük train/dev üretir, tek örnek ve A1 eğitir, dışa aktarır, derler, oynatır, sayısal eşleşmeyi ve dört kontrolü ölçer. `clean` ürün ve hazır modeller olmadan ayrı bir kopyadan pilotu tekrarlar. `verify` teslim, kaynak ve ağırlık kimliğini, kayıtlı bölümleri ve çalışma ağacının kapsamını sınar. `report` depodaki ham geliştirme ve sınav sonuçlarını tekrar özetler. Yeni ölçümler kendi klasörlerinde kalır.

## Eğitim ve değerlendirme

```bash
python lnr.py generate
python lnr.py train --stage A1 --preset full
# Aşağıdaki yolları ilk komutların yazdığı kimliklere göre seçin.
A1=$(ls -td .work/runs/*-train-*/ | head -1)
python lnr.py export --checkpoint "${A1}last.pt"
python lnr.py train --stage A2 --parent "${A1}last.pt"
python lnr.py train --stage A4 --parent "${A1}last.pt"
python lnr.py train --study --parent "${A1}last.pt"
python lnr.py evaluate --split dev
python lnr.py evaluate --split exam
```

`train --seed 947` bağımsız tekrardır. Kesinti deneyi için `train --stop 80` ve aynı ayarlarla `train --resume .work/runs/KIMLIK/last.pt` kullanın. Gerçek kesintide ilk sağlam denetim noktası gereklidir. `--study` ana A2 ve A4 ile kısaltılmış kayıp denemelerini birlikte yeniden üretir. Yeni eğitimin best.lnm dosyasını `replay --model` ile açın. `evaluate` sabit adayları kullanır, yeni eğitimi kendiliğinden seçmez. `generate --split exam` ve sınav ölçümü [kilidi](evidence/exam-lock.json) denetler. Sonraki çalışmalar aynı sınavın tekrarıdır. Bu aileler tekrar kör kabul edilemez.

`replay` LNR1, LNR-D1 JSON veya x, cut ve isteğe bağlı mv, depth, hud içeren NPZ okur. Hedefler çekirdeğe gönderilmez. Mod 0 tek kare, 1 düz geçmiş, 2 güven kapısı. `--debug` için [kayıt sırası ve renk sözleşmesi](docs/mimari.md). `evaluate --reference KLASOR` yalnız [doğrulanabilir eş kaydı](docs/referans.md) işler. Arşiv, özel görüntü ve çalışma çıktısını Git'e eklemeyin.

## Vulkan ve ölçüm

Vulkan 1.2 SDK, zaman damgalı aygıt ve glslang gereklidir. [Yerel yazılım sürücüsü ve önkoşullar](docs/vulkan.md) ile [ölçüm kapsamı](docs/benchmark.md). Gerçek RX 9070 XT için uygun sürücüyü kullanın, yazılım ICD'sini seçmeyin.

```bash
python lnr.py test --vk
python lnr.py replay --vk --precision fp16 --model model/A1.lnm --input data/example.lnr
python lnr.py parity --vk --checkpoint "${A1}last.pt" --model model/A1.lnm
python lnr.py benchmark --model model/A1.lnm
python lnr.py benchmark --vk --precision fp32 --model model/A1.lnm
python lnr.py benchmark --vk --precision fp16 --model model/A1.lnm
python -m tools.loop
python -m model.cost
```

`tools.loop` derlenmiş iki oynatıcıda yinelenen küçük sentetik diziyle AB/BA/AB düzenini sınar. Gerçek kayıt için `benchmark --vk --full --model model/A4.lnm --mode 2 --input .work/sequence.lnr` kullanılır. Karşılaştırma aynı LNR ağırlığının geçmişi açık ve kapalı yollarıdır.

Windows PowerShell için aşağıdaki yol **denenmedi**. Visual Studio x64 geliştirme kabuğu ve uygun Python paketleri gerekir.

```powershell
py -3.12 -m venv .work\fresh
. .\.work\fresh\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python lnr.py pilot
python lnr.py replay --model model/A1.lnm --input data/example.lnr
```

[Veri](docs/veri.md) · [Ölçütler](docs/olcum.md) · [Bağımlılıklar](docs/kaynaklar.md) · [Gelecek bağlantı](docs/entegrasyon.md) · [Hata günlüğü](evidence/hatalar.md) · [Devam](DEVAM.md)
