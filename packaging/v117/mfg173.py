"""MFG Unlocker 1.7.3 for the 1.1.7.x package: verify the official archive and
replace the inherited 1.7.2 DLL on its existing x64 route.

Only mfg/MFGUnlocker.dll changes. LICENSE and NOTICE of v1.7.3 are byte
identical to the packaged ones; the export table is unchanged (same ABI label),
so the installer route OptiScaler/plugins/MFGUnlocker.asi is kept.
"""
import copy
import hashlib
import stat
import zipfile
from pathlib import Path

DLL = 'mfg/MFGUnlocker.dll'
ROUTE = 'OptiScaler/plugins/MFGUnlocker.asi'
PIN = {
    'version': '1.7.3', 'file_version': '1.7.3.5', 'tag': 'v1.7.3',
    'upstream_commit': '753953773d4925bece82f92f191d0747b9973105',
    'published_at': '2026-12-03T06:29:41Z',
    'archive_name': 'MFGUnlocker-v1.7.3.zip',
    'archive_url': 'https://github.com/dashdogy/MFG-Unlocker/releases/download/v1.7.3/MFGUnlocker-v1.7.3.zip',
    'archive_sha256': '004a22747fd00aa0ea906b5d9a6f2f7ef35578631b7f3849da73cba811cd1222', 'archive_bytes': 5365303,
    'sums_sha256': 'dbef1b48ca4164c56b2599dedade8c46b48e5854aa0c41d4eb2ca03855588a64', 'sums_bytes': 171,
    'dll_sha256': 'ae31d1d40ad47c017e7a61c94b40ee828475ebc544bf4a84711c70b7fa46db7c', 'dll_bytes': 15880704,
    'exports_sha256': '1f831c9ceee70c9ac6fe2abbce4b89e1b48290d19810ddf27dd12542ebb4a198',
}
PREVIOUS = {'version': '1.7.2', 'dll_sha256': 'a9b1c01727fa72763bef8f604e44ec165ce1c98272de00719572b766a11cf28f'}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_archive(path):
    """Return the DLL bytes of the pinned official archive, or fail closed."""
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'MFG 1.7.3 archive missing or linked')
    raw = path.read_bytes()
    require(len(raw) == PIN['archive_bytes'] and sha(raw) == PIN['archive_sha256'], 'MFG 1.7.3 archive identity differs')
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        require(len(members) == 1 and members[0].filename == 'MFGUnlocker.dll', 'MFG archive must hold exactly MFGUnlocker.dll')
        member = members[0]
        require(not member.is_dir() and not member.flag_bits & 1
                and stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG), 'MFG archive member must be a plain file')
        require(member.file_size == PIN['dll_bytes'], 'MFG DLL size differs')
        data = archive.read(member)
    require(len(data) == PIN['dll_bytes'] and sha(data) == PIN['dll_sha256'], 'MFG DLL identity differs')
    require(PIN['file_version'].encode('utf-16le') in data, 'MFG DLL version resource differs')
    return data


def apply(stage, catalog, manifest, info, data, common):
    """Write the DLL and update every package record that pins it."""
    target = Path(stage) / DLL
    require(target.is_file() and not target.is_symlink(), 'inherited MFG DLL missing or linked')
    require(common.sha(target) == PREVIOUS['dll_sha256'], 'inherited MFG DLL is not the pinned 1.7.2')
    target.write_bytes(data)
    identity = common.file_identity(target)
    require(identity['sha256'] == PIN['dll_sha256'] and identity['architecture'] == 'x64'
            and identity['exports_sha256'] == PIN['exports_sha256'], 'MFG DLL identity or export ABI differs')
    component, = [c for c in catalog['components'] if c.get('id') == 'mfg']
    row, = [r for r in component['files'] if r.get('source') == DLL]
    require(row.get('path') == ROUTE and row.get('scope') == 'runtime', 'MFG installer route differs')
    row.update(identity)
    component['version'] = PIN['version']
    runtime, = [r for r in manifest['runtime'] if r.get('source') == DLL]
    require(runtime.get('destination') == ROUTE, 'MFG manifest route differs')
    runtime['sha256'] = identity['sha256']
    upstream, = [c for c in info['upstream']['components'] if c.get('id') == 'mfg']
    upstream.update(version=PIN['version'], distribution_version=PIN['version'], file_version=PIN['file_version'],
                    upstream_commit=PIN['upstream_commit'],
                    source_url='https://github.com/dashdogy/MFG-Unlocker/tree/' + PIN['upstream_commit'],
                    decision='1.1.7.1: official 1.7.3 DLL on the existing x64 route (fixes the 1.7.2 XeMFG count '
                             'stuck at 2x); customized OptiScaler core and defaults kept')
    pin_row, = [p for p in upstream['package_files'] if p['path'] == DLL]
    pin_row.update(sha256=PIN['dll_sha256'], bytes=PIN['dll_bytes'])
    for legal in upstream.get('legal_verification', []):
        legal['version'] = PIN['version']
        legal['upstream_commit'] = PIN['upstream_commit']
    official = info['upstream']['official']['mfg']
    official.update(tag=PIN['tag'], published_at=PIN['published_at'], prerelease=False,
                    release_url='https://github.com/dashdogy/MFG-Unlocker/releases/tag/' + PIN['tag'],
                    source_sha=PIN['upstream_commit'], dll_sha256=PIN['dll_sha256'], dll_version=PIN['file_version'],
                    assets=[{'name': PIN['archive_name'], 'bytes': PIN['archive_bytes'], 'sha256': PIN['archive_sha256'],
                             'url': PIN['archive_url']},
                            {'name': 'SHA256SUMS.txt', 'bytes': PIN['sums_bytes'], 'sha256': PIN['sums_sha256'],
                             'url': PIN['archive_url'].replace(PIN['archive_name'], 'SHA256SUMS.txt')}])
    official.pop('api_url', None)
    previous = copy.deepcopy(info.get('mfg_upgrade', {}))
    info['mfg_upgrade'] = dict(version=PIN['version'], file_version=PIN['file_version'], source_commit=PIN['upstream_commit'],
                               archive_sha256=PIN['archive_sha256'], archive_bytes=PIN['archive_bytes'], archive_supplied=True,
                               previous_sha256=PREVIOUS['dll_sha256'], previous_version=PREVIOUS['version'],
                               dll_sha256=PIN['dll_sha256'], dll_bytes=PIN['dll_bytes'],
                               exports_sha256=PIN['exports_sha256'], existing_routes_preserved=True,
                               x86_payload_installed=False, experimental_provider_enabled=False,
                               upstream_core_replaced=False, previous_record=previous)
    info['inherited_components']['mfg'] = {'version': PIN['version'], 'source_revision': PIN['upstream_commit'],
                                           'replaced_in': '1.1.7.1'}
    return info['mfg_upgrade']
