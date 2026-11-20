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
REPO = ROOT / "lemmylevni-storage-winheaders"
VALIDATION = ROOT / "storage-winheaders-validation"
PRIOR_VALIDATION = ROOT / "storage-vulkan-validation"
PRIOR_REPO = ROOT / "lemmylevni-storage-roots"
REVIEWS = PRIOR_REPO / ".superpowers/sdd/storage-roots-20261120"
PREVIOUS = HERE.parent / "storage-vulkan-checkpoint"
PROFILE_CHECKPOINT = HERE.parent / "profile-checkpoint"
RECOVERY_TOOLS = HERE
REPOSITORY = "temelturhandestanoglu-beep/lemm-v1-"
PARENT_COMMIT = "c06a6877da584a1acd3f3ed93d05d58bcd2ff6c7"
BASE_TREE = "47878235fc3b4b1b0ead8190bbb62110027dc71e"
PREFIX = "checkpoints/2026-11-20-storage-winheaders"
PROFILE_SOURCE = "a7629f2a347b798b859a03c217f78bda9efd4131"
PROFILE_SOURCE_TREE = "8021f906974c045d8b7d34d722fb89efdadc2c16"
PREVIOUS_SOURCE = "6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739"
PREVIOUS_SOURCE_TREE = "4cdb2c5c05b26ac3b9e900de02893b858e6f82f9"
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


def add_native_attempt1_history(native_dir, add):
    """Retain the failed run independently of the later native acceptance record."""
    prefix = "new-native/history/"
    history_path = native_dir / "attempt1-preserved/HISTORY-MANIFEST.json"
    history_raw = workspace_bytes(history_path)
    require(sha256(history_raw) == "865e10b23ad748db171b0eb960de9e308eafd5b8ad9db7474f8aac5b55d0f446",
        "Native attempt-one preservation manifest changed.")
    history = json.loads(history_raw)
    require(history["schema"] == 1 and history["source_commit"] == "6a92b2ca48c6ad5cc97d84ef79fabbbdc650e739"
        and history["remote_run"] == 44833412735 and history["remote_job"] == 136623770248
        and history["hosting_commit"] == "2e93742d909687ab13d9757d6a365591660410b9",
        "Native attempt-one source/run identity mismatch.")
    add(prefix + "attempt1-preserved/HISTORY-MANIFEST.json", history_path)
    preserved = {}
    for row in history["files"]:
        rel = Path(row["path"])
        require(not rel.is_absolute() and rel.as_posix() == row["path"] and len(rel.parts) > 1
            and rel.parts[0] in ("attempt1-preserved", "frozen-upload-attempt1")
            and not {".", "..", ".git"}.intersection(rel.parts) and row["path"] not in preserved,
            "Invalid or duplicate native historical path.")
        raw = workspace_bytes(native_dir / rel)
        require(row == dict(path=rel.as_posix(), bytes=len(raw), sha256=sha256(raw)),
            "Preserved native input changed: " + row["path"])
        preserved[row["path"]] = raw
        # Preserve workflow bytes as inert evidence without creating an active .github path.
        destination = "/".join("workflow-source" if part == ".github" else part for part in rel.parts)
        add(prefix + destination, native_dir / rel)
    require(len(preserved) == 24, "Native attempt-one historical membership mismatch.")
    old_upload = json.loads(preserved["frozen-upload-attempt1/UPLOAD-MANIFEST.json"])
    old_remote = json.loads(preserved["frozen-upload-attempt1/REMOTE-VERIFIED.json"])
    payload_raw = preserved["frozen-upload-attempt1/UPLOAD-PAYLOAD.json"]
    payload = json.loads(payload_raw)
    require(old_upload["source_commit"] == old_remote["source_commit"] == history["source_commit"]
        and old_upload["source_tree"] == old_remote["source_tree"] == "4cdb2c5c05b26ac3b9e900de02893b858e6f82f9"
        and old_remote["hosting_commit"] == history["hosting_commit"]
        and old_upload["payload_sha256"] == old_remote["payload_sha256"] == sha256(payload_raw)
        and old_upload["payload_bytes"] == len(payload_raw)
        and old_upload["files"] == old_remote["verified_remote_files"]
        and old_upload["file_count"] == len(old_upload["files"]) == len(payload["tree_elements"]) == 8,
        "Preserved native upload/remote receipt mismatch.")
    old_files = {row["path"]: row for row in old_upload["files"]}
    require(len(old_files) == 8 and payload["repository_full_name"] == old_upload["repository"] == REPOSITORY
        and payload["base_tree_sha"] == old_upload["base_tree"], "Preserved native payload identity mismatch.")
    for element in payload["tree_elements"]:
        rel = element["path"]
        raw = preserved["frozen-upload-attempt1/files/" + rel]
        require(old_files[rel] == dict(path=rel, bytes=len(raw), sha256=sha256(raw), git_blob=git_blob(raw))
            and element == dict(path=rel, mode="100644", type="blob", content=raw.decode("utf-8")),
            "Preserved native payload content mismatch: " + rel)

    failed_dir = native_dir / "remote-run1-failed"
    retrieved_raw = workspace_bytes(failed_dir / "RETRIEVED.json")
    require(sha256(retrieved_raw) == "358f170fe17eea983b2d499ac74185566f7f5f4efea1067e0c5479d54202e4ff",
        "Native failed-run retrieval changed.")
    retrieved = json.loads(retrieved_raw)
    receipt = json.loads(workspace_bytes(failed_dir / "REMOTE-RUN.json"))
    run, job = receipt["run"], receipt["job"]
    require(retrieved["receipt"] == receipt and run["status"] == job["status"] == "completed"
        and run["conclusion"] == job["conclusion"] == "failure"
        and run["id"] == job["run_id"] == history["remote_run"]
        and job["id"] == history["remote_job"] and run["head_sha"] == history["hosting_commit"],
        "Native failed-run API receipt mismatch.")
    require(len(retrieved["records"]) == 1 and retrieved["records"][0]["file"] == "results.json",
        "Native failed-run exported membership changed.")
    record = retrieved["records"][0]
    failed_raw = workspace_bytes(failed_dir / "evidence/results.json")
    require(record["content"].encode("utf-8") == failed_raw and record["bytes"] == len(failed_raw)
        and record["sha256"] == sha256(failed_raw), "Native failed result bytes differ from retrieval.")
    failed = json.loads(failed_raw)
    require(failed["source_commit"] == history["source_commit"] and failed["source_tree"] == old_upload["source_tree"]
        and failed["source_subset_only"] is True and failed["cases"] == []
        and len(failed["expected_cases"]) == len(set(failed["expected_cases"])) == 20
        and failed["error"] == "Pinned input differs: production/MochizukiStorageRoots.h"
        and all(failed[key] is False for key in ("pass", "source_hashes_verified", "compile_pass",
            "native_windows_filesystem_executed", "private_host_loaded", "model_loaded", "gpu_executed",
            "game_executed", "full_product_executed", "full_product_long_paths_verified")),
        "Native first failure was reclassified or its scope changed.")
    log_path = failed_dir / "JOB-LOG.txt"
    log_raw = workspace_bytes(log_path)
    require(retrieved["job_log"].encode("utf-8") == log_raw,
        "JSON-escaped failed job log is not a lossless representation of the original bytes.")
    for rel in ("RETRIEVED.json", "REMOTE-RUN.json", "evidence/results.json"):
        add(prefix + "remote-run1-failed/" + rel, failed_dir / rel)

    diagnosis_dir = native_dir / "diagnosis/checkout-reproduction"
    diagnosis_raw = workspace_bytes(diagnosis_dir / "RESULT.json")
    diagnosis = json.loads(diagnosis_raw)
    commands_raw = workspace_bytes(diagnosis_dir / "COMMANDS.json")
    commands = json.loads(commands_raw)
    require(diagnosis["native_run1_actual_hash_available"] is False and len(diagnosis["states"]) == 2
        and [row["core_autocrlf"] for row in diagnosis["states"]] == [True, False]
        and commands and all(row["exit_code"] == 0 for row in commands), "Local checkout diagnosis is incomplete.")
    for state in diagnosis["states"]:
        converted = state["core_autocrlf"]
        require(state["all_eight_byte_equal"] is (not converted) and len(state["files"]) == 8
            and {row["path"] for row in state["files"]} == set(old_files), "Checkout diagnosis input membership changed.")
        for row in state["files"]:
            raw = preserved["frozen-upload-attempt1/files/" + row["path"]]
            expected_worktree = raw.replace(b"\n", b"\r\n") if converted else raw
            require(row["expected_bytes"] == len(raw) and row["expected_sha256"] == sha256(raw)
                and row["actual_bytes"] == len(expected_worktree) and row["actual_sha256"] == sha256(expected_worktree)
                and row["index_blob"] == git_blob(raw) and row["raw_worktree_blob"] == git_blob(expected_worktree)
                and row["bytes_equal"] is (not converted), "Checkout diagnosis source-byte binding mismatch.")
    for rel in ("RESULT.json", "COMMANDS.json"):
        add(prefix + "diagnosis/checkout-reproduction/" + rel, diagnosis_dir / rel)
    add(prefix + "FAILED-ATTEMPT-BINDING.json", raw=json_bytes(dict(schema=1,
        source_revision=history["source_commit"], source_tree=old_upload["source_tree"],
        run_id=run["id"], job_id=job["id"], workflow_commit=run["head_sha"], conclusion=run["conclusion"],
        acceptance_evidence=False, failure_stage="pinned input verification before compilation",
        history_manifest_sha256=sha256(history_raw), retrieval_sha256=sha256(retrieved_raw),
        raw_job_log=dict(source=log_path.relative_to(ROOT).as_posix(), bytes=len(log_raw), sha256=sha256(log_raw),
            represented_by=prefix + "remote-run1-failed/RETRIEVED.json", json_field="job_log", encoding="UTF-8"),
        checkout_diagnosis_sha256=sha256(diagnosis_raw), checkout_commands_sha256=sha256(commands_raw),
        remote_checkout_root_cause_confirmed=False,
        scope="Historical failed run and local checkout reproduction only; subsequent acceptance remains separately required.")))


