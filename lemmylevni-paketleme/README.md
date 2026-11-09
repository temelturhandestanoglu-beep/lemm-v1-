# Lemmylevni paketleme betikleri (1.3.1)

Claude oturumunun geçici klasöründe çalışan betiklerin kopyası. İçlerindeki yollar (`S=/tmp/claude-0/...`,
`/home/claude/kaynak11/pk/...`, `/home/claude/kaynak11src/...`) o makineye göredir; başka yerde değiştirilmeli.

- `mkpatch131.sh <rev> <out.patch>`: bozulmamış Lemmylevni-1.1-Tam-Kaynak → depo `<rev>`, `p131files.txt` dosyaları.
- `pack_131.py <ci_run_id> <rev>`: Test4 paketinin hardlink kopyası + yeni OptiScaler.dll (`gh13/`), x86 köprü
  dosyaları (`x86out/`, `tools/dx9-x86/build-dxgi-depth-mingw.sh` çıktısı), kaynak yaması, components.json /
  BUILD-INFO / payload / layout.ps1 pin'leri / critical-files, OKU-BENI notu, Optimized varsayılanı
  (`optimized-default.ps1` = transaction.ps1'e eklenen H024-OptimizedDefault).
- `verify_pkg.py <paket>`: hash/critical/runtime/component denetimi ("ALL OK").
- `exph.py`: installer'ın exports_sha256 hesabı.
- `srczip_131.sh <rev>`: tam kaynak zip'i (git archive + yamalar + Licenses).
- OptiScaler.dll: `.github/workflows/optiscaler.yml` (push ile); DLL taslak sürüme (`derleme-<run_id>`) yüklenir.
