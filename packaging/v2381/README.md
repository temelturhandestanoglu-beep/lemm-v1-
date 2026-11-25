# Lemmylevni 2.3.8.1 tam paket tarifi

Tarif 2.3.1'in sabit arşivini montaj tabanı, son teslim edilen 2.3.8 NR
paketini ayrı yükseltme girdisi olarak kullanır. 2.3.8 kaynağı
`db4365a4acaaeae8f4da425e7565c6e4b5c79420` ve tam paket kimliği
`recipe.py` içinde sabittir. NVIDIA model dosyası ve iki özgün lisans,
bu doğrulanmış teslimin `Ekler/NeuralHub-NR` dizininden alınabilir.

```sh
bash packaging/v2381/build-product.sh /path/to/pinned-build-support /new/build

bash packaging/v2381/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-2.3.8-NR-Dahil \
  /inputs/Lemmylevni-2.3.8-NR-Dahil/Ekler/NeuralHub-NR /tools/pwsh \
  /fixtures/v0.10.0-pre.1/neuralhub_host.dll

python3 -B packaging/v2381/recipe.py source --repo "$PWD" \
  --revision "$(git rev-parse HEAD)" \
  --out /new/Lemmylevni-2.3.8.1-final-Kaynak.zip
```

İlk komut temiz bir kaynak commit'i üzerinden çekirdeği, Mochizuki
runtime'ı, x64 köprü hostunu, üç x86 vekilini ve Daniel FFX kopya DLL'ini
derler. CPU iş akışının sonuçları aynı kaynak kimliğine bağlanır.

İkinci komut önce tam kurucu matrisini, sonra x64 ve x86 yaşam döngüsünü
sırayla çalıştırır. Her mimaride 2.3.8'den etkin Daniel profiliyle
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
