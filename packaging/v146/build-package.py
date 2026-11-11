"""Assemble the verified 1.4.5 distribution and its FG1 core as package 1.4.6.

The core DLL is copied byte-for-byte. This is a distribution consolidation, not
a new graphics build. Known input manifests pin every inherited file.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess

BASE_MANIFEST_SHA = "231e6b4e00ec2b9ff3689900c8f7f037e7896a8f53896e8b1922aa89ef12bb43"
FG1_MANIFEST_SHA = "79609614159ef229b87a9b66119c791fa8e8311979b9f4c5cc85282bea0583f7"
FG1_FILE_MANIFEST_SHA = "0d9081a9e8069f5ead270388b93a394b982db21d187ba5fb93c5cb328fdcd861"
BASE_ZIP_SHA = "3a7d44fff41c23776023cc26cf97788a807bfdcedfaebb60d3c3c1119f3d055d"
FG1_ZIP_SHA = "1b923d2b3d0d4afe60204330b4155f6182dc08c38352e23fb05a341eee20e028"
BASE_CORE_SHA = "4b66cf4705effa0009911d25cd3e3ffb091af5f931075efb6b6126d05138a732"
FG1_CORE_SHA = "9610135e29c13b195ac05530c2cfe069b33186c62788176c8767f6f8ba6a6ea5"
FG1_CORE_BYTES = 34826240
FG1_BINARY_REVISION = "02afcfe4e90fbe18c76661a70fbbee15b9338954"
FG1_DELIVERY_REVISION = "c8b85b36b7cc690af442bc472b224a55110b0d34"
FG1_EXPORTS_SHA = "3367a7f83061140a7ecf1251eb173d7f37f3d3bac95f340b10c78236de597f98"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative_file(root, name):
    require(isinstance(name, str) and name and "\\" not in name, "Invalid manifest path")
    relative = PurePosixPath(name)
    require(not relative.is_absolute() and ".." not in relative.parts and ":" not in name,
            "Unsafe manifest path: " + name)
    path = root.joinpath(*relative.parts)
    require(path.is_file() and not path.is_symlink(), "Missing or linked input file: " + name)
    require(path.resolve().is_relative_to(root.resolve()), "Manifest path leaves input root")
    return path


def verify_input(root, manifest_sha, supplemental=None):
    manifest = relative_file(root, "installer/critical-files.txt")
    require(digest(manifest) == manifest_sha, "Input critical manifest does not match the pinned release")
    seen = set()
    for line in manifest.read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        require(len(parts) == 2 and re.fullmatch(r"[0-9a-f]{64}", parts[0]), "Malformed input manifest")
        expected, name = parts
        require(name not in seen, "Duplicate input path: " + name)
        require(digest(relative_file(root, name)) == expected, "Input file hash changed: " + name)
        seen.add(name)
    permitted = seen | {"installer/critical-files.txt"}
    if supplemental:
        for name, expected in supplemental.items():
            require(digest(relative_file(root, name)) == expected, "Supplemental input manifest changed")
            permitted.add(name)
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    require(actual == permitted, "Input tree contains unexpected or missing files")
    require(not any(path.is_symlink() for path in root.rglob("*")), "Input tree contains symbolic links")
    return {"critical_manifest_sha256": manifest_sha, "verified_files": len(actual),
            "verification": "Pinned manifest and every extracted file SHA-256 verified"}


def refresh_manifest(root):
    manifest = root / "installer/critical-files.txt"
    lines = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path != manifest:
            lines.append(digest(path) + "\t" + path.relative_to(root).as_posix() + "\n")
    manifest.write_text("".join(lines), encoding="utf-8")


def notes():
    return """# Lemmylevni 1.4.6 — birleşik ana paket

1.4.5 ana paket ve son FG1 yaması tek kurulumda birleştirildi. Manuel NR ton
kilidi, Pre-SR komut listesi kilit düzeltmesi ve FG1 ters derinlik/projeksiyon
düzeltmesi dahildir. Eski yamaları ayrıca çalıştırmanız gerekmez.

