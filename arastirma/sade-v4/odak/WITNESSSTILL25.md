# Witness 3,00 ve sabit NVIDIA referansları

**Bu deney yalnız tam güvenli, yerleşmiş gösterim hesabını ölçer.** Yeni yüzeyde komşudan veri alan Witness bölümü bu durumda çalışmaz. Bu yüzden sonuç, açılma kalitesi veya gerçek oyunda NVIDIA'ya yakınlık kanıtı vermez.

## Ne çalıştırıldı?

[Ölçüm betiği](witnessstill25.py) önceden seçilmiş Witness kaynağını ve Plum kontrolünü ayrı ayrı SHA-256 ile denetler. Witness özeti `040d26797fc094b7d776be1aa151d8f5d990d8fa8c22144489f71e6860585018`. Plum özeti `11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5`. Her kaynaktan [Orchard eşlik yoluyla](jointparity.py) `v4_picture` ve gerekli yardımcı kod çıkarılır. İki bağımsız derleme, SPIR-V doğrulaması ve iki ayrı çalıştırma yapılır. Tam shader farklıdır. Witness'ın komşu denetimi `v4_picture` çağrısından önce, yalnız yeni açılma pozitif ve geçmiş geçersizken çalışır.

Girdi dokuz [sabit JPEG](../koruma/pins.json) içindeki X ve ilk iki AMD görüntüsü P, Q. Her iki yuvada gruplu hesap, güç 3,00, tam güven, geçerli geçmiş, sıfır boşluk, yaş ve merkez değişimi kullanılır. Güncel ve önceki katkılar birinci yuvada P−X, ikinci yuvada Q−P olarak eşitlenir. Shader NVIDIA hedefi, stil veya V3 çıktısı almaz. Örnekler arası hareket vektörleri, geçmiş yazımı, tam RenoDX geçişi ve ağ çağrısı yoktur.

Tek bir Witcher 3 sahnesi, Standart, Natural ve Cinematic olmak üzere üç stil. Her stilde yalnız 1–3. gruplar ölçüldü. Grup 0 hesap dışında kaldı. 288 adet 108×108 bölge, 3.359.232 merkez. Geçmiş serilerde incelenmiş aynı bölgeler yeni bir kör sınav oluşturmaz. Ağırlık veya eşik ayarlanmadı. N1 ve N3 kaydedilmiş NVIDIA birinci ve üçüncü değerlendirme panelleri. Sade güç seviyeleriyle özdeş değiller.

## Bulgular

**N3 ortalaması düştü, N1 ortalaması arttı.** V3 sabit görüntü denetimi, önceki [bölge hesabındaki](STILLS.md) FP64 gösterim vekilidir. Ham sütunlarda yeni Vulkan çekirdeği FP32 üretir. Saklama satırlarında hem V3 hem yöntem önce FP16’ya, ardından en yakın RGB8 değerine yuvarlanır. Hedefler değişmez. Birim RGB8 kodu, hata RMS. Bir bölgenin V3’e göre ortalama kare hatası 10⁻⁹’dan fazla artarsa o hedefte kayıp sayılır.

| Yol | N1 | N3 | N1 kayıp / 288 | N3 kayıp / 288 | Koyu N3 | N3 renk | N3 gradyan hatası |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ham V3 | 7,61032 | 4,05875 | 0 | 0 | 2,63045 | 2,78257 | 2,70465 |
| Ham Witness | 7,62075 | 4,03031 | 82 | 188 | 2,72097 | 2,87971 | 2,66869 |
| Saklanan V3 | 7,60752 | 4,06554 | 0 | 0 | 2,64152 | 2,79554 | 2,71221 |
| Saklanan Witness | 7,62522 | 4,03870 | 86 | 195 | 2,73307 | 2,90132 | 2,68379 |

Saklamadan sonra N1 en fazla Cinematic 113’te 7,84746’dan 9,92596’ya, N3 Standard 97’de 3,61467’den 4,31397’ye yükseldi. Koyu kenarda N3 hatası 3,96559’dan 4,12622’ye çıktı. Yatay fark hatası 2,50504’ten 2,45671’e düştü. Bir ölçüdeki iyileşme diğer kayıpları karşılamıyor.

İki kaynaktan çıkarılan çekirdek metinleri ve SPIR-V dosyaları aynı çıktı. SPIR-V SHA-256 özeti `1fdd3eab455e80ba057fe8e589702a9676c756bd0b7a4aba6b8dd82ae59eb891`. Her grubun çıktı baytları iki yöntemde ve iki yuvada aynı. Sonuçlar bir kez sayıldı. V3 ve Plum CPU denetimleri dokuz grubun önceki kayıtlarıyla birebir eşleşti. Witness FP32 ile taze Plum FP64 hesabı arasında 10.077.696 kanalda en büyük fark 0,0000283131 kod. 0,0001 kodu aşan kanal yok. FP16 değerinde 938, ardından RGB8’de 19 kanal ayrıldı. Bu yüzden saklama düzeyinde CPU değerlerini Witness’a doğrudan aktarmak hatalı olur.

## Tekrar

Odak dizininde `reach25` altında özgün `witness/v.comp` ve `plum/v.comp`, `data` altında dokuz JPEG gerekir. [Önceki sürücü düzeni](ORCHARDPARITY.md) korunur. İlk başlatmada yalnız `env.sh` ile gelen LLVM 19.1.7 sürücü kimliği denetiminde reddedildi. Aşağıdaki LLVM 20.1.2 ayarlarıyla baştan hesaplandı.

```bash
source /workspace/scratch/env.sh
export L=/workspace/scratch/lavastudy
export VK_DRIVER_FILES="$L/root/usr/share/vulkan/icd.d/lvp_icd.json"
export VK_ICD_FILENAMES="$VK_DRIVER_FILES"
export LD_LIBRARY_PATH="$L/root/usr/lib/x86_64-linux-gnu:$LD_LIBRARY_PATH"
export MESA_SHADER_CACHE_DIR="$L/cache" LP_NUM_THREADS=1
taskset -c 2 python3 -B witnessstill25.py /workspace/scratch/data /workspace/scratch/reach25
taskset -c 2 python3 -B -m unittest -v test_witnessstill25
```

İlk komut tüm kayıtla birebir karşılaştırır. `--record` yalnız yeni dosya açar. İkinci komut [kayıt](evidence/witnessstill25.json), giriş düzeni ve saklama sınamalarını yürütür. Bu yazılımsal Vulkan çalışması fiziksel GPU hızını veya bir NVIDIA modelinin yeniden çalıştırılmasını ölçmez.