def add_native_attempt2_history(native_dir, add, revision, tree):
    """Keep the partial R2 Windows run visibly failed, including all exported text."""
    prefix = "new-native/history/"
    history_path = native_dir / "attempt2-preserved/HISTORY-MANIFEST.json"
    history_raw = workspace_bytes(history_path)
    require(sha256(history_raw) == "65565fb7d7b87d6e7bc926565bb60b45c4ad7e72def46e4eb2a49d11bbb27813",
        "Native attempt-two preservation manifest changed.")
    history = json.loads(history_raw)
    require(history["schema"] == 1 and history["source_commit"] == revision
        and history["remote_run"] == 44835183820 and history["remote_job"] == 136629653387
        and history["hosting_commit"] == "4f84559bbd1efadf98904b74086411961812c75f",
        "Native attempt-two source/run identity mismatch.")
    add(prefix + "attempt2-preserved/HISTORY-MANIFEST.json", history_path)
    preserved = {}
    for row in history["files"]:
        rel = Path(row["path"])
        require(not rel.is_absolute() and rel.as_posix() == row["path"] and len(rel.parts) > 1
            and rel.parts[0] in ("attempt2-preserved", "frozen-upload-attempt2")
            and not {".", "..", ".git"}.intersection(rel.parts) and row["path"] not in preserved,
            "Invalid or duplicate attempt-two historical path.")
        raw = workspace_bytes(native_dir / rel)
        require(row == dict(path=rel.as_posix(), bytes=len(raw), sha256=sha256(raw)),
            "Preserved attempt-two input changed: " + row["path"])
        preserved[row["path"]] = raw
        destination = "/".join("workflow-source" if part == ".github" else part for part in rel.parts)
        add(prefix + destination, native_dir / rel)
    require(len(preserved) == 35, "Native attempt-two historical membership mismatch.")
    old_upload = json.loads(preserved["frozen-upload-attempt2/UPLOAD-MANIFEST.json"])
    old_remote = json.loads(preserved["frozen-upload-attempt2/REMOTE-VERIFIED.json"])
    payload_raw = preserved["frozen-upload-attempt2/UPLOAD-PAYLOAD.json"]
    payload = json.loads(payload_raw)
    require(old_upload["source_commit"] == old_remote["source_commit"] == revision
        and old_upload["source_tree"] == old_remote["source_tree"] == tree
        and old_remote["hosting_commit"] == history["hosting_commit"]
        and old_upload["payload_sha256"] == old_remote["payload_sha256"] == sha256(payload_raw)
        and old_upload["payload_bytes"] == len(payload_raw)
        and old_upload["files"] == old_remote["verified_remote_files"]
        and old_upload["file_count"] == len(old_upload["files"]) == len(payload["tree_elements"]) == 8,
        "Preserved attempt-two upload/remote receipt mismatch.")
    old_files = {row["path"]: row for row in old_upload["files"]}
    require(len(old_files) == 8 and {row["path"] for row in payload["tree_elements"]} == set(old_files)
        and payload["repository_full_name"] == old_upload["repository"] == REPOSITORY
        and payload["base_tree_sha"] == old_upload["base_tree"], "Preserved attempt-two payload identity mismatch.")
    for element in payload["tree_elements"]:
        rel = element["path"]
        raw = preserved["frozen-upload-attempt2/files/" + rel]
        require(old_files[rel] == dict(path=rel, bytes=len(raw), sha256=sha256(raw), git_blob=git_blob(raw))
            and element == dict(path=rel, mode="100644", type="blob", content=raw.decode("utf-8")),
            "Preserved attempt-two payload content mismatch: " + rel)

    failed_dir = native_dir / "remote-run2-failed"
    retrieved_raw = workspace_bytes(failed_dir / "RETRIEVED.json")
    require(sha256(retrieved_raw) == "3d8a53c6bc8bd8de30e88447482d00a9eabb3b150f0df05af914360b335df549",
        "Native attempt-two retrieval changed.")
    retrieved = json.loads(retrieved_raw)
    receipt_raw = workspace_bytes(failed_dir / "REMOTE-RUN.json")
    receipt = json.loads(receipt_raw)
    run, job = receipt["run"], receipt["job"]
    require(retrieved["receipt"] == receipt and run["status"] == job["status"] == "completed"
        and run["conclusion"] == job["conclusion"] == "failure"
        and run["id"] == job["run_id"] == history["remote_run"] and job["id"] == history["remote_job"]
        and run["head_sha"] == history["hosting_commit"], "Native attempt-two API receipt mismatch.")
    completed = ["drive-root-parent", "unicode-case-trailing", "actual-exe-path", "actual-dll-path"]
    expected_records = {"binary-hashes.json", "checkout-source-diagnostics.json", "ci-provenance.json",
        "compile-fixture-command.json", "compile-fixture.log", "compile-native-driver-command.json",
        "compile-native-driver.log", "long-path-fixtures.json", "results.json", "source-manifest.json",
        "toolchain-provenance.json", "verified-source-files.json"}
    expected_records.update(name + suffix for name in completed for suffix in (".jsonl", ".stderr.log"))
    require(len(retrieved["records"]) == 20 and {row["file"] for row in retrieved["records"]} == expected_records,
        "Native attempt-two exported membership changed.")
    for row in retrieved["records"]:
        path = failed_dir / "evidence" / row["file"]
        raw = workspace_bytes(path)
        require(row["content"].encode("utf-8") == raw and row["bytes"] == len(raw) and row["sha256"] == sha256(raw),
            "Native attempt-two exported bytes differ from retrieval: " + row["file"])
        add(prefix + "remote-run2-failed/evidence/" + row["file"], path)
    failed = json.loads(workspace_bytes(failed_dir / "evidence/results.json"))
    require(failed["source_commit"] == revision and failed["source_tree"] == tree and failed["pass"] is False
        and all(failed[key] is True for key in ("source_subset_only", "source_hashes_verified", "compile_pass", "native_windows_filesystem_executed"))
        and all(failed[key] is False for key in ("private_host_loaded", "model_loaded", "gpu_executed",
            "game_executed", "full_product_executed", "full_product_long_paths_verified"))
        and len(failed["expected_cases"]) == len(set(failed["expected_cases"])) == 20
        and failed["expected_cases"][:4] == completed and [row["case"] for row in failed["cases"]] == completed
        and 'Exception calling "Start"' in failed["error"] and "The filename or extension is too long" in failed["error"],
        "Native partial attempt-two failure was reclassified or its scope changed.")
    for case in failed["cases"]:
        require(case["exit_code"] == 0 and case["timed_out"] is False and case["pass"] is True,
            "Native attempt-two completed case status changed.")
        raw = workspace_bytes(failed_dir / "evidence" / (case["case"] + ".jsonl"))
        events = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.startswith("{")]
        final = [row for row in events if row.get("event") == "final"]
        require(len(final) == 1 and final == case["final"] and final[0]["case"] == case["case"] and final[0]["pass"] is True,
            "Native attempt-two case JSONL binding mismatch.")
    require(workspace_bytes(failed_dir / "evidence/source-manifest.json")
        == preserved["frozen-upload-attempt2/files/ci/storage-roots-native/source-manifest.json"],
        "Native attempt-two retrieved source manifest differs from frozen input.")
    add(prefix + "remote-run2-failed/RETRIEVED.json", failed_dir / "RETRIEVED.json")
    add(prefix + "remote-run2-failed/REMOTE-RUN.json", failed_dir / "REMOTE-RUN.json")
    log_raw = retrieved["job_log"].encode("utf-8")
    add(prefix + "ATTEMPT2-FAILED-BINDING.json", raw=json_bytes(dict(schema=1,
        source_revision=revision, source_tree=tree, run_id=run["id"], job_id=job["id"],
        workflow_commit=run["head_sha"], conclusion=run["conclusion"], acceptance_evidence=False,
        completed_cases=completed, expected_cases=20, exported_records=20,
        failure_stage="long executable process launch before the fifth case; four prior cases completed",
        history_manifest_sha256=sha256(history_raw), retrieval_sha256=sha256(retrieved_raw),
        raw_job_log=dict(bytes=len(log_raw), sha256=sha256(log_raw),
            represented_by=prefix + "remote-run2-failed/RETRIEVED.json", json_field="job_log", encoding="UTF-8",
            separate_raw_file_stored=False),
        scope="Historical partial failed Windows run only; all twenty cases remain required in the final accepted run.")))


