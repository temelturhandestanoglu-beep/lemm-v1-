# Lemmylevni 2.3.7 tam paket tarifi

`recipe.py`, önceki 2.3.6 üreticisinin aynı kaynak, ihraç tablosu, runtime
yolları, kurulum ve ZIP mühürlerini 2.3.7 kimliğiyle çalıştırır. Sürüm
kimliği `OptiScaler/resource.h` dosyasında, üretim profili bu klasördedir.
Sabit 2.3.1 paketinden taşıma ve gerçek 2.3.6 yükseltmesi ayrı doğrulanır.

1. İkili, kaynak ve testleri içeren temiz commit oluşturun.
2. Aynı destek dizinindeki sabit Windows cross toolchain, SM5 derleyicisi,
   Wibo, glslang, DXC ve PowerShell ile yedi rolü derleyin.
3. 2.3.1 tam paketini ve doğrulanmış açılmış ağacını kullanın. NVIDIA RTX
   Remix 1.6.1'in özgün dağıtım ZIP'i ile resmî CRC envanterini sağlayın.
4. Son 2.3.6-NR-Dahil teslimi (95356098) açılmış ağaç olarak ayrı kalsın.
   İki mimari için etkin Daniel profili ve geri alma sınaması bu ağacı kullanır.

```sh
bash packaging/v237/build-product.sh /path/to/pinned-build-support /new/build

bash packaging/v237/package-product.sh /new/build /new/package \
  /inputs/Lemmylevni-2.3.1-final.zip /inputs/Lemmylevni-2.3.1-final \
  /inputs/Lemmylevni-2.3.6-NR-Dahil /inputs/nvidia-official /tools/pwsh

python3 -B packaging/v237/recipe.py source --repo "$PWD" \
  --revision "$(git rev-parse HEAD)" \
  --out /new/Lemmylevni-2.3.7-final-Kaynak.zip
```

İlk komut core, Mochizuki, x64 köprü hostu, üç x86 vekili ve Daniel FFX kopya
DLL'ini derler. CPU iş akışındaki her gerçek adım aynı kaynak kimliğine bağlanır.
İkinci komut, tam NR ağacı üzerinde 34 PowerShell senaryosu ve 2.3.6'dan x64/x86
geçişlerini çalıştırır. Başarılı teslim `/new/package/delivery/` altındadır.
Teslim makbuzu tüm ZIP SHA-256 değerini ve test edilen ağaç kimliğini içerir.
`recipe.py --help` adımları ayrı çalıştırmak için komutları gösterir.

DX11 FSR 3.1 statik kütüphane SHA-256 değerleri `BUILD-INFO.json` içindeki
`release_payload` kaydının `static_libraries` alanına bağlanır. AMD bildirimi
`Licenses/FidelityFX-SDK-FSR31-DX11-LICENSE.txt` dosyası olarak korunur.
`final` sürüm etiketidir. Fiziksel GPU ve oyun sonuçları ayrıca gözlemlenir.
