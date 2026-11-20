#!/usr/bin/env python3
"""Prepare only verified UTF-8 source and evidence for the private checkpoint tree."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = ROOT / "lemmylevni-profile-optimized"
VALIDATION = ROOT / "profile-optimized-validation"
REVIEWS = REPO / ".superpowers/sdd/profile-optimized-20261120"
PROFILE_AUDIT = HERE.parent / "profile-optimized-followup"
PREVIOUS = HERE.parent / "optimized-checkpoint"
RECOVERY_TOOLS = HERE.parent / "checkpoint-recovery"
PREVIOUS_REVIEWS = ROOT / "lemmylevni-optimized-alias/.superpowers/sdd/optimized-alias-20261120"
REPOSITORY = "temelturhandestanoglu-beep/lemm-v1-"
PARENT_COMMIT = "1d9b227c7b579f9a74e404b23b7e47baac17bb8a"
BASE_TREE = "50f71e49df15908f1171a70f9abb432be53af9ba"
PREFIX = "checkpoints/2026-11-20-profile-optimized"
PREVIOUS_SOURCE = "7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c"
PREVIOUS_SOURCE_TREE = "4b461b7fdaf33e1ca570855036d7604fad0df491"
PRODUCTION_BASE = "1005060dda55b2422bcc6be60dca8e52fd9b04e8"
BUILD_ROLES = ("core", "nr-runtime", "host", "dxgi", "d3d9", "opengl32")
ROLES = ("cpu", *BUILD_ROLES, "internal-package", "installer-matrix")
INSTALLER_GROUPS = ("d3d9", "dxgi", "native64", "opengl")

CREDENTIAL_PATTERNS = {
    "provider token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{25,}|xox[baprs]-[A-Za-z0-9-]{15,}|ntn_[A-Za-z0-9]{24,}|AIza[A-Za-z0-9_-]{35}|(?:AKIA|ASIA)[A-Z0-9]{16}|eyJ[A-Za-z0-9_-]{12,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b",
    "private key": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",
    "authorization": r"(?im)\bauthorization\s*[\"']?\s*:\s*[\"']?(?:bearer|basic)\s+[A-Za-z0-9+/_=-]{12,}",
    "credential assignment": r"""(?im)\b(?:access[_-]?token|api[_-]?key|client[_-]?secret|password|sharedaccesssignature|(?:aws|azure|github|openai)[_-]?[a-z0-9_-]*[_-](?:key|token|secret))\s*["']?\s*[:=]\s*["']?[A-Za-z0-9+/_=-]{20,}""",
    "credential URL": r"(?i)https?://[^\s/@]+:[^\s/@]+@|[?&](?:sig|token|access_token|x-amz-signature)=[A-Za-z0-9%+/_=-]{12,}",
}
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def json_bytes(value, indent=2):
    return (json.dumps(value, ensure_ascii=False, indent=indent) + "\n").encode("utf-8")


def workspace_bytes(path):
    require(path.is_absolute() and path.is_relative_to(ROOT), f"Outside workspace: {path}")
    require(path.resolve() == path and path.is_file(), f"Missing input or symlink: {path.relative_to(ROOT)}")
    return path.read_bytes()


def inspect_text(label, raw):
    content = raw.decode("utf-8")
    require(not CONTROLS.search(content), f"Non-text control byte: {label}")
    for label_type, regex in CREDENTIAL_PATTERNS.items():
        require(not re.search(regex, content), f"Credential pattern ({label_type}): {label}")
    return content


