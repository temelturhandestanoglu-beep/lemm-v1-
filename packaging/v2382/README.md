# Lemmylevni 2.3.8.2 tam paket tarifi

Tarif 2.3.1'in sabit arşivini montaj tabanı, son teslim edilen 2.3.8.1 NR
paketini ayrı yükseltme girdisi olarak kullanır. 2.3.8.1 kaynağı
`b3327ed3adf1a177d1e7f2fe4b363a048979b1f5` ve tam paket kimliği
`recipe.py` içinde sabittir. NVIDIA model dosyası ve iki özgün lisans,
bu doğrulanmış teslimin `Ekler/NeuralHub-NR` dizininden alınabilir.

```sh
bash packaging/v2382/build-product.sh /path/to/pinned-build-support /new/build

bash packaging/v2382/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-2.3.8.1-NR-Dahil \
  /inputs/Lemmylevni-2.3.8.1-NR-Dahil/Ekler/NeuralHub-NR /tools/pwsh \
  /fixtures/v0.10.0-pre.1/neuralhub_host.dll

python3 -B packaging/v2382/recipe.py source --repo "$PWD" \
  --revision "$(git rev-parse HEAD)" \
  --out /new/Lemmylevni-2.3.8.2-final-Kaynak.zip
```

İlk komut temiz bir kaynak commit'i üzerinden çekirdeği, Mochizuki
runtime'ı, x64 köprü hostunu, üç x86 vekilini ve Daniel FFX kopya DLL'ini
derler. CPU iş akışının sonuçları aynı kaynak kimliğine bağlanır.

İkinci komut önce tam kurucu matrisini, sonra x64 ve x86 yaşam döngüsünü
sırayla çalıştırır. Her mimaride 2.3.8.1'den etkin Daniel profiliyle
yükseltme, yeniden kurulum ve geri alma dahil gerçek PowerShell işlemleri
uygulanır. Ek ayar makbuzu normal 3 geçiş, kapalı Fast ve kesirli 2,30
tercihlerinin korunmasını bağlar. Bu işlemler sentetik oyun dosyalarıyla
çalışır. Başarılı teslim `/new/package/delivery/` içinde ZIP ve ayrı
makbuzları içerir.

Matris ve yaşam döngüsünün son girdisi, NeuralHub 0.10.0-pre.1'in özgün
15.724.544 baytlık host DLL’sidir. Beklenen SHA-256
`2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89`.
Doğrudan `recipe.py matrix` ve `recipe.py lifecycle` çağrılarında dosya
`--verified-host-fixture` ile verilir. Testler bu dosyayı geçici bir kullanıcı
profilinde doğrular. Windows kurucusunu veya GPU işini çalıştırmaz.

DX11 FSR 3.1 statik kütüphanelerinin kimlikleri
`BUILD-INFO.json` içindeki `release_payload.static_libraries` alanına,
AMD bildirimi `Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt` dosyasına
bağlanır. `recipe.py --help` alt adımları gösterir.

## Hazırlık ve ABI kapısı

Bu tarifin varlığı başarılı ürün derlemesi değildir. Son temiz ürün commit'i,
yedi derleme, tam CPU iş akışı, gerçek PowerShell matrisi, iki mimaride
yükseltme/geri alma ve teslim mühürleri tamamlanmadan yayın kabulü verilmez.
Durum `docs/releases/2.3.8.2/OLCUM.md` içinde izlenir.

`nr_export_contract.py` yalnız bu profilin özel builder örneğine bağlanır.
2.3.1 montaj tabanındaki sekiz export kimliği ve yeni hazırlık API'sini
içeren dokuz export kimliği ayrı sabittir. Alt süreç dahil hem derleme
toplama hem paket doğrulama aynı yeni ABI'yi ister. `recipe.load('build')`
ile yüklenen tarihsel 2.3.6 kuralları ve `packaging/v2381` değiştirilmez.

Odaklı regresyonlar:

```sh
python3 -B -m unittest discover -s packaging/v2382 -p 'test_*.py' -v
```
