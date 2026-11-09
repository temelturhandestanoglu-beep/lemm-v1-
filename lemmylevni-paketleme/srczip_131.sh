#!/bin/bash
# usage: srczip_131.sh <git-rev>  -> scratchpad/Lemmylevni-1.3.1-Tam-Kaynak.zip
set -e
S=/tmp/claude-0/-home-claude/42861130-ea4f-5890-9f5a-15201ee58d82/scratchpad
REV=$1; R=/home/claude/lemm-v1-; N=Lemmylevni-1.3.1-Tam-Kaynak
T=$(mktemp -d -p $S); mkdir -p $T/$N
git -C $R archive --format=tar "$REV" | tar -x -C $T/$N
mkdir -p $T/$N/kaynak-yamalari
cp $S/lemmylevni-1.3.1-kaynak.patch $T/$N/kaynak-yamalari/
cp /home/claude/kaynak11/pk/Lemmylevni-1.2-YeniAg-Test4/kaynak-yamalari/lemmylevni-mochi-0083.patch $T/$N/kaynak-yamalari/
cp -r /home/claude/kaynak11/pk/Lemmylevni-1.2-YeniAg-Test4/Licenses $T/$N/Licenses
FULL=$(git -C $R rev-parse "$REV")
cat > $T/$N/KAYNAK-OKU.md <<MD
# Lemmylevni 1.3.1 tam kaynak

Lemmylevni-1.3.1 paketindeki OptiScaler.dll ve 32 bit köprü dosyalarının (d3d9.dll, dxgi.dll,
OptiScalerDx9Host.exe) kaynağı. Depo sürümü: \`$FULL\`.

- Taban: Lemmylevni-1.1-Tam-Kaynak (source_revision 1bdf5656d5c6dd0ce84dbc6f40d20b312a74d358).
  1.2, 1.3 ve 1.3.1 değişiklikleri bu ağaca işlenmiş durumda. Aynı değişiklikler bozulmamış 1.1 ağacına
  \`kaynak-yamalari/lemmylevni-1.3.1-kaynak.patch\` ile de uygulanır (\`git apply\`).
- \`kaynak-yamalari/lemmylevni-mochi-0083.patch\`: Mochizuki NR runtime (MochizukiNrRuntime.dll) yaması (paketteki
  mochi derlemesi; bu ağaçta derlenmez).
- OptiScaler.dll derlemesi: \`.github/workflows/optiscaler.yml\` (GitHub Actions, ubuntu-24.04): clang 20.1.2 +
  xwin 0.10.0 (VS 17.14.44 manifesti) ile \`packaging/h025/rebuild/build-optiscaler-cross.py\`.
- 32 bit köprü: \`tools/dx9-x86/build-dxgi-depth-mingw.sh\` (xpack mingw-w64 GCC 13.2.0). Aynı araçla bayt bayt
  aynı çıkar.
- Yok: NVIDIA dosyaları (nvngx_dlssnr.dll, dlssnr*.bin, ağırlıklar), 1.1 kaynağının \`dist/\` klasörü, derlenmiş
  third_party ikilileri. Kurulum bunları kullanıcının kendi dosyalarından hazırlar.
- Lisans metinleri: \`Licenses/\` (paketteki ile aynı); dış kütüphaneler kendi lisanslarıyla \`external/\` altında.
MD
rm -f $S/$N.zip
(cd $T && zip -qr -X $S/$N.zip $N)
rm -rf $T
ls -la $S/$N.zip
