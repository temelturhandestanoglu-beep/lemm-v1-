# Witness 3,00 ve sabit NVIDIA referansları

**Bu deney yalnız tam güvenli, yerleşmiş gösterim hesabını ölçer.** Yeni yüzeyde komşudan veri alan Witness bölümü bu durumda çalışmaz. Bu yüzden sonuç, açılma kalitesi veya gerçek oyunda NVIDIA'ya yakınlık kanıtı vermez.

## Ne çalıştırıldı?

[Ölçüm betiği](witnessstill25.py) önceden seçilmiş Witness kaynağını ve Plum kontrolünü ayrı ayrı SHA-256 ile denetler. Witness özeti `040d26797fc094b7d776be1aa151d8f5d990d8fa8c22144489f71e6860585018`. Plum özeti `11c58efa1858bd64bcb57ae13e3bfe587e8c6df22f7616f98704f81cc047b2c5`. Her kaynaktan [Orchard eşlik yoluyla](jointparity.py) `v4_picture` ve gerekli yardımcı kod çıkarılır. İki bağımsız derleme, SPIR-V doğrulaması ve iki ayrı çalıştırma yapılır. Tam shader farklıdır. Witness'ın komşu denetimi `v4_picture` çağrısından önce, yalnız yeni açılma pozitif ve geçmiş geçersizken çalışır.

Girdi dokuz [sabit JPEG](../koruma/pins.json) içindeki X ve ilk iki AMD görüntüsü P, Q. Her iki yuvada gruplu hesap, güç 3,00, tam güven, geçerli geçmiş, sıfır boşluk, yaş ve merkez değişimi kullanılır. Güncel ve önceki katkılar birinci yuvada P−X, ikinci yuvada Q−P olarak eşitlenir. Shader NVIDIA hedefi, stil veya V3 çıktısı almaz. Örnekler arası hareket vektörleri, geçmiş yazımı, tam RenoDX geçişi ve ağ çağrısı yoktur.

Tek bir Witcher 3 sahnesi, Standart, Natural ve Cinematic olmak üzere üç stil. Her stilde yalnız 1–3. gruplar ölçüldü. Grup 0 hesap dışında kaldı. 288 adet 108×108 bölge, 3.359.232 merkez. Geçmiş serilerde incelenmiş aynı bölgeler yeni bir kör sınav oluşturmaz. Ağırlık veya eşik ayarlanmadı. N1 ve N3 kaydedilmiş NVIDIA birinci ve üçüncü değerlendirme panelleri. Sade güç seviyeleriyle özdeş değiller.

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