def git(repo, *args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.check_output(["git", "-C", str(repo), *args], env=env)


def check_source(repo, revision, tree):
    require(git(repo, "rev-parse", "HEAD").decode().strip() == revision, f"Revision mismatch: {repo.name}")
    require(git(repo, "rev-parse", "HEAD^{tree}").decode().strip() == tree, f"Tree mismatch: {repo.name}")
    require(not git(repo, "status", "--porcelain=v1", "--untracked-files=all"), f"Dirty tree: {repo.name}")


def safe_name(name, extension):
    require(re.fullmatch(r"[A-Za-z0-9_-]+" + re.escape(extension), name), f"Invalid evidence basename: {name}")
    return name


def check_ref(ref, path, raw):
    require(
        ref == {"path": path.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": sha256(raw)},
        f"Evidence identity mismatch: {path.relative_to(ROOT)}",
    )


def recovery_readme(frozen, checkpoint_hash, validation):
    cp = frozen["source_revision"]
    tree = frozen["source_tree"]
    digest = frozen["source_manifest_sha256"]
    count = frozen["source_files"]
    cases = validation["model_selection"]["installer_function_cases"]
    host_cases = validation["verified_regression_closures"][0]["full_cpu_regression_suite"]["host_passed"]
    return f"""# Lemmylevni 2.0 profil tercihi devam kaydı

Tam üretim kaynağı `{cp}`, tree `{tree}`, {count} takipli dosya. Kanonik kaynak manifesti SHA-256 `{digest}`. Bu klasör özel geliştirme devamı için kaynak ve kanıt tutar.

## Düzeltme ve kanıt sınırı

Normal profil kaydet/yükle/geri al zinciri `Optimized` tercihini artık taşır. Eski profilde bu anahtar bulunmuyorsa mevcut tercih devralınır; açık false değeri uygulanır. Model adı standartlaştırılırken tercih ayrıca yazılır. Saklanan tercih, o anda çalışan modelden ayrı korunur. Mevcut varsayılan dosyalar ve özel Daniel host/model dosyaları değiştirilmez.

`historical-red/profile-optimized/` içindeki önceki `{PREVIOUS_SOURCE}` probu derleme çıkışı 0 ve regresyon çıkışı 17 ile tercihin kaybını göstermişti. `regression-closure/probe-green/` altında **aynı prob kaynağı**, bu yeni kaynağın üretim başlıklarıyla derlenip çıkış 0 verdi. Probun değişmediği, bağımlılıkları ve günlükleri SHA-256 ile bağlıdır. Bağımsız inceleme ve yeni dondurulmuş kaynağın tam CPU testleri de `VALIDATION.json` içindeki sınırlı kapatma kaydına bağlıdır. Bu sonuç yalnız sınanan profil tercihi hatasının kapanmasıdır; bütün ürün özelliklerinin kabulü değildir.

Bu kayıt hazırlanırken iki ayrı çalışma açıktır: DLL ve veri klasörlerinin ayrıldığı `_storage_` yerleşiminde menü/runtime köklerinin eşitlenmesi ve Vulkan FFX sürüm sorgusuna canlı cihaz bağlamının verilmesi. Bu kaynak bu iki düzeltmeyi içermez. Koşullu dosya yolu ayrışması kontrollü CPU probunda gösterilmiştir; belirli bir oyunda veya fiziksel GPU'da hata yaşandığı iddiası değildir.

## Geri yükleme

[Mevcut bağımsız kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) `Lemmylevni-2.0.0-Tam-Kaynak.zip` SHA-256 `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`. Arşivdeki `restore.py --out YENI_KAYNAK_DIZINI` ile bağımsız bundle'dan taban `{PRODUCTION_BASE}` geri kurulur. Yeni boş hedef kullanın. Ardından bu klasörde:

```bash
python3 -B replay-checkpoint.py \\
  --repo YENI_KAYNAK_DIZINI \\
  --checkpoint source-checkpoint.json \\
  --sha256 {checkpoint_hash} \\
  --commit {cp} \\
  --tree {tree} \\
  --record YENI_GERI_KURMA_RAPORU.json
```

Beş yama özgün Git commit zincirini geri kurar. `REPLAY-RESULT.json` ve `REPLAY-SOURCE-IDENTITY.json` sonucu, her takipli dosyayı ve aynı kaynak özetini doğrular. Bu klasörü barındıran GitHub commit'i üretim kaynak kimliğinden ayrı kaydedilir.

## Doğrulama kapsamı

`VALIDATION.json` bu revizyonda yürütülen 11 CPU iş akışı adımını, {cases} kurucu fonksiyon vakasını, altı temiz çapraz derlemeyi ve 82 gerçek PowerShell komutunun çalıştırıldığı kurulum matrisini bağlar. Matrisin 34 kaydında 30 uygulanabilir vaka geçti, dört vaka uygulanamaz olarak kaydedildi. Tam CPU koşusunun host bölümünde {host_cases} vaka geçti. Model ve çıkarıcı/dönüştürücü sınırlarında denetimli girdiler kullanıldı. `prior-native/` altındaki 13 Windows/WARP vakası önceki `59b2160` kaynak revizyonunda yürütüldü. İlgili beş üretim dosyasının baytları bu kaynakla eşleşiyor.

Doğal tam ürün başlangıcı, gerçek vendor host ve ağırlıklar, Windows/oyun/GPU yürütümü, görüntülenen üretilmiş kare, kalite ve performans ayrı kabul koşullarıdır. Bu devam kaydı ürün arşivi, model ağırlığı ve özel host içermez. Kararlı sürüm kabulü verilmemiştir.
""".encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    revision = args.revision
    output = HERE / "upload"
    require(re.fullmatch(r"[0-9a-f]{40}", revision) and revision != PREVIOUS_SOURCE, "Pin the full new source revision.")
    require(not output.exists() and not output.is_symlink(), "Upload output already exists.")

    files = {}
    manifest_rows = []

    def add(name, path=None, raw=None):
        require(
            re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", name)
            and not {".", "..", ".git", ".github"}.intersection(name.split("/"))
            and Path(name).suffix in (".json", ".md", ".py", ".log", ".sh", ".cpp", ".txt"),
            f"Invalid checkpoint destination: {name}",
        )
        require(name not in files, f"Duplicate checkpoint destination: {name}")
        raw = workspace_bytes(path) if path is not None else raw
        require(raw is not None, f"Missing content: {name}")
        files[name] = inspect_text(name, raw)
        origin = path.relative_to(ROOT).as_posix() if path is not None else "generated by build-upload.py"
        manifest_rows.append(dict(path=name, source=origin, bytes=len(raw), sha256=sha256(raw), git_blob=git_blob(raw)))
        return raw

    def add_json(name, path):
        raw = add(name, path)
        return json.loads(raw), raw

    def evidence(relative, ref=None):
        path = VALIDATION / relative
        raw = add("evidence/profile-optimized-validation/" + relative, path)
        if ref is not None:
            check_ref(ref, path, raw)
        return raw

    frozen, frozen_raw = add_json("SOURCE-IDENTITY.json", VALIDATION / "SOURCE-IDENTITY.json")
    validation, validation_raw = add_json("VALIDATION.json", VALIDATION / "VALIDATION.json")
    tree = frozen["source_tree"]
    count = frozen["source_files"]
    digest = frozen["source_manifest_sha256"]
    require(frozen["source_revision"] == revision and frozen["source_clean"] is True, "Frozen source identity mismatch.")
    require(validation["available_source_gates_passed"] is True and validation["source_clean"] is True, "Source gates are not sealed.")
    for key in ("source_revision", "source_tree", "source_files", "source_manifest_sha256"):
        require(validation[key] == frozen[key], f"Validation identity mismatch: {key}")
    require(all(value is False for value in validation["limits"].values()), "Validation scope changed.")
    check_ref(validation["frozen_source"], VALIDATION / "SOURCE-IDENTITY.json", frozen_raw)
    check_source(REPO, revision, tree)

    checkpoint, raw = add_json("source-checkpoint.json", HERE / "source-checkpoint.json")
    checkpoint_hash = sha256(raw)
    replay, _ = add_json("REPLAY-RESULT.json", HERE / "REPLAY-RESULT.json")
    prior_checkpoint = json.loads(workspace_bytes(PREVIOUS / "source-checkpoint.json"))
    steps = checkpoint["steps"]
    require(checkpoint["base"] == prior_checkpoint["base"], "Source checkpoint baseline mismatch.")
    require(len(steps) == 5 and steps[:-1] == prior_checkpoint["steps"] and steps[-1]["parent"] == PREVIOUS_SOURCE, "Five-commit checkpoint lineage mismatch.")
    require(checkpoint["target"] == dict(commit=revision, tree=tree, file_count=count), "Checkpoint target mismatch.")
    require(checkpoint["evidence"] == dict(file="SOURCE-IDENTITY.json", sha256=sha256(frozen_raw), report=frozen), "Checkpoint frozen identity mismatch.")
    for step in steps:
        patch = step["patch"].encode("utf-8")
        require(sha256(patch) == step["patch_sha256"], "Source patch hash mismatch.")
        require(b"GIT binary patch" not in patch and b"Binary files " not in patch, "Binary source patch.")
        inspect_text(step["commit"] + " patch", patch)
        inspect_text(step["commit"] + " raw commit", step["raw_commit"].encode("utf-8"))
    require(replay["source_revision"] == revision and replay["source_tree"] == tree and replay["source_files"] == count and replay["checkpoint_sha256"] == checkpoint_hash, "Replay target identity mismatch.")
    require(replay["steps"] == [{key: step[key] for key in ("commit", "tree")} for step in steps], "Replay commit chain mismatch.")
    require(all(replay[key] is True for key in ("passed", "standalone_baseline_restored", "exact_commit_graph_recovered", "fsck_passed", "source_clean")) and replay["tests_reexecuted"] is False, "Clean baseline replay is incomplete.")
    replay_repo = Path(replay["repository"])
    require(replay_repo.is_absolute() and replay_repo.is_relative_to(ROOT) and replay_repo.resolve() == replay_repo and replay_repo != REPO, "Replay repository must be a separate workspace checkout.")
    check_source(replay_repo, revision, tree)
    identity = runpy.run_path(str(REPO / "packaging/h025/rebuild/source_identity.py"))
    replay_snapshot = identity["source_snapshot"](replay_repo)
    require(replay_snapshot["revision"] == revision and len(replay_snapshot["files"]) == count and identity["snapshot_digest"](replay_snapshot) == digest, "Replay source bytes differ from tested source.")
    add("REPLAY-SOURCE-IDENTITY.json", raw=json_bytes(dict(passed=True, source_revision=revision, source_tree=tree,
        source_manifest_sha256=digest, source_files=count, every_tracked_worktree_byte_matches_commit=True,
        matches_tested_build_source=True)))
    add("README.md", raw=recovery_readme(frozen, checkpoint_hash, validation))
    add("replay-checkpoint.py", RECOVERY_TOOLS / "replay-checkpoint.py")
    add("checkpoint-tools/build-upload.py", Path(__file__).resolve())
    add("checkpoint-tools/PREPARE.md", HERE / "PREPARE.md")

    tools = {
        name: VALIDATION / "delivery-tools" / name
        for name in ("run-new-source-gates.py", "run-installer-matrix.py", "record-validation.py")
    }
    tools["run-build-controller.py"] = ROOT / "release20-evidence/delivery-tools/run-build-controller.py"
    tool_raw = {name: add("gate-tools/" + name, path) for name, path in tools.items()}
    check_ref(validation["recorder"], tools["record-validation.py"], tool_raw["record-validation.py"])

    gates = json.loads(evidence("GATE-RUN.json", validation["gates"]))
    require(gates["passed"] is True and gates["final_source_clean"] is True and gates["source_revision"] == gates["final_source_revision"] == revision and gates["source_tree"] == tree, "Gate run identity or status mismatch.")
    require(gates["source_identity_sha256"] == sha256(frozen_raw) and gates["source_manifest_sha256"] == digest and gates["runner_sha256"] == sha256(tool_raw["run-new-source-gates.py"]), "Gate runner identity mismatch.")
    require(len(gates["records"]) == len(ROLES) and {item["role"] for item in gates["records"]} == set(ROLES), "Nine distinct gate records are required.")
    for item in gates["records"]:
        role = item["role"]
        path = f"controllers/{role}.json"
        require(item["exit_code"] == 0 and item["status"] == "passed" and item["controller"] == (VALIDATION / path).relative_to(ROOT).as_posix(), f"Gate controller reference mismatch: {role}")
        controller = json.loads(evidence(path))
        require(controller["target"] == role and controller["source_revision"] == revision and controller["source_tree"] == tree and controller["status"] == "passed" and controller["exit_code"] == 0, f"Gate controller not passed: {role}")
        require(controller["controller_sha256"] == sha256(tool_raw["run-build-controller.py"]), f"Gate controller code mismatch: {role}")

    cpu = json.loads(evidence("cpu/results.json", validation["cpu"]["report"]))
    require(cpu["passed"] is True and cpu["source_commit"] == revision and cpu["source_unchanged"] is True and cpu["source_manifest_sha256"] == cpu["source_manifest_sha256_after"] == digest, "CPU source identity or status mismatch.")
    require(len(cpu["steps"]) == validation["cpu"]["workflow_steps"] == 11, "Eleven actual CPU steps are required.")
    for index, step in enumerate(cpu["steps"], start=1):
        require(step["exit"] == 0, f"CPU step did not pass: {index}")
        for kind, suffix in (("script", "sh"), ("log", "log")):
            name = f"{index:02}.{suffix}"
            require(step[kind] == name, f"CPU evidence path mismatch: {name}")
            require(sha256(evidence(f"cpu/{name}")) == step[f"{kind}_sha256"], f"CPU SHA-256 mismatch: {name}")

    selection = validation["model_selection"]
    model_report = json.loads(evidence("cpu/runner-temp/model-selection/results.json", selection["report"]))
    cpp_path = "cpu/runner-temp/release20/mochi-models/"
    cpp_report = json.loads(evidence(cpp_path + "results.json", selection["cpp_report"]))
    aliases = json.loads(evidence("cpu/runner-temp/model-aliases/results.json"))
    require(selection["passed"] is True and selection["actual_vendor_model_tools_executed"] is False and model_report["passed"] is True and len(model_report["cases"]) == selection["installer_function_cases"] == 79, "Final model selection report does not match validation.")
    require(cpp_report["passed"] is True and aliases["passed"] is True, "Final CPU alias evidence did not pass.")
    for item in cpp_report["results"]:
        name = item["name"]
        require(name in {"host", "assets", "menu"}, "Unexpected C++ harness role.")
        evidence(cpp_path + name + "-run.log")

    builds = validation["builds"]
    require(len(builds) == len(BUILD_ROLES) and {item["role"] for item in builds} == set(BUILD_ROLES), "Six distinct build records are required.")
    for item in builds:
        path = f'{item["role"]}/build-result.json'
        report = json.loads(evidence(path, item["report"]))
        require(report["passed"] is True and report["source_revision"] == revision and report["source_unchanged"] is True and report["source_matches_revision"] is True, f"Build source identity or status mismatch: {path}")
        require(report["sha256"] == item["sha256"] and report["bytes"] == item["bytes"], f"Build output identity mismatch: {path}")

    installer = json.loads(evidence("installer/results.json", validation["installer"]["report"]))
    require(installer["passed"] is True and installer["source_revision"] == revision and installer["powershell_executed"] is True and installer["package_seal_unchanged"] is True and installer["windows_executed"] is False, "Installer source identity, scope, or status mismatch.")
    require(installer["runner_sha256"] == sha256(tool_raw["run-installer-matrix.py"]), "Installer runner identity mismatch.")
    cases = installer["cases"]
    require(len(cases) == len({case["name"] for case in cases}) == validation["installer"]["records"] == 34, "Thirty-four installer records are required.")
    not_applicable = [case["name"] for case in cases if case.get("applicable") is False]
    require(all(case["passed"] is True for case in cases) and len(not_applicable) == 4
        and sorted(not_applicable) == sorted(validation["installer"]["not_applicable"])
        and len(cases) - len(not_applicable) == validation["installer"]["applicable_passes"] == 30,
        "Installer matrix must contain thirty applicable passes and four N/A records.")
    require(len(installer["groups"]) == len(INSTALLER_GROUPS) and {item["name"] for item in installer["groups"]} == set(INSTALLER_GROUPS), "Four distinct installer groups are required.")
    commands, group_cases = [], []
    for group in installer["groups"]:
        name = group["name"]
        report = json.loads(evidence(f"installer/{name}/results.json"))
        require(group["exit_code"] == 0 and report["passed"] is True and report["source_revision"] == revision and report["input_immutable"] is True and report["fixture_payload"] is False, f"Installer group status mismatch: {name}")
        group_cases.extend(report["cases"])
        for command in report["commands"]:
            commands.append(dict(group=name, **command))
            evidence(f'installer/{name}/{safe_name(command["log"], ".log")}')
    require(len(commands) == validation["installer"]["actual_powershell_commands"] == 82, "Eighty-two actual PowerShell logs are required.")
    require(sorted(group_cases, key=lambda row: row["name"]) == sorted(cases, key=lambda row: row["name"]), "Installer case list does not match group reports.")
    ordered = lambda row: (row["group"], row["log"])
    require(sorted(commands, key=ordered) == sorted(installer["commands"], key=ordered), "Installer command list does not match group reports.")

    native_root = ROOT / "post20-validation/windows/run5"
    native_review, native_review_raw = add_json("prior-native/native59-review.json", ROOT / "native-clear-validation/FINAL-NATIVE-REVIEW.json")
    native_manifest, native_manifest_raw = add_json("prior-native/native59-source-manifest.json",
        ROOT / "post20-review/native20-pending/ci/post20-native/source-manifest.json")
    native_results, native_results_raw = add_json("prior-native/native59-results.json", native_root / "results.json")
    native_validation = validation["retained_native_evidence"]
    require(sha256(native_review_raw) == "903360a94c4ac4cd947c0102a82504e5883cbe1e7a45d35df9e35cec02c8183e", "Prior native review hash mismatch.")
    require(sha256(native_manifest_raw) == native_review["evidence"]["source_manifest_sha256"] and sha256(native_results_raw) == native_review["evidence"]["results_json_sha256"], "Prior native report hashes mismatch.")
    require(native_validation["production_source_revision"] == native_review["production_commit"] == native_manifest["source_commit"] == native_results["source_commit"] == "59b2160d596caa6050e85a92b13043108a278688", "Prior native source identity mismatch.")
    require(native_validation["rerun_for_this_revision"] is False and native_validation["source_subset_only"] is True and native_results["pass"] is True and len(native_results["cases"]) == native_validation["passed"] == 13, "Prior native evidence scope mismatch.")
    check_ref(native_validation["report"], native_root / "results.json", native_results_raw)
    native_files = native_validation["unchanged_production_files"]
    require(len(native_files) == len(native_manifest["source_files"]) == 5, "Prior native source selection mismatch.")
    for validated, historical in zip(native_files, native_manifest["source_files"]):
        name = validated["path"]
        require(name == historical["source_path"] and validated["selection"] == historical["selection"], f"Prior native source path mismatch: {name}")
        require(replay_snapshot["files"][name] == validated["sha256"] == historical["source_sha256"], f"Prior native source bytes changed: {name}")

    review_identity, review_identity_raw = add_json("reviews/independent-review-identity.json", REVIEWS / "independent-review-identity.json")
    review_report_raw = add("reviews/independent-review.md", REVIEWS / "independent-review.md")
    require(review_identity["source_base_revision"] == PREVIOUS_SOURCE and review_identity["findings"] == []
        and review_identity["approved"] is True and isinstance(review_identity["reviewer"], str)
        and review_identity["reviewer"].strip() and review_identity["reviewer"] != "/root/model_selection_cpp",
        "Independent review scope or approval mismatch.")
    changed_paths = set(git(REPO, "diff", "--name-only", PREVIOUS_SOURCE, revision).decode().splitlines())
    changed_code_paths = {name for name in changed_paths if not name.startswith("docs/")}
    profile_headers = {"OptiScaler/dlssnr/backend/LemmylevniControls.h",
        "OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h",
        "OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h"}
    require(profile_headers.issubset(changed_code_paths) and changed_code_paths.issubset(review_identity["sources"]),
        "Independent review does not cover all changed code and tests.")
    for name, expected in review_identity["sources"].items():
        require(sha256(workspace_bytes(REPO / name)) == expected == replay_snapshot["files"][name],
            f"Independently reviewed source bytes changed: {name}")
    implementation, _ = add_json("reviews/implementation-files.json", REVIEWS / "implementation-files.json")
    add("reviews/implementation-report.md", REVIEWS / "implementation-report.md")
    require(implementation["source_base_revision"] == PREVIOUS_SOURCE
        and changed_code_paths.issubset(implementation["sources"]), "Implementation source selection mismatch.")
    for name, expected in implementation["sources"].items():
        require(sha256(workspace_bytes(REPO / name)) == expected == replay_snapshot["files"][name],
            f"Implementation source bytes changed: {name}")
    focused, _ = add_json("reviews/focused/host-green/results.json", REVIEWS / "host-green/results.json")
    require(focused["passed"] is True and focused["imgui_compile_exit"] == 0
        and len(focused["results"]) == 2 and {item["name"] for item in focused["results"]} == {"host", "assets"}
        and all(item["compile_exit"] == item["run_exit"] == 0 for item in focused["results"]),
        "Focused current host/assets results did not pass.")
    require(profile_headers.issubset(focused["sources"]), "Focused report omits changed profile headers.")
    for name, expected in focused["sources"].items():
        require(sha256(workspace_bytes(REPO / name)) == expected == replay_snapshot["files"][name],
            f"Focused report source bytes changed: {name}")
    for name in ("host-run.log", "assets-run.log"):
        add("reviews/focused/host-green/" + name, REVIEWS / "host-green" / name)
    reset_dir = REVIEWS / "reset-differential"
    reset_names = ("reset-probe.cpp", "prior7-run.log", "patch-before-reset-fix-run.log", "final-run.log")
    if reset_dir.exists() or reset_dir.is_symlink():
        for name in reset_names:
            add("reviews/reset-differential/" + name, reset_dir / name)
        for name, expected in (("prior7-exit.txt", 0), ("patch-before-reset-fix-exit.txt", 17), ("final-exit.txt", 0)):
            raw_exit = add("reviews/reset-differential/" + name, reset_dir / name)
            require(raw_exit.decode("utf-8").strip() == str(expected), f"Reset differential exit mismatch: {name}")

    # Historical RED hashes are bound to historical Git objects, not to new headers.
    profile_manifest, profile_manifest_raw = add_json("historical-red/profile-optimized/MANIFEST.json", PROFILE_AUDIT / "MANIFEST.json")
    profile_names = {"AUDIT.md", "RESULT.json", "reproduce.py", "profile-roundtrip-probe.cpp", "compile.log", "run.log"}
    require(set(profile_manifest["artifacts"]) == profile_names, "Historical profile artifact selection mismatch.")
    require(profile_manifest["source_revision"] == PREVIOUS_SOURCE and profile_manifest["source_tree"] == PREVIOUS_SOURCE_TREE,
        "Historical profile manifest source identity mismatch.")
    require(git(REPO, "rev-parse", PREVIOUS_SOURCE + "^{tree}").decode().strip() == PREVIOUS_SOURCE_TREE,
        "Historical profile Git tree mismatch.")
    require(profile_manifest["source_clean_after_audit"] is True and profile_manifest["implementations_changed"] is False
        and profile_manifest["result"] == "reproduced_current_regression_no_fix"
        and profile_manifest["probe_compilations"] == profile_manifest["probe_runs"] == 1,
        "Historical profile audit scope mismatch.")
    profile_raw = {}
    for name in sorted(profile_names):
        profile_raw[name] = add("historical-red/profile-optimized/" + name, PROFILE_AUDIT / name)
        require(sha256(profile_raw[name]) == profile_manifest["artifacts"][name], f"Historical profile artifact hash mismatch: {name}")
    profile = json.loads(profile_raw["RESULT.json"])
    require(profile["source_revision"] == PREVIOUS_SOURCE and profile["source_tree"] == PREVIOUS_SOURCE_TREE
        and profile["source_unchanged"] is True and profile["reproduced"] is True,
        "Historical profile report identity or status mismatch.")
    require(profile["compile_exit"] == 0 and profile["run_exit"] == profile["expected_regression_exit"] == 17
        and profile["expected_fixed_contract_exit"] == 0, "Historical profile is not the expected RED result.")
    require(profile["generated_source_sha256"] == sha256(profile_raw["profile-roundtrip-probe.cpp"])
        and profile["compile_log_sha256"] == sha256(profile_raw["compile.log"])
        and profile["run_log_sha256"] == sha256(profile_raw["run.log"]), "Historical profile report artifact hashes mismatch.")
    observed = profile["observed"]
    require(json.loads(profile_raw["run.log"]) == observed, "Historical profile observations differ from raw run log.")
    require(all(observed[key] is True for key in ("saved", "parsed", "applied", "restored", "before_optimized"))
        and all(observed[key] is False for key in ("capture_has_optimized_key", "profile_has_optimized_key", "after_optimized", "after_undo_optimized"))
        and observed["before_caller_network"] == 3 and observed["after_caller_network"] == observed["after_undo_caller_network"] == 0,
        "Historical profile observed contract mismatch.")
    profile_sources = profile["production_sources_sha256"]
    audited_sources = profile_manifest["additional_audited_sources"]
    require(len(profile_sources) == 30 and len(audited_sources) == 2, "Historical profile source selection mismatch.")
    historical_sources = {**profile_sources, **audited_sources}
    for name, expected in historical_sources.items():
        require(sha256(git(REPO, "show", PREVIOUS_SOURCE + ":" + name)) == expected,
            f"Historical profile source bytes mismatch: {name}")
    historical_fixture_raw = add("historical-red/profile-optimized/original-fixture-results.json", PREVIOUS_REVIEWS / "cpp-final-green/results.json")
    require(profile["generator_sha256"] == profile_sources["tests/test_mochizuki_model_alias20.py"]
        and profile["bound_fixture_report_sha256"] == sha256(historical_fixture_raw),
        "Historical profile fixture identity mismatch.")

    probe_dir = REVIEWS / "probe-green"
    probe, probe_raw = add_json("regression-closure/probe-green/result.json", probe_dir / "result.json")
    probe_compile_raw = add("regression-closure/probe-green/compile.log", probe_dir / "compile.log")
    probe_run_raw = add("regression-closure/probe-green/run.log", probe_dir / "run.log")
    require(probe["source_base_revision"] == probe["prior_revision"] == PREVIOUS_SOURCE
        and probe["source_revision_at_test"] in (revision, "uncommitted worktree on source_base_revision")
        and probe["red_exit"] == 17 and probe["compile_exit"] == probe["run_exit"] == 0,
        "Current unchanged probe identity or status mismatch.")
    require(probe["unchanged_probe_sha256"] == profile["generated_source_sha256"]
        and probe["compile_log_sha256"] == sha256(probe_compile_raw) and probe["run_log_sha256"] == sha256(probe_run_raw),
        "Current unchanged probe artifact hashes mismatch.")
    require(str(PROFILE_AUDIT / "profile-roundtrip-probe.cpp") in probe["compile_command"]
        and "-I" + str(REPO) in probe["compile_command"], "Current probe compilation source mismatch.")
    required_sources = {name for name in historical_sources if name.startswith(("OptiScaler/", "third_party/"))}
    require(required_sources.issubset(probe["sources"]) and profile_headers.issubset(probe["probe_compile_dependencies"]),
        "Current probe production source selection mismatch.")
    for name, expected in probe["sources"].items():
        require(sha256(workspace_bytes(REPO / name)) == expected == replay_snapshot["files"][name],
            f"Current probe source bytes changed: {name}")
    for name, expected in probe["probe_compile_dependencies"].items():
        require(expected == probe["sources"][name], f"Current probe dependency hash mismatch: {name}")
    green_observed = probe["observed"]
    require(json.loads(probe_run_raw) == green_observed, "Current probe observations differ from raw run log.")
    require(all(green_observed[key] is True for key in ("saved", "parsed", "applied", "restored", "before_optimized",
        "capture_has_optimized_key", "profile_has_optimized_key", "after_optimized", "after_undo_optimized"))
        and green_observed["before_caller_network"] == green_observed["after_caller_network"] == green_observed["after_undo_caller_network"] == 3,
        "Current probe did not preserve Optimized preference through save/apply/undo.")

    closures = validation["verified_regression_closures"]
    require(len(closures) == 1, "Exactly one bounded profile regression closure is required.")
    closure = closures[0]
    require(closure["id"] == "named-profile-optimized-preference-loss" and closure["source_revision"] == revision
        and closure["source_tree"] == tree and closure["fixed_for_tested_scope"] is True,
        "Profile regression closure source identity mismatch.")
    red_binding, green_binding = closure["historical_red"], closure["current_probe"]
    require(red_binding["source_revision"] == PREVIOUS_SOURCE and red_binding["source_tree"] == PREVIOUS_SOURCE_TREE
        and red_binding["compile_exit"] == 0 and red_binding["run_exit"] == 17, "Historical RED closure mismatch.")
    check_ref(red_binding["report"], PROFILE_AUDIT / "RESULT.json", profile_raw["RESULT.json"])
    check_ref(red_binding["manifest"], PROFILE_AUDIT / "MANIFEST.json", profile_manifest_raw)
    check_ref(red_binding["audit"], PROFILE_AUDIT / "AUDIT.md", profile_raw["AUDIT.md"])
    check_ref(red_binding["probe_source"], PROFILE_AUDIT / "profile-roundtrip-probe.cpp", profile_raw["profile-roundtrip-probe.cpp"])
    require(green_binding["source_base_revision"] == PREVIOUS_SOURCE and green_binding["source_bytes_match_frozen_revision"] is True
        and green_binding["source_revision_at_test"] == probe["source_revision_at_test"]
        and green_binding["compile_exit"] == green_binding["run_exit"] == 0
        and green_binding["unchanged_probe_sha256"] == probe["unchanged_probe_sha256"], "Current GREEN closure mismatch.")
    check_ref(green_binding["report"], probe_dir / "result.json", probe_raw)
    check_ref(green_binding["compile_log"], probe_dir / "compile.log", probe_compile_raw)
    check_ref(green_binding["run_log"], probe_dir / "run.log", probe_run_raw)
    review_binding = closure["independent_review"]
    require(review_binding["approved"] is True and review_binding["source_bytes_match_frozen_revision"] is True,
        "Independent review closure mismatch.")
    check_ref(review_binding["report"], REVIEWS / "independent-review.md", review_report_raw)
    check_ref(review_binding["identity"], REVIEWS / "independent-review-identity.json", review_identity_raw)
    full_suite = closure["full_cpu_regression_suite"]
    full_cpp_path = VALIDATION / cpp_path / "results.json"
    full_host_path = VALIDATION / cpp_path / "host-run.log"
    check_ref(full_suite["report"], full_cpp_path, workspace_bytes(full_cpp_path))
    check_ref(full_suite["host_log"], full_host_path, workspace_bytes(full_host_path))
    host_results = re.findall(r"^RESULT ([0-9]+) passed, ([0-9]+) failed$", workspace_bytes(full_host_path).decode(), re.MULTILINE)
    require(len(host_results) == 1, "Full CPU host summary missing or duplicated.")
    host_passed, host_failed = map(int, host_results[0])
    require(host_passed == full_suite["host_passed"] > 66 and host_failed == full_suite["host_failed"] == 0,
        "Full CPU profile regression cases did not pass.")

    manifest = dict(schema=1, source_revision=revision, source_tree=tree, prefix=PREFIX,
        scope="Private source checkpoint and test evidence. No product binary, weights, host, ZIP, or release.",
        files=sorted(manifest_rows, key=lambda row: row["path"]))
    manifest_raw = json_bytes(manifest)
    add("UPLOAD-MANIFEST.json", raw=manifest_raw)
    elements = [dict(path=f"{PREFIX}/{name}", mode="100644", type="blob", content=files[name]) for name in sorted(files)]
    payload = dict(repository_full_name=REPOSITORY, base_tree_sha=BASE_TREE, tree_elements=elements)
    payload_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    payload_bytes = payload_text.encode("utf-8")
    require(all(row["path"].startswith(PREFIX + "/") for row in elements), "Out-of-prefix tree element.")
    meta = dict(path=str(output / "UPLOAD-PAYLOAD.json"), repository=REPOSITORY,
        hosting_parent_commit=PARENT_COMMIT, base_tree_sha=BASE_TREE, prefix=PREFIX,
        source_revision=revision, source_tree=tree, source_manifest_sha256=digest,
        source_checkpoint_sha256=checkpoint_hash, validation_sha256=sha256(validation_raw),
        upload_manifest_sha256=sha256(manifest_raw), upload_manifest_git_blob=git_blob(manifest_raw),
        files=len(elements), content_bytes=sum(len(entry["content"].encode("utf-8")) for entry in elements),
        characters=len(payload_text), utf16_units=len(payload_text.encode("utf-16-le")) // 2,
        bytes=len(payload_bytes), sha256=sha256(payload_bytes))
    check_source(REPO, revision, tree)
    with tempfile.TemporaryDirectory(prefix=".upload-", dir=HERE) as temp:
        staged = Path(temp) / "upload"
        staged.mkdir()
        (staged / "UPLOAD-MANIFEST.json").write_bytes(manifest_raw)
        (staged / "UPLOAD-PAYLOAD.json").write_bytes(payload_bytes)
        (staged / "UPLOAD-META.json").write_bytes(json_bytes(meta))
        staged.rename(output)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