## Kurulum ve geri alma

Oyunu kapatın. ZIP'i oyun klasörünün dışında yeni bir klasöre tamamen çıkarın.
KUR.bat dosyasını açın, asıl oyun EXE'sini seçin ve **1 — Kur veya yükselt**
işlemini kullanın. Mevcut kurulumu önceden kaldırmanız gerekmez.

Mevcut ayarlar taşınır. Önceki tam kurucunun belgelenmiş profili Türkçe arayüz,
ASI yükleme, OptiScaler/plugins yolu ve XeFGFlipQueue=off değerlerini uygular.
x86 profili ayrıca upscaler bulunmayan oyunların Present yolunu açar. Bu, eski
oyunlarda FSR yükseltmenin çalıştığı anlamına gelmez. Model ağırlıkları pakette
yoktur; mevcut doğrulanmış model dosyaları kullanılır veya kurucu bunları ister.

Son işleme dönmek için **4 — Önceki sürüme dön** veya GERI-AL.bat kullanılır.
Daha sonra başka bir bileşen güncellendiğinde geri alma en son işleme uygulanır.

## Paket ve çekirdek sürümü

Dağıtım/kurucu sürümü **1.4.6**; içindeki korunmuş çekirdek **1.4.5-fg1**'dir.
DLL yeniden derlenmedi veya iç sürüm metni değiştirilmedi. Oyun içi sürüm/log
satırında 1.4.5 ve 02afcfe4e90f görülmesi bu nedenle beklenir. Çekirdek SHA-256:

`9610135e29c13b195ac05530c2cfe069b33186c62788176c8767f6f8ba6a6ea5`

FG1'in önceki derlemesinde toplam 274 birim linklendi; 3 birim yeniden derlendi,
271 birim doğrulanmış 1.4.5 derlemesinden kullanıldı. Bu paketleme sırasında
yeni Windows hedef derlemesi yapılmadı. Mochizuki, MFG Unlocker, XeFG, XeLL,
model araçları ve x86 köprü dosyaları 1.4.5 tam paketindeki baytlarıyla korundu.

## FSR durumu

FSR 4.1.2 SDK/runtime altyapısı korunur. Yükselticisi olmayan eski oyunlar için
gerçek sahne render boyutu, uygulanmış jitter, nesne hareketi ve HUD öncesi
görüntüyü taşıyan renderer adaptörü ile üretim dispatch bağlantısı henüz
tamamlanmadı. **Bu birleşik paket eski oyunlarda çalışan FSR 4.1.2 yükseltme
veya yeni FSR FG sunduğunu iddia etmez.** Manuel ton seçenekleri mevcut NR
seçimlerini kendiliğinden açmaz; istediğiniz NR görünümünde tonu seçip kilitleyin.

## Doğrulama

