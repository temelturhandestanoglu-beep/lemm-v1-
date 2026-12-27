# 42 • Tek müdahalenin ardından ne değişiyor?

[Asıl ölçüm](../stages42/README.md) her karede yeni açılan duvarı inceliyor. [Bu okuyucu](audit42.py), tek seferlik değişikliğin sabit adresini, aynı hizadan hareket eden ön nesneyi ve görüntünün kalanını 3–7. karelerde ayrı izler. Dört müdahale kolu iki gerçek ağda, yazılım Vulkan ile önceden üretilmiş kayıtlardan okunur. Buradan oyun performansı, yeni yöntem başarısı veya tek bir aşamanın nedensel payı çıkarılamaz.

## Çalıştırma

Bu dizinde, asıl doğrulayıcıdan her iki ağın da `stages42/{small,silver}-3-v3.json` kaydı geldikten sonra çalıştırılır. Yeni ağ çağrısı veya derleme yoktur.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
taskset -c 0 nice -n 15 python3 -B -m unittest test_audit42.py
taskset -c 0 nice -n 15 python3 -B audit42.py /workspace/scratch/mochi40 --save
taskset -c 0 nice -n 15 python3 -B audit42.py /workspace/scratch/mochi40 --verify
```

`--save` yalnız yeni `audit42.json` açar. `--verify` çıktıyı yeniden hesaplayıp metni birebir karşılaştırır. Seçeneksiz çağrı aynı denetimlerle özeti yazdırır. `--preview-small` yalnız Small a girdisini dener, sonuç kaydedemez. İlk hafif deneme bu sınırdadır.

Tam rapor her ağın iki işlemini, bütün ham SHA-256 özetlerini, kare sırasını, çağrı sayımlarını, ayrı kontrol kayıtlarını, ikizleri ve müdahale alanlarını doğrular. A ve B ham özetleri aynı olmalıdır. Aynı baytları ikinci bir örnek saymayız. Model ve program kimliği için asıl kaydın doğrulamasına dayanılır. Okuyucu ağ dosyalarını yüklemez. Girdi, yanıt ve ekran aynı fiziksel kareye hizalanır. İlk karedeki iki çağrı nedeniyle kare t için düzlem dizini t+1'dir.

## Okuma anahtarı

- `wall_vs_clean` açılan duvarın aynı 8 × 269 merkezinde yöntem çıktısı eksi şeritsiz ikizi izler. `wall_effect` aynı adreste müdahale eksi özgün şeritli görüntüdür. `stripe_effect` aynı ikinci farkı hareketli nesnenin arka sekiz sütununda ölçer. Nesnenin x başlangıcı 56, 64, 72, 80 ve 88 olur. Nesnedeki değişimi arkasındaki duvara göre kalite kaybı saymıyoruz.
- `direction` içindeki `mean_signed` ve `mean_abs` şerit eksi girdi duvarının birim yönüne izdüşümün ortalaması ve ortalama büyüklüğüdür. Hareketli şeritte duvar dokusu değişir. Bu yüzden zamansal fark, işaret geçişi ve ters yöndeki küçük ucun büyüklüğü için 3. karenin ekseni sabittir. `clipped_by_cancellation` beş mutlak değerin toplamından işaretli toplamın büyüklüğünün çıkarılmasıyla bulunan ortalama iptal payıdır.
- Her `pny` dizisi P, N ve Y farklarının sıfırdan farklı olmasına sırasıyla 4, 2 ve 1 ekleyen sekiz göz sayar. Örneğin 1 yalnız ekrandaki, 6 ise ekrana yansımayan P ve N değişimidir. `after` yalnız 4–7. karelerdeki 8.608 piksel-kareyi birleştirir. `cosine` merkezlenmemiş yön uyumudur. `slope` sıfırdan geçen doğrunun eğimidir. Tanımsız oranlar boş bırakılır. `delayed_n` bir önceki N farkıyla sonraki Y farkını eşler. Önceki katkılar, çevre ve yuvarlama bu ilişkiyi değiştirebilir.
- `frames` içinde 320 × 320 görüntü çakışmasız sekiz bölgeye ayrılır. `fixed` gerçek 8 × 279 hedeftir. `earlier` ve `later` önce ve sonra açılan alanlardır. `trailing8`, `mid8` ve `leading8` hareket eden nesnedir. `pending` daha sonra kapanacak, `never` hiç kapanmayacak alandır. Herhangi bir RGB8 değişimi bir kod dahi olsa sayılır. Mutlak toplam ve dışarıdaki en kötü piksel büyüklükle yaygınlığı ayırır. `mixed_y_abs` aynı konumda `both − input − history + event` ifadesinin mutlak RGB toplamıdır. Ortak müdahalenin ayrı kolların toplamından sapmasını gösterir. Sonraki karelerde taşıma ve RGB8 yuvarlaması da bu değere dahildir.
