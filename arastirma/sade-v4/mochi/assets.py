"""Yayımlanan 2.1.19 ZIP'inden iki ayrı çevrimdışı deney kökü hazırlar."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ARCHIVE = "1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda"
MODELS = {
    "small": ("dlssnr-small.bin", "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33"),
    "silver": ("dlssnr.bin", "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"),
}
COMMON = "09ae6796d5cc1e14b469df611ec99dfc01c5bc5d6289ca8a7d65f5cb6c93cdac"
LIMIT = 512 * 1024**2
BASE = "dlssnr-amd"
SHADER = re.compile(
    r"(?:shaders-rdna2/(?:runtime/|temporal/)?|shaders/(?:renodx/|runtime/))"
    r"[a-zA-Z0-9_.-]+\.(?:spv|txt)"
)


def digest(src):
    h = sha256()
    for block in iter(lambda: src.read(1 << 20), b""):
        h.update(block)
    return h.hexdigest()


def common_hash(entries):
    rows = "".join(f"{entries[name]}  {name}\n" for name in sorted(entries))
    return sha256(rows.encode("ascii")).hexdigest()


def check_models():
    # Denetim kabuğu çalıştırılmaz. Yalnız iki sabit satır okunur.
    source = Path(__file__).resolve().parent.parent / "real" / "trained.sh"
    pairs = re.findall(r"'(small|silver)': \('([^']+)', '([0-9a-f]{64})'\)", source.read_text())
    if sorted(pairs) != sorted((k, *v) for k, v in MODELS.items()):
        raise ValueError("trained.sh model kimlikleri değişmiş")


LLVMP_CACHE_HEADER = "164e5e8d1ee26656a5cb2e72e13a375d303f8d7794c362f85117789b0512a21f"


def check_tree(root, model, *, runtime=False):
    name, expected = MODELS[model]
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Kök geçersiz: {root}")
    entries = {}
    folders = set()
    required = set()
    total = 0
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Bağlantı: {path}")
        if path.is_dir():
            folders.add(path)
            continue
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError(f"Özel dosya: {path}")
        key = path.relative_to(root / BASE).as_posix()
        if runtime and key == "pipeline-rdna2.cache":
            # Mesa 25.2.8 writes an empty 32-byte pipeline cache after graph construction.
            if path.stat().st_size != 32 or sha256(path.read_bytes()).hexdigest() != LLVMP_CACHE_HEADER:
                raise ValueError("Unexpected pipeline cache payload")
            continue
        if key != name and not SHADER.fullmatch(key):
            raise ValueError(f"Beklenmeyen dosya: {key}")
        required.update((path.parent, *path.parent.parents))
        total += path.stat().st_size
        if total > LIMIT:
            raise ValueError("Kök 512 MiB sınırını aşıyor")
        with path.open("rb") as src:
            entries[key] = digest(src)
    if entries.pop(name, None) != expected:
        raise ValueError(f"{model} modeli eksik veya farklı")
    if folders - required or common_hash(entries) != COMMON:
        raise ValueError(f"{model} ortak dosyaları farklı")
    return len(entries), total


def extract(z, stage):
    names = {pair[0]: model for model, pair in MODELS.items()}
    totals = dict.fromkeys(MODELS, 0)
    seen = set()
    for info in z.infolist():
        if not info.filename.startswith(BASE + "/"):
            continue
        key = info.filename[len(BASE) + 1:]
        if key not in names and not SHADER.fullmatch(key):
            continue  # Sabit izin listesi dışında hiçbir yol açılmaz.
        if (info.orig_filename != info.filename or key.casefold() in seen or
                stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)):
            raise ValueError(f"Güvensiz veya yinelenen ZIP kaydı: {key}")
        seen.add(key.casefold())
        for model in ([names[key]] if key in names else MODELS):
            totals[model] += info.file_size
            if totals[model] > LIMIT:
                raise ValueError("ZIP için 512 MiB kök sınırı aşıldı")
            path = stage / model / BASE / key
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, path.open("xb") as out:
                shutil.copyfileobj(src, out, 1 << 20)


def prepare(archive, parent, verify=False):
    parent = parent.resolve(strict=True)
    checkout = Path(__file__).resolve().parents[3]
    if not parent.is_dir() or parent.is_relative_to(checkout):
        raise ValueError("Depo dışında mevcut özel bir hedef dizin gerekli")
    with archive.open("rb") as src:
        if digest(src) != ARCHIVE:
            raise ValueError("Kurulum ZIP özeti eşleşmedi")
        if verify:
            return {m: check_tree(parent / m, m) for m in MODELS}
        for m in MODELS:
            if (parent / m).exists() or (parent / m).is_symlink():
                raise FileExistsError(parent / m)
        with TemporaryDirectory(dir=parent) as temp:
            stage = Path(temp)
            with ZipFile(src) as z:
                extract(z, stage)
            counts = {m: check_tree(stage / m, m) for m in MODELS}
            for m in MODELS:
                (stage / m).rename(parent / m)
            return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("--verify", action="store_true", help="Mevcut iki kökü yalnız denetle")
    args = parser.parse_args()
    check_models()
    counts = prepare(args.zip, args.parent, args.verify)
    print("ZIP", ARCHIVE, "ortak", COMMON)
    for m, (count, size) in counts.items():
        print(args.parent / m / BASE / MODELS[m][0], MODELS[m][1], count, size)


if __name__ == "__main__":
    main()
