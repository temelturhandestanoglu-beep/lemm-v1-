"""AMD FidelityFX SDK 2.4.0 frame generation for the 1.1.7.x package.

Replaces the packaged FSR Frame Generation 4.0.1 (SDK 2.3.0 build 2740) and its
loader with the signed SDK 2.4.0 build 4555 binaries: FSR Frame Generation
4.0.2, whose swapchain (4.0.0) supports Driver-Assisted Frame Pacing on RX 9000
with Adrenalin 26.10.1+ (selected by the driver, falls back automatically).
The upscaler is already 4.1.2.4555 (SDK 2.4.0) and is unchanged. Export tables
are identical to the replaced files. AMD license: binary redistribution allowed
with the notice. Vulkan (amd_fidelityfx_vk.dll) is unchanged.
"""
import hashlib
from pathlib import Path

ROOT_DIR = 'compat-assets/optiscaler/game/OptiScaler/'
SDK = {'repo': 'https://github.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK', 'tag': 'v2.4.0',
       'commit': '7539ae8b6568ad29ed78a753404351daf3b5cca7', 'path': 'Kits/FidelityFX/signedbin/'}
FILES = {
    'amd_fidelityfx_framegeneration_dx12.dll': {
        'file_version': '4.0.2.4555', 'sha256': 'e6843252f58b0341a0d80f6a20bc0d840643ee95bc48c22cac08745344577bb6',
        'bytes': 29679376, 'git_blob': '445674331676665f18b5acd1b3c8621629cb0e75',
        'previous_sha256': '02297beedd285e822d3a64f314cf00faf378dcec0edc47ff0c4dd71b3a8c2f18', 'previous_version': '4.0.1.2740'},
    'amd_fidelityfx_loader_dx12.dll': {
        'file_version': '2.3.0.4555', 'sha256': 'e2191d3c0828be45eb8affd4e3ec0378f2293adc345b772a7170edcf3b021ecb',
        'bytes': 39184, 'git_blob': 'f1afee09dd3bcded005c722b1e94befb3ee3f9e6',
        'previous_sha256': 'e2d85aa05a9bd9ed8b38935fdf5199372cca6f74c12015143bb6f945ee1608aa', 'previous_version': '2.3.0.2740'},
}
EXPORTS = '95db170d27b292ef6d4c8b7432e4cb4fb4e5a4855d2a2e48a56b7b8eb3c29b0a'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_sdk(folder):
    """Read the pinned signed binaries from a v2.4.0 checkout's signedbin folder."""
    data = {}
    for name, pin in FILES.items():
        path = Path(folder) / name
        require(path.is_file() and not path.is_symlink(), 'FFX SDK file missing or linked: ' + name)
        raw = path.read_bytes()
        require(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'], 'FFX SDK identity differs: ' + name)
        require(pin['file_version'].encode('utf-16le') in raw, 'FFX SDK version resource differs: ' + name)
        data[name] = raw
    return data


def apply(stage, catalog, manifest, info, data, common):
    records = {}
    for name, pin in FILES.items():
        relative = ROOT_DIR + name
        target = Path(stage) / relative
        require(target.is_file() and not target.is_symlink(), 'packaged FFX file missing or linked: ' + name)
        require(common.sha(target) == pin['previous_sha256'], 'packaged FFX file is not the pinned ' + pin['previous_version'])
        target.write_bytes(data[name])
        identity = common.file_identity(target)
        require(identity['sha256'] == pin['sha256'] and identity['architecture'] == 'x64'
                and identity['exports_sha256'] == EXPORTS, 'FFX identity or export table differs: ' + name)
        rows = [r for c in catalog['components'] for r in c.get('files', []) if r.get('source') == relative]
        require(len(rows) >= 1 and all(r.get('path') == 'OptiScaler/' + name for r in rows), 'FFX installer route differs: ' + name)
        for row in rows:
            row.update(identity)
        runtime = [r for r in manifest['runtime'] if r.get('source') == relative]
        require(len(runtime) >= 1 and all(r.get('destination') == 'OptiScaler/' + name for r in runtime), 'FFX manifest route differs: ' + name)
        for row in runtime:
            row['sha256'] = identity['sha256']
        records[name] = dict(file_version=pin['file_version'], sha256=pin['sha256'], bytes=pin['bytes'],
                             previous_version=pin['previous_version'], previous_sha256=pin['previous_sha256'])
    info['ffx_upgrade'] = dict(sdk=SDK, files=records, exports_sha256=EXPORTS, vulkan_unchanged=True,
                               upscaler_unchanged='4.1.2.4555',
                               note='FSR Frame Generation 4.0.2; Driver-Assisted Frame Pacing needs RX 9000 and '
                                    'Adrenalin 26.10.1+, chosen by the driver, automatic fallback otherwise')
    return info['ffx_upgrade']
