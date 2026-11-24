# Lemmylevni 2.3.8 tam paket tarifi

Tarif 2.3.1'in sabit arşivini montaj tabanı, son teslim edilen 2.3.7 NR
paketini ayrı yükseltme girdisi olarak kullanır. 2.3.7 kaynağı
`fabf2633a28f2a3a88f929a0bf61e06428fe5a73` ve tam paket kimliği
`recipe.py` içinde sabittir. NVIDIA model dosyası ve iki özgün lisans,
bu doğrulanmış teslimin `Ekler/NeuralHub-NR` dizininden alınabilir.

```sh
bash packaging/v238/build-product.sh /path/to/pinned-build-support /new/build

bash packaging/v238/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-2.3.7-NR-Dahil \
  /inputs/Lemmylevni-2.3.7-NR-Dahil/Ekler/NeuralHub-NR /tools/pwsh

python3 -B packaging/v238/recipe.py source --repo "$PWD" \
  --revision "$(git rev-parse HEAD)" \
  --out /new/Lemmylevni-2.3.8-final-Kaynak.zip
```

İlk komut temiz bir kaynak commit'i üzerinden çekirdeği, Mochizuki
runtime'ı, x64 köprü hostunu, üç x86 vekilini ve Daniel FFX kopya DLL'ini
derler. CPU iş akışının sonuçları aynı kaynak kimliğine bağlanır.

İkinci komut önce tam kurucu matrisini, sonra x64 ve x86 yaşam döngüsünü
sırayla çalıştırır. Her mimaride 2.3.7'den etkin Daniel profiliyle
yükseltme, yeniden kurulum ve geri alma dahil gerçek PowerShell işlemleri
uygulanır. Ek ayar makbuzu normal 3 geçiş, kapalı Fast ve kesirli 2,30
tercihlerinin korunmasını bağlar. Bu işlemler sentetik oyun dosyalarıyla
çalışır. Başarılı teslim `/new/package/delivery/` içinde ZIP ve ayrı
makbuzları içerir.

DX11 FSR 3.1 statik kütüphanelerinin kimlikleri
`BUILD-INFO.json` içindeki `release_payload.static_libraries` alanına,
AMD bildirimi `Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt` dosyasına
bağlanır. `recipe.py --help` alt adımları gösterir.
