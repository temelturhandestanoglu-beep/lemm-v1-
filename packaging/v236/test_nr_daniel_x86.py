#!/usr/bin/env python3
"""Run the shipped PowerShell installer against an inert x86 D3D9 game."""
import argparse
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from test_nr_daniel_install import PROFILE, parse_ini, put_ini

ROOT = Path(__file__).resolve().parents[2]
NEW_REVISION = "e4725475d344b6f0af207fd017bb48e8b6f69158"
OLD_REVISION = "76d3e8527a10703d212be4643746a12925d6f2f2"
CORE = "opennr/OptiScaler.dll"
CARRIER = "OptiScaler/DanielMFG/carrier/amd_fidelityfx_dx12.dll"
# Destination relative to the synthetic game, package member, PE architecture.
BINARIES = [
    ("d3d9.dll", "opennr/x86/d3d9.dll", "x86"),
    ("OptiScaler64/OptiScalerDx9Host.exe", "opennr/x86/OptiScalerDx9Host.exe", "x64"),
    ("OptiScaler64/OptiScaler.dll", CORE, "x64"),
    ("OptiScaler64/MochizukiNrRuntime.dll", "opennr/MochizukiNrRuntime.dll", "x64"),
    ("OptiScaler64/" + CARRIER, "opennr/" + CARRIER, "x64"),
    ("OptiScaler64/" + CARRIER + ".sha256", "opennr/" + CARRIER + ".sha256", None),
]


