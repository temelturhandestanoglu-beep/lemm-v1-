# Lemmylevni 1.1 Base R3 kaynak kurtarma

Bu belge ürün kaynaklarını ve 364 commit içeren tam Git geçmişini aynı R3 kimliğiyle geri kurar. Ürünü derlemez veya Windows/GPU/oyun testi çalıştırmaz. Kurtarma, 28 Kasım 2026 tarihinde hem ilk kurulumda hem ayrı, sıfırdan bir tekrar koşusunda doğrulandı.

## Hedef kimlik

| Alan | Kesin değer |
|---|---|
| Ürün | Lemmylevni 1.1 Base R3 |
| Commit | `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849` |
| Tree | `ffca9eaa076b8765eda9718462696140572b77bc` |
| Canonical manifest SHA-256 | `5fd48750ab8a0f1b26f310339b57f2a6edb5238a9bf4b35d6550998b5b77e386` |
| Takip edilen dosya / içerik baytı | 11724 / 755331063 |
| Ulaşılabilir commit | 364; shallow değildir |
| Resmî Mochi kaynak pini | v0.1.0 — `a0b75c37f9cb78d59fee830301607f1a5f72c875` |

Canonical manifest özeti, bir JSON dosyasının ham SHA-256 değeriyle aynı kavram değildir. Kurtarma scripti özgün manifest algoritmasını ve bütün takip edilen dosyaların Git blob kimliklerini, baytlarını ve modlarını kullanır.

## Yol A: İki arşiv ve tek script

Gerekenler: Linux/POSIX, Python 3.12 veya sonrası, Git; yeni ve birbirinden ayrı kaynak/kanıt dizinleri. Script çalışırken ağ veya kimlik bilgisi gerekmez. Büyük iki girdi önceden hazır bulunmalıdır.

| Girdi | Boyut | SHA-256 |
|---|---:|---|
| `RESTORE-R3.py` | 5808712 | `b81872c3c2ba7c9fbbad54caa06a77b5b8766cab45e010e0d2f7acedb4d5bf26` |
| `Lemmylevni-2.3.1-final-Kaynak.zip` | 476652992 | `970e8122f9e89517f29fe9df33c76b93ab5b0aeca9d4722adcce80e4bc54e94c` |
| `mochi-v010-official-original.tar.gz` | 200601309 | `6ac7ee8738af33b5b839e3926880cf5997184f328170c13650fd6ca796466cf9` |

Tam temel kaynak arşivi: [Lemmylevni-2.3.1-final-Kaynak.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-5c726c875f6c8191a9f7fe5f6fc1d1ac_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal).

Resmî arşiv için tam olarak şu URL kullanılır:

```bash
curl --fail --location \
  'https://gitlab.com/api/v4/projects/88319462/repository/archive.tar.gz?sha=v0.1.0' \
  --output mochi-v010-official-original.tar.gz
```

Üç dosyanın bulunduğu çalışma dizininden:

```bash
python3 -B RESTORE-R3.py \
  --base-archive Lemmylevni-2.3.1-final-Kaynak.zip \
  --official-archive mochi-v010-official-original.tar.gz \
  --out r3-restored-source \
  --work r3-restore-evidence
```

`r3-restored-source` ve `r3-restore-evidence` önceden mevcut olmamalıdır. `-O` veya `PYTHONOPTIMIZE` kullanılmaz; özgün kurtarma kontrollerinin açık kalması gerekir. Başarısız koşunun çıktısını silip üstüne yazmak yerine yeni dizinlerle tekrar edilir. Script geçersiz arşiv kimliğinde kaynak oluşturmadan durur.

Beklenen son çıktı: `passed: true`, yukarıdaki yedi kaynak alanının tam eşleşmesi ve `r3-restore-evidence/recovery-result.json`. Rapor 31 yürütme fazının komutlarını, çıkış kodlarını ve log SHA-256 değerlerini içerir. Başarılı rapor ayrıca `source_clean: true` ve `source_only: true` taşır. Son `git fsck --full --strict --no-reflogs` adımı sıfır döner.

Script 195 özgün kurtarma girdisini sıkıştırılmış olarak içerir. Her girdi dosya boyutu, Git blob kimliği ve moduyla doğrulanır; girdiler `CONTROL-INPUTS.json` içinde sabit GitHub commitleri ve yollarıyla listelenir. Ürün kaynak gövdelerinde değişiklik yapmaz; mevcut tarihsel kaynak geçişlerini uygular.

### Büyük dosya okuması engellenirse: küçük parçalar