Bu paketin güncel kontrolleri TEST-SONUCLARI.json ve eşlik eden test raporunda
yer alır. Kanitlar/Tarihsel-1.4.5 ve Kanitlar/Tarihsel-FG1 önceki sonuçları
değiştirmeden saklar; bunlar yeni test yapılmış gibi sunulmaz. Fiziksel
Windows/RX 9070 XT/oyun/TV çalıştırması ve FPS/görüntü kalitesi onayı yoktur.
Phantom Blade açılış çökmesi ve evrensel oyun uyumluluğu çözülmüş sayılmaz.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "fg1", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--base-archive", type=Path)
    parser.add_argument("--fg1-archive", type=Path)
    args = parser.parse_args()
    base, patch, out = args.base.resolve(), args.fg1.resolve(), args.out.resolve()
    require(not out.exists(), "Use a new output directory; existing files are never overwritten")
    require(not out.is_relative_to(base) and not out.is_relative_to(patch), "Output must be outside both inputs")
    root = Path(__file__).resolve().parents[2]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "A concrete source commit is required")
    inputs = {"base_145": verify_input(base, BASE_MANIFEST_SHA),
              "fg1": verify_input(patch, FG1_MANIFEST_SHA, {"DOSYA-SHA256.json": FG1_FILE_MANIFEST_SHA})}
    for key, archive, expected in (("base_145", args.base_archive, BASE_ZIP_SHA),
                                   ("fg1", args.fg1_archive, FG1_ZIP_SHA)):
        inputs[key]["original_archive_expected_sha256"] = expected
        inputs[key]["original_archive_checked"] = archive is not None
        if archive is not None:
            require(archive.is_file() and digest(archive) == expected, "Input archive hash mismatch: " + key)
            inputs[key]["original_archive_verified_sha256"] = expected
    patch_info = read(patch / "patch.json")
    build = read(patch / "Kanitlar/build-result.json")
    scope = read(patch / "Kanitlar/DERLEME-KAPSAMI.json")
    require(digest(base / "opennr/OptiScaler.dll") == BASE_CORE_SHA, "Unexpected 1.4.5 core")
    require(digest(patch / "opennr/OptiScaler.dll") == FG1_CORE_SHA, "Unexpected FG1 core")
    require((patch / "opennr/OptiScaler.dll").stat().st_size == FG1_CORE_BYTES, "Unexpected FG1 byte length")
    require(patch_info["sha256"] == build["sha256"] == FG1_CORE_SHA, "Patch/build receipt mismatch")
    require(patch_info["binary_source_revision"] == build["source_revision"] == scope["binary_source"] == FG1_BINARY_REVISION,
            "FG1 binary source receipts disagree")
    require(patch_info["source_revision"] == FG1_DELIVERY_REVISION and patch_info["exports_sha256"] == FG1_EXPORTS_SHA,
            "Unexpected FG1 source or ABI identity")

    shutil.copytree(base, out)
    shutil.copy2(patch / "opennr/OptiScaler.dll", out / "opennr/OptiScaler.dll")
    historical = out / "Kanitlar"
    (historical / "Tarihsel-1.4.5").mkdir(parents=True)
    for name in ("BUILD-INFO.json", "TEST-SONUCLARI.json", "1.4.5-OKU.md"):
        shutil.copy2(base / name, historical / "Tarihsel-1.4.5" / name)
    shutil.copytree(patch / "Kanitlar", historical / "Tarihsel-FG1")
    shutil.copy2(patch / "patch.json", historical / "Tarihsel-FG1/patch.json")
    fg1_sources = out / "Gelistirme/FG1"
    fg1_sources.mkdir(parents=True)
    for name in ("03-XeFG-145-FG1.patch", "04-FG1-Paketleme.patch", "KAYNAK-OKU.md", "BO2-FSR-DURUMU.md", "XEFG-145-FG1.md"):
        shutil.copy2(patch / "Gelistirme" / name, fg1_sources / name)

    catalog = read(out / "installer/components.json")
    catalog["source_revision"] = revision
    core = next(component for component in catalog["components"] if component["id"] == "core")
    core["version"] = "1.4.5-fg1"
    host = next(file for file in core["files"] if file["path"] == "@host")
    require(host["sha256"] == BASE_CORE_SHA and host["exports_sha256"] == FG1_EXPORTS_SHA,
            "Baseline core catalog identity changed")
    host.update(sha256=FG1_CORE_SHA, bytes=FG1_CORE_BYTES)
    write(out / "installer/components.json", catalog)

    release = {"package_version": "1.4.6", "core_component_version": "1.4.5-fg1",
               "binary_source_revision": FG1_BINARY_REVISION, "fg1_delivery_revision": FG1_DELIVERY_REVISION,
               "binary_rebuilt_in_this_release": False, "binary_preserved_byte_for_byte": True,
               "manual_tone_merged": True, "nr_recycle_reentry_fix": True,
               "xefg_upscaler_projection_fix": True, "fsr_game_upscale_enabled": False,
               "new_fsr_fg": False, "windows_gpu_verified": False, "fps_gain_verified": False,
               "unchanged_components": [component["id"] for component in catalog["components"] if component["id"] != "core"],
               "inputs": inputs}
    for name in ("BUILD-INFO.json", "installer/h024/payload.json"):
        info = read(out / name)
        for key in ("effective_source_identity", "verification_revisions"):
            if key in info:
                info["baseline_145_" + key] = info.pop(key)
        info.update(product="Lemmylevni 1.4.6", product_version="1.4.6", source_revision=revision,
                    binary_source_revision=FG1_BINARY_REVISION, host_sha256=FG1_CORE_SHA,
                    optiscaler_build=build, windows_gpu_verified=False, fps_gain_verified=False)
        info["effective_source_identity"] = {
            "delivery_source_revision": revision, "binary_source_revision": FG1_BINARY_REVISION,
            "binary_rebuilt": False, "binary_sha256": FG1_CORE_SHA,
            "method": "Verified 1.4.5-FG1 DLL copied byte-for-byte; package version is separate from core build version.",
            "packaging_script_sha256": digest(Path(__file__))}
        info["verification_revisions"] = {"binary_build": FG1_BINARY_REVISION, "assembled_source": revision,
                                          "note": "Inherited build evidence remains under Kanitlar/Tarihsel-FG1; new package validation is separate."}
        info["release_146"] = release
        info["release_validation"] = {"version": "1.4.6", "status": "pending", "windows_executed": False,
                                       "gpu_executed": False, "details": "TEST-SONUCLARI.json; 1.4.6-OKU.md"}
        write(out / name, info)

    runtime_map = out / "installer/runtime-files.txt"
    runtime_map.write_text(runtime_map.read_text(encoding="utf-8-sig").replace("# Lemmylevni 1.4.5 ", "# Lemmylevni 1.4.6 ", 1), encoding="utf-8")
    translations = read(out / "installer/tr-TR.json")
    write(out / "installer/tr-TR.json", {key: value.replace("Lemmylevni 1.4.5", "Lemmylevni 1.4.6") if isinstance(value, str) else value
                                        for key, value in translations.items()})
    diagnostics = out / "installer/h024/diagnostics.ps1"
    diagnostics.write_text(diagnostics.read_text(encoding="utf-8-sig").replace("version='1.4.5'", "version='1.4.6'"), encoding="utf-8-sig")
    usage = out / "KULLANIM.md"
    text = usage.read_text(encoding="utf-8-sig").replace("# Lemmylevni 1.4.5 kullanım kılavuzu", "# Lemmylevni 1.4.6 kullanım kılavuzu")
    text = text.replace("1.4.5 değişiklikleri ve doğrulama sınırı: 1.4.5-OKU.md.", "1.4.6 değişiklikleri ve doğrulama sınırı: 1.4.6-OKU.md. Paket 1.4.6, korunmuş çekirdek 1.4.5-fg1.")
    usage.write_text(text, encoding="utf-8")
    for name in ("OKU-BENI.md", "1.4.6-OKU.md"):
        (out / name).write_text(notes(), encoding="utf-8")
    write(out / "TEST-SONUCLARI.json", {"version": "1.4.6", "status": "pending", "passed": None,
          "binary_source_revision": FG1_BINARY_REVISION, "windows_executed": False, "gpu_executed": False,
          "game_executed": False, "note": "Assembly completed. New release verification must be recorded separately; historical tests were not rerun by this builder."})
    write(out / "Gelistirme/1.4.6-BIRLESTIRME-KAYDI.json", {"source_revision": revision,
          "packaging_script_sha256": digest(Path(__file__)), "release": release,
          "test_status": "pending", "fresh_binary_compilation": False})
    refresh_manifest(out)
    print(json.dumps({"package": str(out), "package_version": "1.4.6", "core_version": "1.4.5-fg1",
                      "core_sha256": FG1_CORE_SHA, "source_revision": revision,
                      "critical_manifest_sha256": digest(out / "installer/critical-files.txt"),
                      "validation": "pending"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
