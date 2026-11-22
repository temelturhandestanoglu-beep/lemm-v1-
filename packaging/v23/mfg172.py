"""Verify and stage only the pinned MFG 1.7.2 dependency on existing x64 routes."""
import copy
import hashlib
from pathlib import Path
import stat
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
DLL = "mfg/MFGUnlocker.dll"
ROUTES = {
    DLL: "OptiScaler/plugins/MFGUnlocker.asi",
    "mfg/LICENSE.txt": "OptiScaler/plugins/MFGUnlocker-LICENSE.txt",
    "mfg/NOTICE.md": "OptiScaler/plugins/MFGUnlocker-NOTICE.md",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def contract(lock):
    matches = [item for item in lock.get("components", []) if item.get("id") == "mfg"]
    require(len(matches) == 1, "MFG dependency lock must contain exactly one component")
    item = matches[0]
    official = lock.get("official", {}).get("mfg", {})
    assets = [asset for asset in official.get("assets", []) if asset.get("name") == "MFGUnlocker-v1.7.2.zip"]
    require(item.get("version") == item.get("distribution_version") == "1.7.2"
            and item.get("file_version") == "1.7.2.19" and item.get("architecture") == "x64"
            and item.get("upstream_commit") == official.get("source_sha")
            == "d3cf74c23621671a1a5ca4ffbddeb8dc43d5f9f7"
            and official.get("tag") == "v1.7.2" and official.get("prerelease") is False
            and len(assets) == 1, "MFG 1.7.2 source/archive contract differs")
    rows = item.get("package_files", [])
    require(len(rows) == len(ROUTES) and {row["path"] for row in rows} == set(ROUTES),
            "MFG payload paths differ")
    pins = {row["path"]: row for row in rows}
    require(0 < pins[DLL]["bytes"] <= 32 * 1024 * 1024 and 0 < assets[0]["bytes"] <= 16 * 1024 * 1024,
            "MFG payload size exceeds bounded input contract")
    return item, pins, assets[0]


def check_bytes(data, pin, diagnostic):
    require(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"], diagnostic)


def binary_identity(data, item, common):
    with tempfile.TemporaryDirectory(prefix="mfg172-pe-") as temporary:
        path = Path(temporary) / "MFGUnlocker.dll"
        path.write_bytes(data)
        identity = common.file_identity(path)
    require(identity["architecture"] == "x64", "MFG payload must remain x64")
    require(identity["exports_sha256"] == item["exports_sha256"], "MFG export ABI differs")
    return identity


def read_archive(path, lock, common):
    item, pins, archive_pin = contract(lock)
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size == archive_pin["bytes"]
            and common.sha(path) == archive_pin["sha256"], "MFG archive identity differs")
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        require(len(members) == 1 and members[0].filename == "MFGUnlocker.dll",
                "MFG archive must contain exactly one canonical DLL member")
        member = members[0]
        mode = member.external_attr >> 16
        require(not member.is_dir() and not member.flag_bits & 1
                and stat.S_IFMT(mode) in (0, stat.S_IFREG),
                "MFG archive member must be a regular unencrypted file")
        require(member.file_size == pins[DLL]["bytes"], "MFG archive DLL identity size differs")
        with archive.open(member) as stream:
            data = stream.read(pins[DLL]["bytes"] + 1)
    check_bytes(data, pins[DLL], "MFG archive DLL identity differs")
    binary_identity(data, item, common)
    return data


def component(catalog):
    matches = [row for row in catalog.get("components", []) if row.get("id") == "mfg"]
    require(len(matches) == 1, "MFG installer component differs")
    selected = matches[0]
    rows = selected.get("files", [])
    require(len(rows) == len(ROUTES) and {row.get("source") for row in rows} == set(ROUTES)
            and selected.get("abi") == "MFG1.7.0"
            and selected.get("requires") == {"xefg": "XeFG1.3", "xell": "XeLL1.3"},
            "MFG installer route/ABI contract differs")
    for row in rows:
        require(row.get("path") == ROUTES[row["source"]] and row.get("scope") == "runtime"
                and row.get("selector", "") == ""
                and row.get("architecture") == ("x64" if row["source"] == DLL else "data"),
                "MFG installer route or architecture differs")
    return selected


def stage(archive, tree, catalog, manifest, lock, common):
    item, pins, archive_pin = contract(lock)
    selected = component(catalog)
    old = tree / DLL
    require(old.is_file() and not old.is_symlink(), "MFG baseline DLL is missing or linked")
    previous = common.sha(old)
    if archive is None:
        require(old.stat().st_size == pins[DLL]["bytes"] and previous == pins[DLL]["sha256"],
                "Pass --mfg with the pinned official 1.7.2 archive; old DLL cannot be retained")
        data = old.read_bytes()
        binary_identity(data, item, common)
    else:
        data = read_archive(archive, lock, common)
    payloads = {DLL: data}
    for relative in ROUTES:
        if relative == DLL:
            continue
        source = HERE / "notices" / relative
        require(source.is_file() and not source.is_symlink(), "MFG source notice is missing or linked")
        payloads[relative] = source.read_bytes()
        check_bytes(payloads[relative], pins[relative], "MFG source notice identity differs")
    for relative, payload in payloads.items():
        target = tree / relative
        require(not target.is_symlink(), "MFG package path is linked")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        identity = common.file_identity(target)
        row, = [row for row in selected["files"] if row["source"] == relative]
        row.update(identity)
        runtime = [row for row in manifest["runtime"] if row.get("source") == relative]
        require(len(runtime) == 1 and runtime[0].get("destination") == ROUTES[relative],
                "MFG manifest runtime route differs")
        runtime[0]["sha256"] = identity["sha256"]
    selected["version"] = item["version"]
    selected["upstream_verification"] = copy.deepcopy(item)
    return dict(version=item["version"], file_version=item["file_version"], source_commit=item["upstream_commit"],
                archive_sha256=archive_pin["sha256"], archive_bytes=archive_pin["bytes"],
                archive_supplied=archive is not None, previous_sha256=previous,
                dll_sha256=pins[DLL]["sha256"], dll_bytes=pins[DLL]["bytes"], exports_sha256=item["exports_sha256"],
                existing_routes_preserved=True, x86_payload_installed=False,
                experimental_provider_enabled=False, upstream_core_replaced=False)


def verify(tree, catalog, manifest, record, lock, common):
    item, pins, archive_pin = contract(lock)
    selected = component(catalog)
    require(selected.get("version") == "1.7.2" and selected.get("upstream_verification") == item,
            "MFG dependency metadata differs")
    require(isinstance(record, dict) and record.get("version") == "1.7.2"
            and record.get("file_version") == item["file_version"]
            and record.get("source_commit") == item["upstream_commit"]
            and record.get("archive_sha256") == archive_pin["sha256"]
            and record.get("archive_bytes") == archive_pin["bytes"]
            and type(record.get("archive_supplied")) is bool
            and record.get("dll_sha256") == pins[DLL]["sha256"] and record.get("dll_bytes") == pins[DLL]["bytes"]
            and record.get("exports_sha256") == item["exports_sha256"]
            and record.get("existing_routes_preserved") is True
            and all(record.get(key) is False for key in ("x86_payload_installed", "experimental_provider_enabled", "upstream_core_replaced")),
            "MFG dependency receipt differs")
    for relative, pin in pins.items():
        target = tree / relative
        require(target.is_file() and not target.is_symlink() and target.stat().st_size == pin["bytes"]
                and common.sha(target) == pin["sha256"], "MFG payload identity differs: " + relative)
        identity = common.file_identity(target)
        row, = [row for row in selected["files"] if row["source"] == relative]
        require(all(row.get(key) == value for key, value in identity.items()), "MFG catalog identity differs")
        runtime = [row for row in manifest["runtime"] if row.get("source") == relative]
        require(len(runtime) == 1 and runtime[0].get("destination") == ROUTES[relative]
                and runtime[0].get("sha256") == pin["sha256"], "MFG runtime manifest differs")
    binary_identity((tree / DLL).read_bytes(), item, common)
