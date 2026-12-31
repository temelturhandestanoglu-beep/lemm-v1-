"""Recreate reports from scene rows and check deliverable identity."""

import gzip
import json
from pathlib import Path
import struct
import subprocess

from tools.common import ROOT, WORK, BASE, digest, read, safe
from tools.evaluate import summarize, verify_lock, TARGET

EVIDENCE = ROOT / "evidence"


def check_weights(path):
    path = Path(path)
    info = read(path.with_suffix(".json"))
    if digest(path) != info["sha256"] or info["version"] != 1 or path.stat().st_size != 1280:
        raise ValueError("wrong weights or version")
    expected = [
        ["first.weight", [12, 9, 1, 1]],
        ["first.bias", [12]],
        ["mix.weight", [12, 12, 1, 1]],
        ["mix.bias", [12]],
        ["out.weight", [3, 12, 1, 1]],
        ["out.bias", [3]],
        ["blend", [1]],
    ]
    if (
        info["tensors"] != expected
        or info["normalization"] != "identity"
        or info["layout"] != "OIHW"
        or info["precision"] != "little endian f32"
        or info["input"] != "linear Rec709 full RGB [0,1]"
    ):
        raise ValueError("model metadata")
    h = struct.unpack("<4I", path.read_bytes()[:16])
    if h[:3] != (0x314D4E4C, 1, 316):
        raise ValueError("shape / architecture")
    return info["sha256"]


def scope():
    repo = ROOT.parents[1]
    if not (repo / ".git").exists():
        return {"repository": "standalone"}

    def cmd(*args):
        return subprocess.check_output(["git", *args], cwd=repo, text=True)

    if cmd("branch", "--show-current").strip() != "arastirma/lnr" or ROOT != repo / "arastirma/lnr":
        raise ValueError("unexpected checkout")
    cmd("merge-base", "--is-ancestor", BASE, "HEAD")
    paths = []
    for args in (
        ("diff", BASE, "HEAD", "--no-renames", "--raw"),
        ("diff", BASE, "--no-renames", "--raw"),
        ("diff", "--cached", BASE, "--no-renames", "--raw"),
    ):
        for line in cmd(*args).splitlines():
            attrs, path = line.split("\t")
            if (
                not path.startswith("arastirma/lnr/")
                or not attrs.startswith(":000000 100644 ")
                or not attrs.endswith(" A")
            ):
                raise ValueError("out of scope or unexpected mode " + line)
            paths.append(path)
    extra = cmd("ls-files", "--others", "--exclude-standard").splitlines()
    for p in extra:
        file = repo / p
        if not p.startswith("arastirma/lnr/") or file.is_symlink() or not file.is_file():
            raise ValueError(p)
    return dict(base=BASE, tip=cmd("rev-parse", "HEAD").strip(), added=len(set(paths)), extra=extra)


def verify():
    from data.scenes import verify as check_data

    for f in ROOT.rglob("*"):
        if WORK not in f.parents and f.is_symlink():
            raise ValueError(str(f))
    models = {k: check_weights(ROOT / f"model/{k}.lnm") for k in ("A1", "A2", "A4", "pilot", "random")}
    for stage in ("A1", "A2", "A4"):
        if read(EVIDENCE / f"{stage}.json")["fit"]["best"] != models[stage]:
            raise ValueError("run to model mismatch")
    data = {}
    for part in ("small", "full"):
        if (WORK / part).exists():
            data[part] = check_data(WORK / part)
    manifests = {}
    from data.scenes import recipes

    for p in (EVIDENCE / "manifests").glob("*.json"):
        rows = read(p)["scenes"]
        expected = list(recipes(p.stem, False))
        if len(expected) != len(rows) or any(
            any(row[k] != v for k, v in spec.items()) for row, spec in zip(rows, expected)
        ):
            raise ValueError("manifest mismatch")
        for row in rows:
            for key in ("seed", "camera", "asset", "sha256"):
                if (key, row[key]) in manifests:
                    raise ValueError("split overlap")
                manifests[key, row[key]] = p.stem
    locked = verify_lock(EVIDENCE / "exam-lock.json", ROOT / "model")
    for filename, sha in read(EVIDENCE / "checksums.json").items():
        if digest(ROOT / filename) != sha:
            raise ValueError("delivery changed " + filename)
    return dict(scope=scope(), weights=models, data=data, chosen=locked["selected"], files="OK")


def load_rows(folder):
    with gzip.open(folder / "rows.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def report(out):
    lines = ["# Eşleştirilmiş sonuçlar", "", TARGET + ".", ""]
    selected = read(EVIDENCE / "dev/choice.json")["selected"]
    for part, label in [("dev", "Geliştirme"), ("exam", "Kilitli sınav")]:
        folder = EVIDENCE / part
        if not (folder / "rows.json.gz").exists():
            lines.extend(["## " + label, "", "ÖLÇÜLMEDİ", ""])
            continue
        rows = load_rows(folder)
        r = summarize(rows, selected)
        metrics = [
            "mae",
            "ghost1",
            "reverse1",
            "ghost2",
            "reverse2",
            "flicker",
            "chroma",
            "texture",
            "hud_mae",
        ]
        lines.extend(
            [
                "## " + label,
                "",
                read(folder / "run.json")["id"],
                "",
                "|Yol|" + "|".join(metrics) + "|",
                "|---" + "|---:" * len(metrics) + "|",
            ]
        )
        for name, entry in r["stats"].items():
            fields = [("%.6f" % entry[k]["mean"]) if entry[k] else "—" for k in metrics]
            lines.append("|" + name + "|" + "|".join(fields) + "|")
        lines.extend(
            [
                "",
                f"Seçim {selected}. MAE en yüksek sahne " + r["stats"][selected]["mae"]["worst"] + ".",
                "",
            ]
        )
        for key, v in r["learning"].items():
            lines.append(
                f"* {key} karşısında {v['status']} · ortalama kazanç {v['effect']['mean']:.6f}, %95 aralık {v['effect'].get('ci')}"
            )
        lines.append("")
    lines.extend(
        [
            "Her ölçütte dolu maskeler kullanıldı. İki ailedeki sahnelerin bağımsızlığı sınırlı. Ham tablolarda paydalar var.",
            "Silver görünümü, RX 9070 XT, gerçek oyun, ekran gecikmesi ve fiziksel VRAM ÖLÇÜLMEDİ.",
        ]
    )
    target = safe(out / "report.md")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target
