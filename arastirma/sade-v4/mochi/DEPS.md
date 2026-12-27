# Lavapipe denemesi için yerel geliştirme araçları

Mesa 25.2.8’in yazılımsal Vulkan yolu için Linux x86-64 çalışma dizini hazırlandı. Ubuntu Noble ve Noble Updates paketlerinin SHA-256 değerleri ilgili `binary-amd64/Packages.xz` kayıtlarıyla karşılaştırıldı. Paketler `dpkg-deb -x` ile ayrı bir köke açıldı. Sistem paketi kurulmadı. Mesa kaynakları ve derlemesi bu işlemin dışındadır.

| Paket | Sürüm | Ubuntu kaydı |
|---|---|---|
| llvm-20, llvm-20-dev | 1:20.1.2-0ubuntu1~24.04.3 | noble-updates/universe |
| libllvm20 | 1:20.1.2-0ubuntu1~24.04.3 | noble-updates/main |
| libdrm-dev, libdrm2 | 2.4.125-1ubuntu0.1~24.04.2 | noble-updates/main |
| flex, libfl-dev, libfl2 | 2.6.4-8.2build1 | noble/main |
| bison | 2:3.8.2+dfsg-1build2 | noble/main |
| m4 | 1.4.19-4build1 | noble/main |

Kaynaklar [Ubuntu paket havuzu](https://archive.ubuntu.com/ubuntu/pool/) ve [Launchpad Ubuntu birincil arşivi](https://launchpad.net/ubuntu/+archive/primary). Önceki çalışmadan alınan libllvm20 paketi yeniden doğrulandı. Açılan `libLLVM.so.20.1` özeti öncekiyle aynı, `4b93481bd1c9d42c0951275dd275d4a9d30db78c309ae2cc0405669bc6dbbf8a`.

## Bu çalışma ortamında denetim

```bash
D=/workspace/scratch/mochi40/deps
(cd "$D/downloads" && sha256sum -c ../SHA256SUMS)
source "$D/env.sh"
llvm-config --version --includedir --libdir
llvm-config --link-shared --libs native core executionengine mcjit
bison --print-datadir
flex --version
m4 --version
pkg-config --modversion libdrm libfl expat zlib libzstd
```

`env.sh` yalnız çağıran kabuğun arama yollarını, `LLVM_CONFIG`, `M4` ve `BISON_PKGDATADIR` değişkenlerini ayarlar. İki yerel pkg-config kopyasının `prefix` değeri özel dizine yöneltilmiştir. LLVM C ve C++ başlıkları, Bison iskeletleri ve paylaşımlı `-lLLVM-20` yolu doğrulandı. Expat 2.9.0, zlib 1.3.1 ve zstd 1.5.7 geliştirme dosyaları mevcut konaktan alınır. Bu kontrol için Mesa derlenmedi ve sürücü çalıştırılmadı.

## Paketlerin SHA-256 değerleri

```text
18f487c400da3e968a44ecb3783a443641bcd14e2b080ed9ed1167f4aa2c1612  bison_3.8.2+dfsg-1build2_amd64.deb
c5604f55827b50e3f568b4731b7799f86b147454c867be02bc141d9d8ce561ff  flex_2.6.4-8.2build1_amd64.deb
ffc5f987e5361a1acd7337b9b4e32e3993901453e179f275ce9a338c8004f1a8  libdrm-dev_2.4.125-1ubuntu0.1~24.04.2_amd64.deb
4d3e858dd57be617c49d87c5ddcdb35df744a4f0a559981256ae2ba174718584  libdrm2_2.4.125-1ubuntu0.1~24.04.2_amd64.deb
5d3438b7a8bd82c8e5859dbf2fefd7523a204eff8ed5f5736fe732047e938be0  libfl-dev_2.6.4-8.2build1_amd64.deb
098db71e672ded6e8194eec7132a2ca31dee49022848c7b0f77ce912d99cb445  libfl2_2.6.4-8.2build1_amd64.deb
f018e71c72c7a4742fb1aff9dc98b45586f42e6ea464d4918af7e3772b7f0658  libllvm20_20.1.2-0ubuntu1~24.04.3_amd64.deb
e4b5cbfe19826dfb35ff3c2c33d4e3a9e8327de49ad5b7b4b780abb3f6d07b74  llvm-20-dev_20.1.2-0ubuntu1~24.04.3_amd64.deb
b7ca50166943d94c786611ebe7a0dd8f5b9a9b1f81025620cf9dfcd8aac84563  llvm-20_20.1.2-0ubuntu1~24.04.3_amd64.deb
30ea715845a1863abd55d11e47ab91513130bf347852d4cdeae69e9d98fa795c  m4_1.4.19-4build1_amd64.deb
```
