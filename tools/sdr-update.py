"""Remove the two model files from a verified installer before exporting an update."""
import hashlib
import shutil
import sys
from pathlib import Path


def sha(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


full, target = map(Path, sys.argv[1:])
excluded = {"dlssnr-amd/dlssnr.bin", "dlssnr-amd/dlssnr-small.bin"}
blocked = {sha(full / name) for name in excluded}
target.mkdir()
for file in full.rglob("*"):
    name = file.relative_to(full).as_posix()
    if not file.is_file() or name.lower() in excluded | {"sha256sums.txt"}:
        continue
    out = target / name
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(file, out)
(target / "GUNCELLEME.txt").write_text(
    "Lemmylevni 2.1.2 SDR güncellemesi, yalnız mevcut kurulum içindir.\n"
    "Oyunu kapatın. ZIP dosyasını ayrı, boş bir klasöre çıkarın. KUR.bat dosyasını açın.\n"
    "Önceden kurduğunuz oyun klasörünü seçin. Pasif SDR renk ölçümünde 2 ile açın.\n"
    "İki model dosyası oyundaki kopyadan doğrulanır. Normal oynayın. Görüntü kaydedilmez.\n"
    "Ölçüm, ölçeklemesiz NR açıkken 8 bit SDR görüntüde çalışır.\n"
    "Bu ZIP tam kurulum veya model onarım paketi içermez.\n", encoding="utf-8-sig")
lines = []
for file in sorted(target.rglob("*")):
    if file.is_file():
        name = file.relative_to(target).as_posix()
        digest = sha(file)
        if digest in blocked or file.name.lower() in ("dlssnr.bin", "dlssnr-small.bin"):
            raise RuntimeError("model in update")
        lines.append(f"{digest} *{name}\n")
(target / "SHA256SUMS.txt").write_text("".join(lines), encoding="utf8", newline="\n")
print(len(lines), "verified files, both models excluded")