def self_digest(path):
    import hashlib
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["repo", "previous", "pwsh", "out"]:
        parser.add_argument("--" + name, required=True, type=lambda v: Path(v).resolve())
    parser.add_argument("--current", type=lambda v: Path(v).resolve(),
                        help="Omit only for a previous-package installation/uninstallation preflight.")
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo / "packaging/v236"))
    import build
    import test_nr_companion_install as fixture
    import nr_companion

    require, sha, read = build.require, build.sha, build.read
    require(not args.out.exists() and all(not args.out.is_relative_to(path) for path in
            (ROOT, args.repo, args.previous, *([args.current] if args.current else []))),
            "Output must be fresh and outside the inputs")
    snapshot = build.frozen_source_snapshot(args.repo)
    installer_snapshot = build.frozen_source_snapshot(ROOT)
    require(snapshot["revision"] == NEW_REVISION, "Expected fixed product source")
    previous_snapshot = read(args.previous / nr_companion.BASE_SOURCE_MANIFEST)
    previous = build.package_identity(args.previous, previous_snapshot)
    require(previous["source_revision"] == OLD_REVISION and
            previous["file_inventory_sha256"] == nr_companion.PREVIOUS_COMPANION_TREE_SHA,
            "Old companion inventory is different from the shipped 6154419 package")
    manifests = {args.previous: build.legacy.verify_seal(args.previous)}
    identities = {args.previous: previous}
    if args.current:
        info = read(args.current / 'BUILD-INFO.json')
        require(info['installer_source_revision'] == installer_snapshot['revision'] and
                info['binary_source_revision'] == NEW_REVISION, "Current installer/binary source mismatch")
        require(build.same_json(read(args.current / nr_companion.BASE_SOURCE_MANIFEST), snapshot),
                "New package must carry the exact e472547 source snapshot")
        current = build.package_identity(args.current, snapshot)
        manifests[args.current] = build.legacy.verify_seal(args.current)
        require(manifests[args.current]["source_revision"] == NEW_REVISION and
                current["critical_sha256"] != previous["critical_sha256"] and
                sha(args.current / CORE) != sha(args.previous / CORE), "Expected a distinct hotfix and core")
        identities[args.current] = current
    for package in identities:
        model = package / fixture.MODEL
        require(model.is_file() and model.stat().st_size == fixture.MODEL_SIZE and sha(model) == fixture.MODEL_SHA,
                "Package lacks the exact bundled NR DLL")

    args.out.mkdir(parents=True)
    phases = []
    source_helpers = [Path(inspect.getfile(module)) for module in
                      (build, nr_companion, fixture, fixture.fixtures, fixture.matrix)]
    proof = dict(schema=1, passed=False, scope="full-migration" if args.current else "previous-package-preflight",
                 installer_source_revision=installer_snapshot['revision'],
                 profile_fixture_sha256=sha(Path(inspect.getfile(put_ini))),
                 frozen_source=snapshot["revision"], fixture_sha256=sha(Path(__file__)), helper_sha256={
                     path.relative_to(args.repo).as_posix(): sha(path) for path in source_helpers},
                 powershell=str(args.pwsh), powershell_sha256=sha(args.pwsh),
                 powershell_version=subprocess.check_output([str(args.pwsh), "-NoProfile", "-NonInteractive",
                      "-Command", "$PSVersionTable.PSVersion.ToString()"], text=True).strip(),
                 os=sys.platform, windows_executed=os.name == "nt", synthetic_pe="x86, d3d9.dll import",
                 game_executed=False, gpu_executed=False, neuralhub_executed=False,
                 previous_package_identity=previous, current_package_identity=identities.get(args.current),
                 phases=phases)
    build.write(args.out / "results.json", proof)
    with tempfile.TemporaryDirectory(dir=args.out.parent, prefix="x86-d3d9-transaction-") as tmp:
        sandbox = Path(tmp)
        work_temp = sandbox / "temp"
        work_temp.mkdir()
        game = sandbox / "Game with spaces"
        game.mkdir()
        exe = game / "Game.exe"
        runtime = game / "OptiScaler64"
        protected = {}
        fixture.write_user(game, protected, "Game.exe", fixture.fixtures.pe_bytes(["d3d9.dll"], 0x14C))
        fixture.write_user(game, protected, "save.dat", b"Existing saved game\x00\xff\r\n")
        fixture.add_models(game, protected, "OptiScaler64/DanielMFG/data", "original")
        fixture.write_user(game, protected, "OptiScaler64/DanielMFG/store/settings.ini", b"[Overlay]\r\nToggleKey=255\r\n")

        def transaction(label, installer, action, mode, expected):
            target_script = installer / "installer/h024/install.ps1"
            cmd = [str(args.pwsh), "-NoProfile", "-NonInteractive", "-File", str(target_script),
                   "-Target", str(exe), "-Mode", mode, "-Action", action]
            log = args.out / (label + ".log")
            env = dict(os.environ, TEMP=str(work_temp), TMP=str(work_temp), TMPDIR=str(work_temp),
                       POWERSHELL_TELEMETRY_OPTOUT="1", POWERSHELL_UPDATECHECK="Off",
                       DOTNET_GCHeapHardLimit="0x20000000")
            with log.open("wb") as out:
                proc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, env=env, timeout=600)
            record = dict(phase=label, action=action, mode=mode, installer_sha256=sha(target_script),
                          exit_code=proc.returncode, log=log.name, log_sha256=sha(log))
            phases.append(record)
            build.write(args.out / "results.json", proof)
            require(proc.returncode == 0, "PowerShell failed at " + label)
            fixture.assert_protected(game, protected)
            state = read(game / "lemmylevni-h024-history/state.json")
            record.update(protected_sha256=dict(protected), status=state["status"])
            if expected is None:
                require(state["status"] == "uninstalled" and fixture.matrix.inventory(game) == protected,
                        "Unexpected files or missing protected data after uninstall")
            else:
                identity = identities[expected]
                manifest = {r["path"]: r for r in manifests[expected]["files"]}
                assets = read(runtime / "OptiScaler/h024-assets.json")
                require(state["status"] == "installed" and
                        state["packageHash"] == assets["package_sha256"] == identity["critical_sha256"] and
                        assets["source_revision"] == identity["source_revision"],
                        "Wrong package revision or seal became active")
                values = {}
                for target, source, architecture in BINARIES:
                    row = manifest[source]
                    path = game / target
                    require(path.is_file() and path.stat().st_size == row["bytes"] and
                            sha(path) == row["sha256"], "Wrong installed bytes: " + target)
                    if architecture:
                        require(row.get("architecture") == architecture, "Wrong sealed PE architecture: " + source)
                    values[target] = row["sha256"]
                require((runtime / (CARRIER + ".sha256")).read_text().strip().lower() ==
                        values["OptiScaler64/" + CARRIER], "Carrier sidecar does not match installed adapter")
                record.update(seal=identity["critical_sha256"], binary_source=identity["source_revision"],
                              installed_sha256=values)
            build.write(args.out / "results.json", proof)
            print(label + " passed", flush=True)

        transaction("install-previous", args.previous, "install", "mfg", args.previous)
        user_files = {}
        fixture.configure(runtime, user_files)
        settings = (runtime / "OptiScaler.ini").read_bytes()
        for section, values in PROFILE.items():
            for key, value in values.items():
                settings = put_ini(settings, section, key, value)
        parsed = parse_ini(settings)
        configured_profile = {section: {key: parsed.get(section, {}).get(key) for key in values}
                              for section, values in PROFILE.items()}
        require(configured_profile == PROFILE, "Fixture did not set the complete selected Daniel profile")
        fixture.write_user(runtime, user_files, "OptiScaler.ini", settings)
        configured_ini = args.out / 'configured-daniel.ini'
        configured_ini.write_bytes(settings)
        proof['configured_ini_sha256'] = sha(configured_ini)
        proof['configured_profile'] = configured_profile
        require(proof['configured_ini_sha256'] == user_files['OptiScaler.ini'], "Fixture INI digest differs")
        protected.update({"OptiScaler64/" + name: digest for name, digest in user_files.items()})
        build.write(args.out / "results.json", proof)
        if args.current:
            transaction("update", args.current, "install", "auto", args.current)
            fixture.add_models(game, protected, "OptiScaler64/OptiScaler/PrivateNeuralHub/data", "after-update")
            transaction("rollback", args.current, "rollback", "auto", args.previous)
            transaction("reapply", args.current, "install", "auto", args.current)
        transaction("uninstall", args.current or args.previous, "uninstall", "auto", None)
    for package, original in identities.items():
        source = previous_snapshot if package == args.previous else snapshot
        require(build.same_json(build.package_identity(package, source), original), "Package changed during test")
    require(build.same_json(build.frozen_source_snapshot(ROOT), installer_snapshot) and
            build.same_json(build.frozen_source_snapshot(args.repo), snapshot), "Fixture source changed during test")
    proof["passed"] = True
    build.write(args.out / "results.json", proof)
    print(json.dumps(dict(passed=True, scope=proof["scope"], results_sha256=self_digest(args.out / "results.json"))))


if __name__ == "__main__":
    main()