Tek dosyalı script [sabit GitHub checkpoint'ine](https://github.com/temelturhandestanoglu-beep/lemm-v1-/tree/627e80398a0ba3270eea1afa4a653ea8a444f484) kaydedildi. Büyük body içeriğinin connector üzerinden geri okunması reddedildi; bu ilk yükleme için tam remote bayt doğrulaması iddia edilmez. Aynı 5808712 baytlık scripti geri kurmak için ek küçük parça taşıması hazırlanmıştır.

`ASSEMBLE-RESTORE.py` ile `restore-r3-parts/PARTS-MANIFEST.json` ve o manifestteki 30 `.b64` dosyası alınır. İlk 29 dosyanın her biri 262144 bayt, sonuncusu 142776 bayttır. Bu yeni küçük dosyaların kalıcı checkpoint ve remote readback sonucu ana aktarım belgesine ayrıca eklenir; henüz yapılmamış yayın doğrulanmış sayılmaz.

```bash
python3 -B ASSEMBLE-RESTORE.py \
  --parts-directory restore-r3-parts \
  --out RESTORE-R3.py
```

Çıktı yolu önceden bulunmamalıdır. Birleştirici manifestin sabit SHA-256 değerini, tam 30 parça envanterini, sıra/offset/boyutları, her encoded/decoded hash'i ve son scriptin tam SHA-256 değerini doğrulamadan dosya oluşturmaz. `PARTS-MANIFEST.json` SHA-256: `312429bef12ca0169d75e88eac021bdc06e32a1e1b6877d801f7da7b2baf9201`. Birleştirici SHA-256: `dc512970b543e3af94b8a09b57df3a491d62d062818ea0bd12320f62c66159d7`.

Bu taşıma yerelde üç koşulla sınandı: 30 parçadan özgün scriptin bayt bayt aynı geri kurulması; boyutu değişmeyen bozuk base64 parçasının çıktı üretmeden reddi; mevcut çıktı dosyasının korunması. Kanıt `transport-verification.json`. Yeniden oluşan script, Yol A'daki aynı iki arşivle çalıştırılır; özgün script veya kaynak kurtarma kimliği değişmez.

## Yol B: Doğrulanmış tam bundle mevcutsa

Bu tur oluşturulan bağımsız bundle, başka bir Git deposu veya önkoşul commit gerektirmez. Henüz kalıcı yayımlanma adresi bu belgenin kapsamına dahil değildir; başka bir oturumda dosyanın gerçekten mevcut olduğu doğrulanmalıdır.

- Dosya: `Lemmylevni-1.1-R3-standalone.bundle`.
- Boyut: 384738451 bayt.
- SHA-256: `1541f9fd1cb1bf5285d13d32522a0c775cde0a0e6d2893a864cc425743ce7c93`.
- Ref: `refs/heads/recovery/r3-baseline-20261128`.
- Önkoşullar: yok.

Bundle'ın SHA-256 değeri doğrulandıktan sonra, bundle'ın bulunduğu dizinden:

```bash
git init r3-from-bundle
git -C r3-from-bundle fetch --no-tags \
  ../Lemmylevni-1.1-R3-standalone.bundle \
  refs/heads/recovery/r3-baseline-20261128
git -C r3-from-bundle checkout --detach FETCH_HEAD
git -C r3-from-bundle rev-parse HEAD 'HEAD^{tree}'
git -C r3-from-bundle rev-list --count HEAD
git -C r3-from-bundle rev-parse --is-shallow-repository
git -C r3-from-bundle fsck --full --strict --no-reflogs
```

Bu bundle boş bir bare depoda, alternates veya önceki Git nesneleri olmadan doğrulandı. Kanıt: `SOURCE-CHECKPOINT.json` ve `empty-bundle-verification.log`. Yol A ayrıca bütün çalışma ağacı dosyalarının kimliklerini otomatik doğrular.

## Tarihsel zincir

| Aşama | Son ürün commit'i |
|---|---|
| Tam 2.3.1 arşivi | `53b9e562554b82da8e551e7a71b0ae05b99b976a` |
| FPS geçişi | `bdcdbb83815aac0e4651bdc50376f8bd8c9b1306` |
| 2.3.7 final | `b5159982b03b3ae060efac51284dace26d69400f` |
| Daniel ayarları | `fabf2633a28f2a3a88f929a0bf61e06428fe5a73` |
| 2.3.8 integrated | `db4365a4acaaeae8f4da425e7565c6e4b5c79420` |
| 2.3.8.2 | `0971c53f3e23ab6bd5cbc286b2601902d38264e5` |
| Yeni 1.0 | `caadef6a691b1e7758b3612127760f76db24d363` |
| 1.02 | `11e61de0e013d894f4ff7e43965a00a2bd48b2df` |
| 1.03 | `82267b8a0402b99c930b62a4b70336cfeccb5040` |
| 1.04 | `5910e7798627cae0ad60171974ad2b47a433f48d` |
| 1.04 log düzenlemesi | `22987b6ece6f3682afacdbfeeead997368ae122e` |
| 1.04 XeFG | `1eb4c77e1252eed6b360142b54aef11b9c1fcfca` |
| 1.04 candidate | `fab212075782a749a39608a410ffc29a0f935253` |
| Daniel rc2 | `dc570a7bb55138bd14921f36020459655535a40c` |
| Daniel rc2 final | `5366a762494729e3e8c5c15e19392a5218b1ee59` |
| Resmî v0.1.0 import | `05fa4e0ae10db5abe53692f4629d77a2b279c96e` |
| 1.1 Base | `ae499825672de77e17d31c022c0082edf8725b74` |
| 1.1 Base R2 | `72e931ec1d9e614985c1aebc5025df8a12641616` |
| 1.1 Base R3 | `b0d0fde51ccbe7d0bfa90487f0103cf7288f4849` |

Kontrol deposu: [temelturhandestanoglu-beep/lemm-v1-](https://github.com/temelturhandestanoglu-beep/lemm-v1-). Girdilerin çoğu `0db662f175a8f1b95b6e8ff4528190aa1dac37b5`, ilk üç checkpoint `68cb4fdde722944b765e97f220c0ce773e754125`, FPS bundle `d1e92e277a69722e67c3a6d6f1be4d0256078ce6` commitine bağlıdır. Ürün `b0d0fde` bu kontrol deposunda sıradan checkout hedefi değildir.

## Tekrar eden hataları önleyen ayrımlar

1. R3 teslim ZIP'i tam kaynak arşivi değildir. İçindeki eski `SOURCE-RECOVERY.md` 1.04'e işaret eder; tek başına R3 kurtarma tarifi oluşturmaz.
2. `source-b0d0fde.bundle` yalnız R2 üstüne uygulanabilen 90981 baytlık farktır. Tam bundle ile aynı dosya değildir.
3. FPS bundle ref'i `refs/heads/fps-verify-target`; R2 bundle ref'i `refs/heads/work/mochi-1.1-r2-receipt-20261127` olur. Her bundle için `HEAD` kullanılamaz.
4. GitLab'ın commit tabanlı başka arşiv URL'si aynı Git bloblarını farklı tar dizin adıyla paketleyebilir. Bu durumda arşiv SHA-256 değeri farklıdır ve bu script kabul etmez. Yukarıdaki API URL'si bu tur tam beklenen arşivi verdi.
5. Kontrol deposunun varsayılan dalı eski 1.6.2 çalışmasına ait olabilir. Sürüm adı veya varsayılan dal seçimi yerine ürün commit/tree/manifest birlikte doğrulanır.
6. Eski `runners/release_context.py`, kaybolmuş `/workspace/library-files/...` ve eski scratch dizinlerini sabitler. Bunlar güncel çalışma dizini kabul edilmez; kaynak içindeki sürüme uygun giriş noktaları ve yeni, kimliği koruyan yürütücüler kullanılır.
7. Derleme, CPU testleri, sentetik yazılım GPU kontrolü, fiziksel Windows/GPU/oyun kabulü ayrı kanıt sınıflarıdır. Kurtarma PASS bunların yerine geçmez.

## Kaynak içindeki devam giriş noktaları

47 gruplu CPU workflow'unun sürüme uygun, sıralı yürütücüsü:

```bash
python3 -B r3-restored-source/packaging/v110/recipe.py cpu \
  --repo r3-restored-source \
  --out r3-cpu-evidence
```

Bu komut için workflow'un gerektirdiği derleyiciler, kütüphaneler ve ilgili yazılım Vulkan girdileri ayrıca hazırlanır. `r3-cpu-evidence` kaynak ağacının dışında ve yeni olmalıdır. Kaynak içindeki `.github/workflows/birim-testleri.yml` SHA-256 değeri `46d0a8d8640069d77e47007c5aaa6325e389c44fb289770002a36d4c2445baa9` olarak doğrulanır. Test ortamının sanitizer ayarları rapora yazılır; geçmiş `detect_leaks=0` koşusu leak doğrulaması sayılmaz.

Paket doğrulaması: `python3 -B r3-restored-source/packaging/v110/build.py verify --package <açılmış-paket>`. Gerçek kurulum işlemlerinin devam girişleri `packaging/v110/run_installer.py` ve `packaging/v110/test_mochi_lifecycle.py` dosyalarıdır; bunlar eski paket, sabit host fixture'ı, gerçek model verisi ve PowerShell ister. Sadece kaynak geri kuruldu diye bunların hazır olduğu varsayılmaz.

Bağımsız replay kanıtı: `independent-recovery-result.json`, SHA-256 `f1213f0837d6fe0ae61bdcad66f7ea73dbe3c55f0514867f53cd1d1d3f04c57e`. Başlangıç `2026-11-28T10:30:13.505123+00:00`, bitiş `2026-11-28T10:32:11.612215+00:00`. Ürün derleme/Windows/GPU/oyun bayraklarının tamamı `false` kalır.