def recovery_readme(frozen, checkpoint_hash, validation):
    cp, tree = frozen['source_revision'], frozen['source_tree']
    count, digest = frozen['source_files'], frozen['source_manifest_sha256']
    return f"""# Lemmylevni 2.0 Windows başlığı devam kaydı

Üretim kaynağı `{cp}`, tree `{tree}`, {count} takipli dosya. Kanonik kaynak manifesti SHA-256 `{digest}`. Bu klasör kaynak değişiklikleri, bağımsız incelemeler ve sınanmış kapsamın kanıtlarını içerir; ürün dağıtımı veya kararlı sürüm kabulü değildir.

## Değişiklikler

Son kaynak adımı ortak depolama başlığının Windows `min/max` makrolarını sonraki kontrol başlıklarına sızdırmasını engeller; çağıranın mevcut `NOMINMAX` ve makro durumunu korur. Başlığın işlev gövdeleri değişmez. Gerçek başarısız üretim dosyası ve dört Windows SDK başlık durumu RED/GREEN derlemeleriyle, ardından bağımsız inceleme ve temiz tam kaynak kapılarıyla bağlanır.

Mochi host, menü, profil denetimi ve runtime aynı veri kökünü kullanır. DLL'lerin `_storage_` gibi bir klasöre kopyalanıp ayar/model klasörlerinin EXE yanında kaldığı düzen desteklenir. Kök, mevcut C ABI içindeki yetenek/flag alanlarıyla bağlanır; yapı boyutları değişmez. Onarılan geçersiz kök tekrar denenebilir, taahhüt edilmiş kök sessizce değişmez. Klasörün sonradan güvensiz bağlantıya dönüşmesi yeniden kontrol edilir. Uygun eski runtime ile aynı klasördeki yerleşim korunur; ayrı kök bağlayamayan eski runtime sessizce başka ayar çalıştırmaz.

Vulkan FFX sürüm sorgusunun iki aşaması artık canlı çağıranın cihaz bağlamını alır. Cihazı olmayan menü çağrısı SDK sorgusunu tüketmez; gerçek feature başlangıcı tam kataloğu yeniler. Mevcut açık sağlayıcı seçimi kimliğiyle yeni indekse taşınır ve başarılı eşleme Kaydet işlemine yansır. Başarısız yenileme bağlam yaratmaz; son tamamlanmış katalog yeniden denemede seçim kaybını önler. Varsayılan/auto ve eksik kimlik fallback davranışları ayrıdır. INI'nin sayısal indeks sözleşmesi gelecekte değişen katalog sıraları arasında kalıcı sağlayıcı kimliği garantisi vermez.

Önceki Optimized profil/kaydet/geri al/sayfa sıfırlama düzeltmeleri korunur. Mevcut yapılandırma dosyaları, Old/Classic varsayılanı, görüntü kalite/çözünürlük seçimleri ve özel Daniel host/model dosyaları değiştirilmez.

## Gerçek doğrulama kapsamı

`VALIDATION.json` bu aynı kaynağın 13 CPU iş akışı adımını, altı temiz PE çapraz derlemesini, 79 kurucu model-seçim vakasını ve 82 gerçek PowerShell komutuyla 34 kurucu kaydını bağlar. Kurulum matrisinde 30 uygulanabilir geçiş ve dört uygulanamaz kayıt ayrıdır. Yeni depolama/Vulkan vakaları ile profil/menü testleri ayrı raporlanır. `new-native/` kaynak başlığının gerçek Windows dosya sistemi, junction, Unicode, drive-root ve uzun modül yolu sınırlarını içerir. Eski `prior-native/` COM/WARP 13 vakası yeniden çalıştırılmış sayılmaz; yalnız değişmeyen beş kaynak dosyasının tarihsel kanıtıdır.

`prior-failed-gates/` önceki `6a92b2c` kaynağının başarısız tam kapı denemesini korur: 13 CPU adımı ve beş diğer PE derlemesi geçerken core derlemesi durmuştur; iç paket ve kurucu başlamamıştır. Önceki iki bileşen incelemesi ve yükleyici GREEN kaydı bu eski Git baytlarına aittir. Üçüncü bağımsız inceleme yalnız yeni başlık farkını kapsar. Eski başarılar güncel koşum yerine sayılmaz; önceki 13 adımlı workflow aynı baytlarla korunur.

`new-native/history/` ilk Windows denemesinin girdi hash denetiminde durduğunu, derleme ve 20 vaka koşumuna ulaşmadığını kaydeder. Önceki 24 hazırlık/payload dosyası ve başarısız gerçek API kaydı korunur. ANSI içeren özgün günlük, `RETRIEVED.json` içindeki `job_log` alanından UTF-8 olarak aynı baytlarla geri oluşturulur; SHA-256 ve boyutu ayrıca bağlıdır. Yerel checkout deneyi satır sonu dönüşümüyle hash uyuşmazlığını yeniden üretir; ilk uzak koşumun kesin nedenini kanıtlamaz. Bu tarihsel deneme sonraki Windows kabulünün yerine geçmez.

İkinci Windows denemesinde kaynak hash denetimi, MSVC derlemesi ve ilk dört vaka geçmiştir; uzun EXE'nin başlatılması beşinci vakadan önce hata verdiği için bütün koşum başarısız kalmıştır. 35 korunmuş hazırlık/payload girdisi, gerçek API kaydı ve dışarı alınan 20 metin kaydı da tarihsel olarak saklanır. Son kabul hâlâ 20 vakanın tamamını, uzun yolda 260 UTF-16 biriminden büyük gerçek yolu ve en az iki callback'i zorunlu tutar.

Model sınırlarında denetimli girdiler ve SDK callback'leri kullanılmıştır. Gerçek özel NeuralHub/Daniel host'u, model ağırlığı veya dönüştürücü yürütülmedi. Fiziksel GPU/oyun, görüntülenen üretilmiş kare, kalite, FPS ve doğal tam ürün başlangıcı kabulü açık kalır. Yeni Windows testi de yalnız ortak yol başlığını çalıştırır; AmdBridge dahil tam ürün uzun yol desteğini kanıtlamaz.

`upstream-audit/` güncel resmî kaynak denetimini kaydeder. Denetim Vulkan uyarlamasından önceki a7629f2 kaynağına aittir; oradaki eksik Vulkan bulgusu bu devamda kontrollü testlerle ele alınmıştır. Yerel Mochi hâlâ v0.0.7 tabanı ve seçilmiş v0.0.9 portlarıdır; tam stock v0.0.9/yedi model kabulü değildir. OptiScaler'ın diğer üç geniş master değişikliği bu dar porta alınmamıştır. Başka sürümlerin DLL'si özel kaynağın yerine konmamıştır.

## Tam kaynak geri yükleme

[Mevcut bağımsız kaynak arşivi](https://chatgpt.com/library?file_id=libfile_fde3_f-a390ee9dfb5481918d547a0b221c639e_9b76d0a6c7548191b8ed6c61adf04117&account_id=personal) `Lemmylevni-2.0.0-Tam-Kaynak.zip` SHA-256 `31742aa3cb9c36f7a3c95bca271d22aa0cb5f7d7fcfe8d77722ef0da407581ab`. Arşivdeki `restore.py --out YENI_KAYNAK_DIZINI` ile bağımsız bundle'dan taban `{PRODUCTION_BASE}` boş hedefe geri kurulur. Ardından:

```bash
python3 -B replay-checkpoint.py --repo YENI_KAYNAK_DIZINI --checkpoint source-checkpoint.json --sha256 {checkpoint_hash} --commit {cp} --tree {tree} --record YENI_GERI_KURMA_RAPORU.json
```

Sekiz kaynak adımı özgün doğrusal commit zincirini ve bütün takipli dosyaları geri kurar. İlk yedi adım önceki donmuş checkpoint ile, ilk beş adım da önceki profil checkpoint'iyle aynıdır. `REPLAY-RESULT.json` gerçek bağımsız geri yükleme ve Git fsck sonucudur; testler geri yükleme sırasında tekrar çalıştırılmış sayılmaz. Bu klasörü barındıran GitHub commit'i üretim kaynak commit'inden farklıdır. Yeni ürün ZIP'i, release, özel host veya model ağırlığı içermez.
""".encode('utf-8')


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
            and Path(name).suffix in (".json", ".md", ".py", ".log", ".sh", ".cpp", ".txt",
                                     ".jsonl", ".h", ".ps1", ".manifest", ".yml", ".patch"),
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
        raw = add("evidence/storage-winheaders-validation/" + relative, path)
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
    prior_raw = add("prior-source/source-checkpoint.json", PREVIOUS / "source-checkpoint.json")
    require(sha256(prior_raw) == "28ac11c9e66a71b9e6aa779de06c9af3e66ce7e6e3a44460d983a90419d172e8",
        "Prior seven-step source checkpoint changed.")
    prior_checkpoint = json.loads(prior_raw)
    require(prior_checkpoint["target"]["commit"] == PREVIOUS_SOURCE
        and prior_checkpoint["target"]["tree"] == PREVIOUS_SOURCE_TREE, "Prior checkpoint target mismatch.")
    old_replay_raw = add("prior-source/REPLAY-RESULT.json", PREVIOUS / "REPLAY-RESULT.json")
    require(sha256(old_replay_raw) == "43511191e1d3586c11cb6b21dd37fa99fba87e27809bec62be0c2c7589cceecb",
        "Prior independent replay record changed.")
    profile_raw = workspace_bytes(PROFILE_CHECKPOINT / "source-checkpoint.json")
    require(sha256(profile_raw) == "0a817974b819b0f52dc4aa6df2f7a95298f8dab61290c297baec3561736aa09e",
        "Prior five-step profile checkpoint changed.")
    profile_checkpoint = json.loads(profile_raw)
    require(profile_checkpoint["target"]["commit"] == PROFILE_SOURCE
        and profile_checkpoint["target"]["tree"] == PROFILE_SOURCE_TREE, "Profile checkpoint target mismatch.")
    steps = checkpoint["steps"]
    require(checkpoint["base"] == prior_checkpoint["base"] == profile_checkpoint["base"], "Source checkpoint baseline mismatch.")
    require(len(steps) == 8 and len(prior_checkpoint["steps"]) == 7
        and steps[:7] == prior_checkpoint["steps"] and steps[7]["parent"] == PREVIOUS_SOURCE
        and len(profile_checkpoint["steps"]) == 5 and steps[:5] == profile_checkpoint["steps"]
        and steps[5]["parent"] == PROFILE_SOURCE and steps[6]["parent"] == steps[5]["commit"],
        "Eight-commit checkpoint lineage mismatch.")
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
    preparation, _ = add_json("checkpoint-tools/PREPARATION.json", HERE / "PREPARATION.json")
    add("checkpoint-tools/create-checkpoint.py", HERE / "create-checkpoint.py")
    for name, expected in preparation["created_files"].items():
        require(name in ("create-checkpoint.py", "replay-checkpoint.py")
            and sha256(workspace_bytes(HERE / name)) == expected, "Prepared recovery helper changed: " + name)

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
    require(len(cpu["steps"]) == validation["cpu"]["workflow_steps"] == 13, "Thirteen actual CPU steps are required.")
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

    def add_ref(name, record):
        path = ROOT / record["path"]
        raw = add(name, path)
        check_ref(record, path, raw)
        return path, raw

    def historical_sources(records, source_revision):
        require(records, "Historical source map cannot be empty.")
        for name, expected in records.items():
            require(sha256(git(REPO, "show", source_revision + ":" + name)) == expected,
                f"Historical source bytes differ: {source_revision}:{name}")

    def current_sources(records):
        require(records, "Current source map cannot be empty.")
        for name, expected in records.items():
            require(sha256(workspace_bytes(REPO / name)) == expected == replay_snapshot["files"][name],
                "Current source bytes differ: " + name)

    def text_directory(prefix, directory):
        # Only direct, named text artifacts. Fixture trees and extensionless
        # executables are never traversed or included.
        require(directory.is_dir() and not directory.is_symlink(), "Missing evidence directory: " + str(directory))
        allowed = {".md", ".json", ".cpp", ".py", ".log", ".patch", ".txt"}
        selected = []
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix in allowed:
                if path.suffix == ".patch":
                    raw = workspace_bytes(path)
                    require(b"GIT binary patch" not in raw and b"Binary files " not in raw,
                        "Binary patch in historical evidence: " + path.name)
                add(prefix + "/" + path.name, path)
                selected.append(path)
        require(selected, "No text evidence in: " + str(directory))
        return selected

    integration_path, integration_raw = add_ref("reviews/INTEGRATION-REVIEW.json", validation["independent_integration_review"])
    integration = json.loads(integration_raw)
    require(integration_path == VALIDATION / "INTEGRATION-REVIEW.json"
        and integration["passed"] is True and integration["reviewer"] == "/root"
        and integration["source_revision"] == revision and integration["source_tree"] == tree
        and integration["source_base_revision"] == PREVIOUS_SOURCE, "Integrated review source mismatch.")
    changed_paths = set(git(REPO, "diff", "--name-only", PREVIOUS_SOURCE, revision).decode().splitlines())
    require(set(integration["files"]) == changed_paths, "Integrated review file membership mismatch.")
    current_sources(integration["files"])
    require(sha256(git(REPO, "diff", "--binary", PREVIOUS_SOURCE, revision)) == integration["diff_sha256"],
        "Integrated reviewed diff changed.")
    prior_integration_path, prior_integration_raw = add_ref("reviews/prior-source-INTEGRATION-REVIEW.json", integration["prior_integration"])
    require(prior_integration_path == PRIOR_VALIDATION / "INTEGRATION-REVIEW.json"
        and sha256(prior_integration_raw) == "89a5e660f432f7caed2a5dd18ce8d310370b46573627cdba86b9b3e2af76b1ff",
        "Prior source integration record changed.")
    prior_integration = json.loads(prior_integration_raw)
    require(prior_integration["passed"] is True and prior_integration["reviewer"] == "/root"
        and prior_integration["source_revision"] == PREVIOUS_SOURCE and prior_integration["source_tree"] == PREVIOUS_SOURCE_TREE
        and prior_integration["source_base_revision"] == PROFILE_SOURCE, "Prior integration source/scope mismatch.")
    prior_changed = set(git(REPO, "diff", "--name-only", PROFILE_SOURCE, PREVIOUS_SOURCE).decode().splitlines())
    require(set(prior_integration["files"]) == prior_changed
        and sha256(git(REPO, "diff", "--binary", PROFILE_SOURCE, PREVIOUS_SOURCE)) == prior_integration["diff_sha256"],
        "Prior reviewed integration diff mismatch.")
    historical_sources(prior_integration["files"], PREVIOUS_SOURCE)
    independent = integration["independent_reviews"]
    require(len(independent) == 3 and len({row["identity"]["path"] for row in independent}) == 3
        and len({row["report"]["path"] for row in independent}) == 3
        and independent[:2] == prior_integration["independent_reviews"]
        and [row["role"] for row in independent] == ["storage", "vulkan", "winheaders"],
        "Two retained component reviews and one current header review are required.")
    covered = set()
    for row in independent:
        kind = row["role"]
        historical = kind != "winheaders"
        require(row["approved"] is True and row["reviewer"] != row["implementer"]
            and row["source_base_revision"] == (PROFILE_SOURCE if historical else PREVIOUS_SOURCE),
            "Final review approval/provenance mismatch.")
        report_path, report_raw = add_ref("reviews/" + kind + "/FINAL-REVIEW.md", row["report"])
        identity_path, identity_raw = add_ref("reviews/" + kind + "/final-review-identity.json", row["identity"])
        review = json.loads(identity_raw)
        require(review["approved"] is True and review["source_base_revision"] == row["source_base_revision"]
            and review["reviewer"] == row["reviewer"] and review["files"] == row["files"],
            "Canonical independent review identity mismatch.")
        selected = {name: expected for name, expected in row["files"].items()
            if name != ".github/workflows/birim-testleri.yml"}
        if historical:
            historical_sources(selected, PREVIOUS_SOURCE)
            covered.update(selected)
        else:
            header_fix_dir = ROOT / "continuation20/storage-winheaders"
            require(report_path == header_fix_dir / "FINAL-REVIEW.md"
                and identity_path == header_fix_dir / "FINAL-REVIEW-IDENTITY.json"
                and review["findings"] == [] and review["implementer"] == row["implementer"]
                and review["review_sha256"] == sha256(report_raw)
                and all(value is False for value in review["limits"].values()), "Current header review identity/scope mismatch.")
            require(row["files"] == integration["files"] and set(row["files"]) == changed_paths,
                "Current header review does not cover the exact new diff.")
            current_sources(row["files"])
            header_review = review
    require(prior_changed - {".github/workflows/birim-testleri.yml"} <= covered,
        "Retained reviews do not cover the prior integrated change.")
    workflow = ".github/workflows/birim-testleri.yml"
    require(workspace_bytes(REPO / workflow) == git(REPO, "show", PREVIOUS_SOURCE + ":" + workflow)
        and sha256(workspace_bytes(REPO / workflow)) == prior_integration["workflow_merge"]["final_sha256"],
        "The reviewed thirteen-step workflow changed during the header-only fix.")
    require(integration["workflow_merge"]["final_sha256"] == sha256(workspace_bytes(REPO / workflow))
        and integration["workflow_merge"]["previous_run_steps_preserved"] is True
        and integration["workflow_merge"]["run_steps"] == 13, "Merged CPU workflow review mismatch.")

    prior_attempt = validation["prior_source_gate_attempt"]
    require(prior_attempt["source_revision"] == PREVIOUS_SOURCE and prior_attempt["source_tree"] == PREVIOUS_SOURCE_TREE
        and prior_attempt["available_source_gates_passed"] is False and prior_attempt["failed_role"] == "core"
        and prior_attempt["cpu_steps_passed"] == 13 and prior_attempt["package_started"] is False
        and prior_attempt["installer_started"] is False, "Prior failed gate attempt was promoted or changed.")
    prior_cpu = json.loads(workspace_bytes(PRIOR_VALIDATION / "cpu/results.json"))
    prior_gates = json.loads(workspace_bytes(PRIOR_VALIDATION / "GATE-RUN.json"))
    require(sha256(workspace_bytes(PRIOR_VALIDATION / "GATE-RUN.json")) == "871fe86721c6cfa1cadd33c981de4bec5f186a9e761e4a98aa11ee7592722ce7"
        and sha256(workspace_bytes(PRIOR_VALIDATION / "SOURCE-IDENTITY.json")) == "db2017f78bd7d0c82fdfc05198320932f148da73fdd9c336c0233cb7821b16b3"
        and sha256(workspace_bytes(PRIOR_VALIDATION / "cpu/results.json")) == "3a1db227d406dcacf0b54a7355d476e03b9f5429a24151cce738c43ecba75af4",
        "Prior frozen source, failed gates, or CPU record changed.")
    prior_roles = {"cpu", *BUILD_ROLES}
    require(prior_gates["passed"] is False and prior_gates["source_revision"] == PREVIOUS_SOURCE
        and prior_gates["source_tree"] == PREVIOUS_SOURCE_TREE and len(prior_gates["records"]) == 7
        and {row["role"] for row in prior_gates["records"]} == prior_roles,
        "Prior failed gate membership mismatch.")
    prior_allowed = {PRIOR_VALIDATION / name for name in (
        "SOURCE-IDENTITY.json", "GATE-RUN.json", "cpu/results.json", "core/commands.json",
        "core/windows-header-case.json", "core/OptiScaler_dlssnr_backend_LemmylevniControls_cpp.log",
        "controllers/core.log", "controllers/cpu.log")}
    prior_allowed.add(REVIEWS / "SOURCE-FREEZE.json")
    prior_allowed.update(PRIOR_VALIDATION / "delivery-tools" / name for name in
        ("run-new-source-gates.py", "run-installer-matrix.py", "record-validation.py"))
    for row in prior_gates["records"]:
        path = PRIOR_VALIDATION / "controllers" / (row["role"] + ".json")
        report = json.loads(workspace_bytes(path))
        require(row["status"] == report["status"] == ("failed" if row["role"] == "core" else "passed")
            and row["exit_code"] == report["exit_code"] == (1 if row["role"] == "core" else 0)
            and report["source_revision"] == PREVIOUS_SOURCE and report["source_tree"] == PREVIOUS_SOURCE_TREE,
            "Prior controller source/status mismatch.")
        prior_allowed.add(path)
    require(prior_cpu["source_commit"] == PREVIOUS_SOURCE and prior_cpu["passed"] is True
        and len(prior_cpu["steps"]) == 13, "Prior CPU evidence source/status mismatch.")
    for index, step in enumerate(prior_cpu["steps"], 1):
        require(step["exit"] == 0 and step["script"] == f"{index:02d}.sh" and step["log"] == f"{index:02d}.log",
            "Prior CPU step membership changed.")
        for kind in ("script", "log"):
            path = PRIOR_VALIDATION / "cpu" / step[kind]
            require(sha256(workspace_bytes(path)) == step[kind + "_sha256"], "Prior CPU script/log changed.")
            prior_allowed.add(path)
    prior_refs = prior_attempt["evidence"]
    require(len(prior_refs) == len({row["path"] for row in prior_refs})
        and {ROOT / row["path"] for row in prior_refs} == prior_allowed, "Prior gate evidence allowlist mismatch.")
    for item in prior_refs:
        add_ref("prior-failed-gates/" + item["path"], item)
    for key, path in {"frozen_source": "SOURCE-IDENTITY.json", "gates": "GATE-RUN.json",
            "cpu": "cpu/results.json", "command_journal": "core/commands.json",
            "compile_log": "core/OptiScaler_dlssnr_backend_LemmylevniControls_cpp.log"}.items():
        check_ref(prior_attempt[key], PRIOR_VALIDATION / path, workspace_bytes(PRIOR_VALIDATION / path))

    prior_path, prior_raw = add_ref("prior-profile/VALIDATION.json", validation["prior_profile_validation"])
    require(prior_path == ROOT / "profile-optimized-validation/VALIDATION.json"
        and sha256(prior_raw) == "c24a307932906bbc488fb1ebb3b903c024e6b0630ec8c463f6eac088cbf6c8c3",
        "Prior profile validation changed.")
    prior_profile = json.loads(prior_raw)
    require(prior_profile["source_revision"] == PROFILE_SOURCE and prior_profile["source_tree"] == PROFILE_SOURCE_TREE
        and prior_profile["available_source_gates_passed"] is True, "Prior profile validation identity mismatch.")
    retained = validation["retained_profile_contract"]
    check_ref(retained["report"], VALIDATION / cpp_path / "results.json", workspace_bytes(VALIDATION / cpp_path / "results.json"))
    check_ref(retained["host_log"], VALIDATION / cpp_path / "host-run.log", workspace_bytes(VALIDATION / cpp_path / "host-run.log"))
    current_sources(cpp_report["sources"])
    host_summary = re.findall(r"^RESULT ([0-9]+) passed, ([0-9]+) failed$",
        workspace_bytes(VALIDATION / cpp_path / "host-run.log").decode(), re.MULTILINE)
    require(len(host_summary) == 1, "Current host summary missing or duplicated.")
    host_passed, host_failed = map(int, host_summary[0])
    require(host_passed == retained["current_host_passed"] >= 111
        and host_failed == retained["current_host_failed"] == 0, "Current profile/host contract failed.")

    closures = validation["verified_regression_closures"]
    require(len(closures) == 3, "Three bounded storage/Vulkan/header closures are required.")
    by_id = {row["id"]: row for row in closures}
    require(set(by_id) == {"mochi-module-data-root-divergence", "vulkan-ffx-device-context-query", "windows-header-minmax-macro-leak"}
        and all(row["fixed_for_tested_scope"] is True for row in closures), "Regression closure membership mismatch.")
    header_closure = by_id["windows-header-minmax-macro-leak"]
    header_file = "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
    header_names = ["actual-controls-tu", "clean-first", "caller-nominmax-zero", "windows-first", "caller-custom-macros"]
    require(changed_paths == {header_file} and header_closure["cases"] == header_names
        and header_closure["historical_source_revision"] == PREVIOUS_SOURCE, "Header regression scope mismatch.")
    old_header = git(REPO, "show", PREVIOUS_SOURCE + ":" + header_file)
    require(old_header.split(b"namespace mochi::storage {", 1)[1]
        == workspace_bytes(REPO / header_file).split(b"namespace mochi::storage {", 1)[1],
        "Header fix unexpectedly changed production function bodies.")
    check_ref(header_closure["current_core"], VALIDATION / "core/build-result.json", workspace_bytes(VALIDATION / "core/build-result.json"))
    check_ref(header_closure["independent_review"], header_fix_dir / "FINAL-REVIEW-IDENTITY.json",
        workspace_bytes(header_fix_dir / "FINAL-REVIEW-IDENTITY.json"))
    check_ref(header_closure["driver"], header_fix_dir / "replay_windows_headers.py", workspace_bytes(header_fix_dir / "replay_windows_headers.py"))
    header_expected = {header_fix_dir / name for name in ("SOURCE-FREEZE.json", "RESULT.md", "fix.patch", "replay_windows_headers.py")}
    header_expected.update(header_fix_dir / name for name in header_review["evidence"])
    for state in ("red", "green"):
        directory = header_fix_dir / state
        path = directory / "results.json"
        report = json.loads(workspace_bytes(path))
        check_ref(header_closure["historical_red" if state == "red" else "reviewed_green"], path, workspace_bytes(path))
        require(report["source_base_revision"] == PREVIOUS_SOURCE and report["passed"] is (state == "green")
            and report["actual_windows_sdk"] is True and report["windows_executed"] is False
            and report["gpu_executed"] is False and [row["case"] for row in report["cases"]] == header_names,
            "Header compile-only report identity/scope mismatch.")
        require(report["driver_sha256"] == sha256(workspace_bytes(header_fix_dir / "replay_windows_headers.py"))
            and report["original_journal_sha256"] == sha256(workspace_bytes(PRIOR_VALIDATION / "core/commands.json"))
            and report["original_overlay_sha256"] == sha256(workspace_bytes(PRIOR_VALIDATION / "core/windows-header-case.json"))
            and report["overlay_sha256"] == sha256(workspace_bytes(directory / "windows-header-case.json")),
            "Header command/probe provenance mismatch.")
        if state == "red":
            historical_sources(report["source_hashes"], PREVIOUS_SOURCE)
        else:
            current_sources(report["source_hashes"])
        header_expected.update((path, directory / "windows-header-case.json"))
        for case in report["cases"]:
            name = case["case"]
            expected_exit = int(state == "red" and name in ("actual-controls-tu", "clean-first"))
            log = directory / (name + ".log")
            require(case["compile_exit"] == expected_exit and case["object_exists"] is (expected_exit == 0)
                and case["log"] == str(log) and case["log_sha256"] == sha256(workspace_bytes(log)),
                "Header RED/GREEN case result/log mismatch.")
            header_expected.add(log)
            source = REPO / "OptiScaler/dlssnr/backend/LemmylevniControls.cpp" if name == "actual-controls-tu" else directory / (name + ".cpp")
            require(sha256(workspace_bytes(source)) == case["source_sha256"], "Header compile input changed.")
            if name != "actual-controls-tu":
                header_expected.add(source)
    header_refs = header_closure["evidence"]
    require(len(header_refs) == len({row["path"] for row in header_refs})
        and {ROOT / row["path"] for row in header_refs} == header_expected, "Header text evidence allowlist mismatch.")
    for row in header_refs:
        path = ROOT / row["path"]
        require(path.is_relative_to(header_fix_dir), "Header evidence escaped its root.")
        add_ref("reviews/winheaders/proof/" + path.relative_to(header_fix_dir).as_posix(), row)
    for name, expected in header_review["evidence"].items():
        require(sha256(workspace_bytes(header_fix_dir / name)) == expected, "Reviewed header proof changed.")
    independent_path = header_fix_dir / "independent-review/COMPILE-RESULT.json"
    check_ref(header_closure["independent_compile"], independent_path, workspace_bytes(independent_path))
    independent_compile = json.loads(workspace_bytes(independent_path))
    require(independent_compile["compile_exit"] == 0 and independent_compile["source_unchanged"] is True
        and independent_compile["source_header_sha256"] == replay_snapshot["files"][header_file]
        and independent_compile["actual_windows_sdk"] is True and independent_compile["windows_executed"] is False
        and independent_compile["gpu_executed"] is False, "Independent header compile evidence mismatch.")
    storage_closure = by_id["mochi-module-data-root-divergence"]
    vulkan_closure = by_id["vulkan-ffx-device-context-query"]
    storage_relative = "cpu/runner-temp/release20/mochi-storage-roots/"
    storage = json.loads(evidence(storage_relative + "results.json", storage_closure["current_cpu"]["report"]))
    require(storage["passed"] is True and storage["compile_exit"] == 0
        and storage["windows_executed"] is False and storage["gpu_executed"] is False,
        "Current storage CPU report scope/status mismatch.")
    storage_names = [row["case"] for row in storage["cases"]]
    require(len(storage_names) == len(set(storage_names)) == storage_closure["current_cpu"]["cases"] >= 23,
        "Current storage case membership/count mismatch.")
    current_sources(storage["sources"])
    require(sha256(evidence(storage_relative + "storage-roots.cpp")) == storage["generated_source_sha256"],
        "Current storage generated source hash mismatch.")
    evidence(storage_relative + "compile.log")
    storage_assertions = 0
    case_refs = []
    for case in storage["cases"]:
        name = safe_name(case["case"] + ".log", ".log")
        raw = evidence(storage_relative + name)
        path = VALIDATION / storage_relative / name
        case_refs.append(dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha256(raw)))
        summary = re.findall(r"^RESULT ([0-9]+) passed, ([0-9]+) failed$", raw.decode(), re.MULTILINE)
        require(case["exit"] == 0 and len(summary) == 1, "Storage case lacks actual success: " + name)
        passed, failed = map(int, summary[0])
        require(passed > 0 and failed == 0 and len(re.findall(r"^PASS ", raw.decode(), re.MULTILINE)) == passed,
            "Storage assertion summary mismatch: " + name)
        storage_assertions += passed
    require(storage_assertions == storage_closure["current_cpu"]["assertions"] >= 119
        and case_refs == storage_closure["current_cpu"]["case_logs"], "Storage raw case evidence binding mismatch.")

    loader_binding = storage_closure["current_loader"]
    loader_relative = "cpu/runner-temp/release20/mochi-storage-loader/"
    loader = json.loads(evidence(loader_relative + "results.json", loader_binding["report"]))
    loader_names = [case["case"] for case in loader["cases"]]
    require(loader_names == ["mismatch", "relative", "valid", "unexpected-return"]
        and len(loader_names) == loader_binding["cases"] == 4
        and loader["passed"] is True and loader["compile_exit"] == 0,
        "Current permanent loader case membership/status mismatch.")
    require(all(loader[key] is False for key in ("windows_executed", "real_dll_executed", "gpu_executed")),
        "Current loader test scope changed.")
    current_sources(loader["sources"])
    loader_harness = REPO / "tests/test_mochizuki_storage_loader20.py"
    loader_harness_raw = workspace_bytes(loader_harness)
    check_ref(loader_binding["harness"], loader_harness, loader_harness_raw)
    require(loader["probe_sha256"] == sha256(loader_harness_raw), "Permanent loader runner hash mismatch.")
    generated_loader = evidence(loader_relative + "storage-loader.cpp", loader_binding["generated_source"])
    require(sha256(generated_loader) == loader["generated_sha256"], "Permanent loader generated source hash mismatch.")
    evidence(loader_relative + "compile.log", loader_binding["compile_log"])
    loader_keys = ("loads", "lookups", "GetApi", "GetFeatures", "GetControlDefaults", "unloads")
    loader_expected = {"mismatch": dict.fromkeys(loader_keys, 0), "relative": dict.fromkeys(loader_keys, 0),
        "valid": dict(zip(loader_keys, (1, 6, 1, 1, 1, 0))),
        "unexpected-return": dict(zip(loader_keys, (1, 0, 0, 0, 0, 1)))}
    loader_refs = []
    for case in loader["cases"]:
        name = case["case"]
        log = name + ".log"
        raw = evidence(loader_relative + log)
        path = VALIDATION / loader_relative / log
        loader_refs.append(dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha256(raw)))
        require(case["exit"] == 0 and case["retry_policy"] is True and case["counts"] == loader_expected[name]
            and raw.decode().strip() == case["output"], "Permanent loader raw counts/retry evidence mismatch: " + name)
        words = case["output"].split()
        require(len(words) == 10 and words[0] == name, "Permanent loader output shape mismatch.")
        observed = dict(word.split("=", 1) for word in words[1:])
        require(set(observed) == {*loader_keys, "return", "retry_policy", "result"}
            and {key: int(observed[key]) for key in loader_keys} == loader_expected[name]
            and observed["result"] == "PASS" and observed["retry_policy"] == "1"
            and observed["return"] == ("1" if name == "valid" else "0"), "Permanent loader output contract mismatch.")
    require(loader_refs == loader_binding["case_logs"], "Permanent loader case log references changed.")

    loader_history = storage_closure["reviewer_loader_regression"]
    require(loader_history["green_source_revision"] == PREVIOUS_SOURCE and loader_history["rerun_for_current_revision"] is False,
        "Prior loader GREEN evidence was promoted to the current source.")
    _, immutable_probe_raw = add_ref("reviews/storage/loader-proof/probe.py", loader_history["immutable_probe"])
    require(sha256(immutable_probe_raw) == "efe7f13ec4bb935283a6c99115d47d09c07c090d6c09217d60195843a5f674e0",
        "Independent loader probe source changed.")
    bindings_path = ROOT / loader_history["bindings"]["path"]
    check_ref(loader_history["bindings"], bindings_path, workspace_bytes(bindings_path))
    bindings = json.loads(workspace_bytes(bindings_path))
    require(len(bindings) == 4, "Historical loader binding selection changed.")
    for item in bindings:
        name = item["historical"] if "historical" in item else item["red_report"]
        require(sha256(workspace_bytes(REVIEWS / name)) == item["sha256"], "Historical loader reviewed record changed.")
    before_loader = json.loads(workspace_bytes(REVIEWS / "SOURCE-FREEZE-before-loader-fix.json"))
    require(before_loader["source_base_revision"] == PROFILE_SOURCE
        and json.loads(workspace_bytes(REVIEWS / "FINAL-REVIEW-IDENTITY-before-loader-fix.json"))["approved"] is False,
        "Initial loader review/source state mismatch.")
    for state in ("red", "green"):
        path = ROOT / loader_history[state]["path"]
        raw = workspace_bytes(path)
        check_ref(loader_history[state], path, raw)
        report = json.loads(raw)
        require(report["compile_exit"] == 0 and report["probe_sha256"] == sha256(immutable_probe_raw)
            and report["windows_executed"] is False and report["real_dll_executed"] is False
            and [case["case"] for case in report["cases"]] == loader_names,
            "Immutable loader probe report scope/identity mismatch.")
        require(sha256(workspace_bytes(path.parent / "loader-review.cpp")) == report["generated_sha256"],
            "Immutable loader generated source changed.")
        for case in report["cases"]:
            expected_exit = int(state == "red" and case["case"] in ("mismatch", "relative"))
            require(case["exit"] == expected_exit
                and workspace_bytes(path.parent / (case["case"] + ".log")).decode().strip() == case["output"],
                "Immutable loader RED/GREEN raw case mismatch.")
        if state == "green":
            historical_sources(report["sources"], PREVIOUS_SOURCE)
        else:
            for name, expected in report["sources"].items():
                if name in before_loader["files"]:
                    require(expected == before_loader["files"][name], "Historical uncommitted loader source mismatch.")
                else:
                    historical_sources({name: expected}, PROFILE_SOURCE)

    vulkan_relative = "cpu/runner-temp/release20/ffx-vulkan-query/"
    vulkan = json.loads(evidence(vulkan_relative + "results.json", vulkan_closure["current_cpu"]["report"]))
    vulkan_names = [row["case"] for row in vulkan["cases"]]
    require(vulkan["compile_exit"] == 0 and vulkan["source_ref"] is None and vulkan["asan_ubsan"] is True
        and vulkan["passed"] == vulkan["total"] == len(vulkan_names) == len(set(vulkan_names))
        == vulkan_closure["current_cpu"]["cases"] > 34, "Current Vulkan case membership/status mismatch.")
    require(all(vulkan[key] is False for key in ("leak_sanitizer", "windows_executed", "gpu_executed",
        "vendor_runtime_executed", "production_bodies_changed_by_harness")), "Vulkan test scope changed.")
    current_sources(vulkan["production_sha256"])
    require(vulkan["fixture_sha256"] == sha256(workspace_bytes(REPO / "tests/ffx_vulkan_query20.cpp.in"))
        and vulkan["runner_sha256"] == sha256(workspace_bytes(REPO / "tests/test_ffx_vulkan_query20.py")),
        "Vulkan fixture/runner identity mismatch.")
    require(sha256(evidence(vulkan_relative + "ffx-vulkan-query.cpp")) == vulkan["generated_sha256"],
        "Vulkan generated source hash mismatch.")
    evidence(vulkan_relative + "compile.log")
    for case in vulkan["cases"]:
        require(case["exit_code"] == 0 and case["output"].strip() == "PASS " + case["case"],
            "Vulkan case did not pass: " + case["case"])
        require(evidence(vulkan_relative + safe_name(case["case"] + ".log", ".log")).decode() == case["output"],
            "Vulkan raw output differs: " + case["case"])

    red_dir = ROOT / "continuation20/storage-root-followup"
    red_manifest, _ = add_json("historical-red/storage/MANIFEST.json", red_dir / "MANIFEST.json")
    red, red_raw = add_json("historical-red/storage/RESULT.json", red_dir / "RESULT.json")
    check_ref(storage_closure["historical_red"], red_dir / "RESULT.json", red_raw)
    require(red["source_revision"] == red_manifest["source_revision"] == "7cabb2f48974ce213eb3a78cf9c2fd8dfad9475c"
        and red["source_tree"] == red_manifest["source_tree"] == "4b461b7fdaf33e1ca570855036d7604fad0df491"
        and red["compile_exit"] == 0 and red["run_exit"] == red["expected_divergence_exit"] == 23
        and red["divergence_reproduced"] is True and red["product_failure_proven"] is False,
        "Historical storage divergence identity/scope mismatch.")
    require(set(red_manifest["artifacts_sha256"]) == {"AUDIT.md", "RESULT.json", "reproduce.py",
        "storage-root-probe.cpp", "commands.json", "compile.log", "run.log"}, "Historical storage artifact selection mismatch.")
    for name, expected in red_manifest["artifacts_sha256"].items():
        raw = red_raw if name == "RESULT.json" else add("historical-red/storage/" + name, red_dir / name)
        require(sha256(raw) == expected, "Historical storage artifact hash mismatch: " + name)
    historical_sources({**red["source_sha256"], **red_manifest["additional_audited_source_sha256"]}, red["source_revision"])
    vulkan_red_dir = ROOT / "continuation20/vulkan-query-red"
    vulkan_red = json.loads(workspace_bytes(vulkan_red_dir / "results.json"))
    check_ref(vulkan_closure["historical_red"], vulkan_red_dir / "results.json", workspace_bytes(vulkan_red_dir / "results.json"))
    require(vulkan_red["source_ref"] == PROFILE_SOURCE and vulkan_red["compile_exit"] == 0
        and vulkan_red["passed"] == 7 and vulkan_red["total"] == len(vulkan_red["cases"]) == 34,
        "Historical Vulkan RED status mismatch.")
    require(len({case["case"] for case in vulkan_red["cases"]}) == 34
        and sum(case["exit_code"] == 0 for case in vulkan_red["cases"]) == 7,
        "Historical Vulkan RED membership mismatch.")
    historical_sources(vulkan_red["production_sha256"], PROFILE_SOURCE)
    require(sha256(workspace_bytes(vulkan_red_dir / "ffx-vulkan-query.cpp")) == vulkan_red["generated_sha256"],
        "Historical Vulkan generated source changed.")
    for case in vulkan_red["cases"]:
        require(workspace_bytes(vulkan_red_dir / safe_name(case["case"] + ".log", ".log")).decode() == case["output"],
            "Historical Vulkan case output differs.")
    text_directory("historical-red/vulkan", vulkan_red_dir)

    # Intermediate reviews retain their historical status; only the two final
    # identities above and current frozen-source gates establish acceptance.
    for path in sorted(REVIEWS.iterdir()):
        if path.is_file() and path.suffix in {".md", ".json", ".log"}:
            add("reviews/storage/history/" + path.name, path)
        elif path.is_dir() and not path.is_symlink() and ((path / "results.json").is_file() or (path / "commands.json").is_file()):
            text_directory("reviews/storage/focused/" + path.name, path)
    storage_freeze = json.loads(workspace_bytes(REVIEWS / "SOURCE-FREEZE.json"))
    require(storage_freeze["source_base_revision"] == PROFILE_SOURCE, "Storage handoff baseline mismatch.")
    historical_sources({name: value for name, value in storage_freeze["files"].items() if name != workflow}, PREVIOUS_SOURCE)
    for item in storage_freeze["reports"].values():
        require(sha256(workspace_bytes(PRIOR_REPO / item["path"])) == item["sha256"], "Storage handoff report changed.")
    for item in storage_freeze.get("preserved_prior_reports", {}).values():
        require(sha256(workspace_bytes(PRIOR_REPO / item["path"])) == item["sha256"]
            and item["historical_not_rerun_after_loader_fix"] is True,
            "Historical storage report was changed or promoted to a fresh run.")
    for key in ("projection_continuity", "historical_bindings"):
        item = storage_freeze[key]
        require(sha256(workspace_bytes(PRIOR_REPO / item["path"])) == item["sha256"], "Storage continuity proof changed: " + key)

    vulkan_workflow_dir = ROOT / "continuation20/vulkan-query-workflow"
    text_directory("reviews/vulkan/handoff", vulkan_workflow_dir)
    vulkan_handoff = json.loads(workspace_bytes(vulkan_workflow_dir / "final-manifest.json"))
    require(vulkan_handoff["source_base_revision"] == PROFILE_SOURCE, "Vulkan handoff baseline mismatch.")
    historical_sources({name: value for name, value in vulkan_handoff["files"].items() if name != workflow}, PREVIOUS_SOURCE)
    evidence_directories = set()
    for item in vulkan_handoff["evidence"].values():
        path = Path(item["path"])
        require(sha256(workspace_bytes(path)) == item["sha256"], "Vulkan handoff evidence hash mismatch.")
        if path.parent != vulkan_workflow_dir and path.parent.name.startswith("vulkan-query-"):
            evidence_directories.add(path.parent)
    for directory in sorted(evidence_directories):
        text_directory("reviews/vulkan/history/" + directory.name, directory)

    upstream = validation["upstream_metadata_audit"]
    upstream_dir = ROOT / "continuation20/upstream-audit"
    audit_manifest, audit_manifest_raw = add_json("upstream-audit/MANIFEST.json", upstream_dir / "MANIFEST.json")
    check_ref(upstream["manifest"], upstream_dir / "MANIFEST.json", audit_manifest_raw)
    require(audit_manifest["source_head"] == PROFILE_SOURCE and audit_manifest["source_tree"] == PROFILE_SOURCE_TREE
        and upstream["source_before_local_vulkan_port"] == PROFILE_SOURCE
        and upstream["snapshot_utc"] == audit_manifest["audit_snapshot_at"], "Upstream audit snapshot source mismatch.")
    require(len(audit_manifest["outputs"]) == 4 and {item["path"] for item in audit_manifest["outputs"]}
        == {"AUDIT.md", "RESULT.json", "SDK_CONTRACT.json", "UPSTREAM_9287be.json"}, "Upstream audit output membership mismatch.")
    for item in audit_manifest["outputs"]:
        raw = add("upstream-audit/" + item["path"], upstream_dir / item["path"])
        require(len(raw) == item["bytes"] and sha256(raw) == item["sha256"], "Upstream audit output changed.")
        if item["path"] == "AUDIT.md":
            check_ref(upstream["report"], upstream_dir / item["path"], raw)
    historical_sources({row["path"]: row["sha256"] for row in audit_manifest["local_inputs"]}, PROFILE_SOURCE)

    native_validation = validation["new_native_windows_storage"]
    new_native_path, new_native_raw = add_ref("new-native/FINAL-NATIVE-REVIEW.json", native_validation["report"])
    new_native = json.loads(new_native_raw)
    native_dir = ROOT / "continuation20/storage-native-prepared"
    require(new_native_path == native_dir / "FINAL-NATIVE-REVIEW.json" and new_native["passed"] is True
        and new_native["windows_executed"] is True and new_native["source_subset_only"] is True
        and native_validation["source_subset_only"] is True
        and new_native["source_revision"] == revision and new_native["source_tree"] == tree,
        "New native Windows review source/scope mismatch.")
    require(all(new_native[key] is False for key in ("full_product_executed", "private_host_or_models_executed", "physical_gpu_executed")),
        "Native subset was promoted to full product acceptance.")
    header = "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStorageRoots.h"
    require(new_native["production_files"] == {header: replay_snapshot["files"][header]}, "Native header source identity mismatch.")
    check_ref(storage_closure["native_windows_subset"], new_native_path, new_native_raw)
    require(new_native["evidence"] and len(new_native["evidence"]) == len({row["path"] for row in new_native["evidence"]}),
        "Native evidence is missing or duplicated.")
    native_by_path = {row["path"]: row for row in new_native["evidence"]}
    for item in new_native["evidence"]:
        path = ROOT / item["path"]
        require(path.is_relative_to(native_dir), "Native evidence escaped its preparation root.")
        add_ref("new-native/records/" + path.relative_to(native_dir).as_posix(), item)
    for key in ("results", "source_manifest", "run_receipt", "pre_run_review"):
        require(new_native[key] == native_validation[key] == native_by_path[new_native[key]["path"]],
            "Native result/provenance reference binding mismatch: " + key)
    new_results_path = ROOT / new_native["results"]["path"]
    new_results = json.loads(workspace_bytes(new_results_path))
    new_source_manifest = json.loads(workspace_bytes(ROOT / new_native["source_manifest"]["path"]))
    new_receipt = json.loads(workspace_bytes(ROOT / new_native["run_receipt"]["path"]))
    require(new_results["source_commit"] == new_source_manifest["source_commit"] == revision
        and new_results["source_tree"] == new_source_manifest["source_tree"] == tree,
        "Native raw result/source identity mismatch.")
    require(all(new_results[key] is True for key in ("pass", "source_subset_only", "source_hashes_verified",
        "compile_pass", "native_windows_filesystem_executed")), "Native raw result did not pass.")
    require(all(new_results[key] is False for key in ("private_host_loaded", "model_loaded", "gpu_executed",
        "game_executed", "full_product_executed", "full_product_long_paths_verified")), "Native raw result scope changed.")
    expected_native = new_results["expected_cases"]
    require(len(expected_native) == len(set(expected_native)) == native_validation["cases"] == 20
        and [row["case"] for row in new_results["cases"]] == expected_native,
        "Native twenty-case membership mismatch.")
    for case in new_results["cases"]:
        require(case["exit_code"] == 0 and case["timed_out"] is False and case["pass"] is True,
            "Native case did not pass: " + case["case"])
        jsonl_path = new_results_path.parent / (case["case"] + ".jsonl")
        stderr_path = new_results_path.parent / (case["case"] + ".stderr.log")
        for path in (jsonl_path, stderr_path):
            check_ref(native_by_path[path.relative_to(ROOT).as_posix()], path, workspace_bytes(path))
        events = [json.loads(line) for line in workspace_bytes(jsonl_path).decode().splitlines() if line.startswith("{")]
        final = [row for row in events if row.get("event") == "final"]
        require(len(final) == 1 and final == case["final"] and final[0]["case"] == case["case"] and final[0]["pass"] is True,
            "Native per-case final event binding mismatch.")
        if case["case"] in ("long-exe-path", "long-dll-path"):
            queries = [row for row in events if row.get("event") == "module_query"]
            require(len(queries) == 1 and queries[0]["actual_utf16_units"] > 260
                and queries[0]["callback_calls"] >= 2 and queries[0]["long_path_required"] is True,
                "Native long-path module-query evidence mismatch.")
        if case["case"] == "long-exe-path":
            launches = [row for row in events if row.get("event") == "native_long_exe_launch"]
            child_exits = [row for row in events if row.get("event") == "native_long_exe_exit"]
            require(len(launches) == len(child_exits) == 1 and launches[0]["explicit_application_name"] is True
                and launches[0]["application_utf16_units"] > 260
                and child_exits[0]["wait_succeeded"] is True and child_exits[0]["child_exit_code"] == 0,
                "Native long executable launch/child-exit evidence mismatch.")
    api_run, api_job = new_receipt["run"], new_receipt["job"]
    require(api_run["status"] == api_job["status"] == "completed"
        and api_run["conclusion"] == api_job["conclusion"] == "success"
        and api_run["id"] == api_job["run_id"] == new_native["run_id"] == native_validation["run_id"]
        and api_job["id"] == new_native["job_id"] == native_validation["job_id"]
        and api_run["head_sha"] == new_native["workflow_commit"]
        and api_run["html_url"] == new_native["run_url"] == native_validation["run_url"],
        "Native actual API run/job receipt mismatch.")
    native_frozen = native_dir / "frozen-upload/files/ci/storage-roots-native"
    require(sha256(workspace_bytes(native_frozen / "source-manifest.json")) == new_native["source_manifest"]["sha256"],
        "Retrieved native source manifest differs from frozen input.")
    require(new_source_manifest["source_subset_only"] is True and len(new_source_manifest["source_files"]) == 1,
        "Native source subset selection mismatch.")
    source_file = new_source_manifest["source_files"][0]
    require(source_file["source_path"] == header and source_file["sha256"] == replay_snapshot["files"][header],
        "Native frozen helper mismatch.")
    for item in new_source_manifest["source_files"] + new_source_manifest["harness_files"]:
        path = native_frozen / item["package_path"]
        require(path.is_relative_to(native_frozen), "Native frozen input escaped probe root.")
        raw = add("new-native/probe/" + item["package_path"], path)
        require(sha256(raw) == item["sha256"] and len(raw) == item["bytes"], "Native frozen input hash mismatch.")
    add("new-native/probe/source-manifest.json", native_frozen / "source-manifest.json")
    add("new-native/probe/workflow.yml", native_dir / "frozen-upload/files/.github/workflows/lemmylevni-20-storage-roots.yml")
    pre_run_path = ROOT / new_native["pre_run_review"]["path"]
    pre_run_raw = workspace_bytes(pre_run_path)
    check_ref(new_native["pre_run_review"], pre_run_path, pre_run_raw)
    pre_run = json.loads(pre_run_raw)
    require(pre_run["approved_for_frozen_source_payload_preparation"] is True
        and pre_run["source_revision"] == revision and pre_run["source_tree"] == tree
        and pre_run["production_header_sha256"] == replay_snapshot["files"][header]
        and pre_run["expected_remote_files"] == 8 and pre_run["expected_native_cases"] == 20
        and pre_run["native_windows_executed"] is False and pre_run["remote_write_performed_by_review"] is False,
        "Final native pre-run review source/scope mismatch.")
    input_raw = add("new-native/preparation/REVIEW-INPUT.json", native_dir / "REVIEW-INPUT.json")
    check_ref(pre_run["review_input"], native_dir / "REVIEW-INPUT.json", input_raw)
    review_input = json.loads(input_raw)
    require(review_input["source_commit"] == revision and review_input["source_tree"] == tree
        and review_input["production_header_sha256"] == replay_snapshot["files"][header]
        and review_input["source_clean"] is True
        and len(review_input["files"]) == len({row["path"] for row in review_input["files"]}),
        "Final native preparation manifest source/membership mismatch.")
    reviewed_refs = {}
    for row in review_input["files"]:
        path = native_dir / row["path"]
        require(path.is_relative_to(native_dir) and path.resolve() == path, "Native prepared input escaped its root.")
        raw = workspace_bytes(path)
        require(row == dict(path=path.relative_to(native_dir).as_posix(), bytes=len(raw), sha256=sha256(raw)),
            "Native reviewed preparation input changed.")
        reviewed_refs[path.relative_to(ROOT).as_posix()] = dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha256(raw))
        destination = "/".join("workflow-source" if part == ".github" else part for part in path.relative_to(native_dir).parts)
        add("new-native/preparation/inputs/" + destination, path)
    require(pre_run["reviewed_files"] and all(reviewed_refs[row["path"]] == row for row in pre_run["reviewed_files"]),
        "Native pre-run review does not bind the final preparation inputs.")
    add("new-native/preparation/PREPARE.md", native_dir / "PREPARE.md")
    add("new-native/preparation/build-payload.py", native_dir / "build-payload.py")
    add_native_attempt1_history(native_dir, add)
    add_native_attempt2_history(native_dir, add, revision, tree)

    manifest = dict(schema=1, source_revision=revision, source_tree=tree, prefix=PREFIX,
        scope="Private source checkpoint and bounded test evidence. No product binary, weights, private host, ZIP, or release.",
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


if __name__ == '__main__':
    main()
