#!/usr/bin/env python3
"""Assemble a new, complete Mochi-only package from verified pinned inputs.

The original package is read-only. Only files referenced by the preserved
runtime map, local model tools, x86 bridges and common licenses are copied.
The supplied host must be built separately from the reported source revision.
This assembler never claims Windows/GPU verification.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess


def sha(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def safe_relative(value: str) -> str:
    require(isinstance(value, str) and value and '\\' not in value and ':' not in value,
            'Güvenli olmayan paket yolu: ' + str(value))
    path = PurePosixPath(value)
    require(not path.is_absolute() and str(path) == value and
            all(part not in ('', '.', '..') and not part.endswith((' ', '.')) for part in value.split('/')),
            'Güvenli olmayan paket yolu: ' + value)
    return value


def copy(source: Path, destination: Path):
    require(source.is_file() and not source.is_symlink(), 'Kaynak dosya eksik veya bağlantı içeriyor: ' + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    require(sha(source) == sha(destination), 'Kopyalanan dosyanın doğrulaması başarısız: ' + str(destination))


OBSERVER_NAME = 'LemmylevniPresentationObserver.exe'
HELPER_HOST_NAME = 'OptiScalerDx9Host.exe'
HELPER_HOST_SOURCE = 'opennr/x86/' + HELPER_HOST_NAME
HELPER_HOST_LEGACY_SHA256 = 'c098b60feb21242a8940d3715ac80b982dd07a6bf90783ee7d4149bc0eac7dbb'
HELPER_HOST_LEGACY_BYTES = 182272


def helper_host_payload(path, digest, revision):
    """Only an explicit full identity can replace the pinned x64 bridge host."""
    if path is None and digest is None and revision is None:
        return None
    require(path is not None and isinstance(digest, str) and isinstance(revision, str),
            'Yardımcı host için dosya, SHA-256 ve tam kaynak commit kimliği birlikte gereklidir.')
    require(re.fullmatch('[0-9a-fA-F]{64}', digest) and re.fullmatch('[0-9a-f]{40}', revision),
            'Yardımcı host dosya veya kaynak kimliği geçersiz.')
    path = Path(path)
    require(path.name == HELPER_HOST_NAME and path.is_file() and
            not any(parent.is_symlink() for parent in (path, *path.parents)),
            'Yardımcı host adı yanlış, dosya eksik veya yol bağlantı içeriyor.')
    require(64 <= path.stat().st_size <= 64 * 1024 * 1024, 'Yardımcı host boyutu geçersiz.')
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest.lower(), 'Yardımcı host derleme özeti eşleşmiyor.')
    require(data[:2] == b'MZ', 'Yardımcı host PE başlığı geçersiz.')
    offset = struct.unpack_from('<I', data, 60)[0]
    require(offset >= 64 and offset + 26 <= len(data) and data[offset:offset+4] == b'PE\0\0',
            'Yardımcı host PE başlığı geçersiz.')
    machine, count = struct.unpack_from('<HH', data, offset+4)
    optional_size, flags = struct.unpack_from('<HH', data, offset+20)
    require(machine == 0x8664 and not flags & 0x2000 and flags & 2 and
            struct.unpack_from('<H', data, offset+24)[0] == 0x20b,
            'Yardımcı host AMD64 Windows EXE dosyası olmalıdır.')
    table = offset+24+optional_size
    require(1 <= count <= 96 and 112 <= optional_size <= 4096 and table+40*count <= len(data),
            'Yardımcı host PE bölüm tablosu eksik veya geçersiz.')
    image_size, headers = struct.unpack_from('<II', data, offset+24+56)
    directories = struct.unpack_from('<I', data, offset+24+108)[0]
    require(table+40*count <= headers <= len(data) and image_size >= headers and
            directories <= 16 and 112+8*directories <= optional_size,
            'Yardımcı host PE boyutları geçersiz.')
    extents = []
    for index in range(count):
        virtual_size, virtual, raw_size, raw = struct.unpack_from('<4I', data, table+40*index+8)
        span = max(virtual_size, raw_size)
        require((not raw_size or (headers <= raw and raw+raw_size <= len(data))) and
                (not span or (headers <= virtual and virtual+span <= image_size)) and
                not any(span and previous_span and virtual < previous+previous_span and previous < virtual+span
                        for previous, previous_span in extents),
                'Yardımcı host PE bölümü dosya veya görüntü sınırları dışında ya da çakışıyor.')
        extents.append((virtual, span))
    return {'path': HELPER_HOST_NAME, 'source': HELPER_HOST_SOURCE, 'architecture': 'x64',
            'sha256': digest.lower(), 'bytes': len(data), 'source_revision': revision,
            'inherited_pinned_binary': False, 'rebuilt': True}


def observer_payload(path, digest, revision):
    """An absent optional helper never becomes an inherited or claimed payload."""
    if path is None and digest is None and revision is None:
        return {'included': False}
    require(path is not None and isinstance(digest, str) and isinstance(revision, str),
            'Gözlemci için dosya, SHA-256 ve tam kaynak commit kimliği birlikte gereklidir.')
    require(re.fullmatch('[0-9a-fA-F]{64}', digest) and re.fullmatch('[0-9a-f]{40}', revision),
            'Gözlemci dosya veya kaynak kimliği geçersiz.')
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'Gözlemci EXE dosyası eksik veya bağlantı içeriyor.')
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest.lower(), 'Gözlemci derleme özeti eşleşmiyor.')
    require(len(data) >= 64 and data[:2] == b'MZ', 'Gözlemci PE başlığı geçersiz.')
    offset = struct.unpack_from('<I', data, 60)[0]
    require(offset >= 64 and offset + 26 <= len(data) and data[offset:offset+4] == b'PE\0\0',
            'Gözlemci PE başlığı geçersiz.')
    require(struct.unpack_from('<H', data, offset+4)[0] == 0x8664 and
            struct.unpack_from('<H', data, offset+24)[0] == 0x20b and
            not (struct.unpack_from('<H', data, offset+22)[0] & 0x2000),
            'Gözlemci 64 bit Windows EXE dosyası olmalıdır.')
    count = struct.unpack_from('<H', data, offset+6)[0]
    optional_size = struct.unpack_from('<H', data, offset+20)[0]
    table = offset+24+optional_size
    require(1 <= count <= 96 and 112 <= optional_size <= 4096 and table+40*count <= len(data),
            'Gözlemci PE bölüm tablosu eksik veya geçersiz.')
    image_size, headers = struct.unpack_from('<II', data, offset+24+56)
    require(table+40*count <= headers <= len(data) and image_size >= headers,
            'Gözlemci PE boyutları geçersiz.')
    for index in range(count):
        virtual_size, virtual, raw_size, raw = struct.unpack_from('<4I', data, table+40*index+8)
        span = max(virtual_size, raw_size)
        require((not raw_size or (headers <= raw and raw+raw_size <= len(data))) and
                (not span or (headers <= virtual and virtual+span <= image_size)),
                'Gözlemci PE bölümü dosya veya görüntü sınırları dışında.')
    return {'included': True, 'path': OBSERVER_NAME, 'architecture': 'x64',
            'sha256': digest.lower(), 'bytes': len(data), 'source_revision': revision}


def clean_ini(path: Path, host=False, policy=None):
    # ASCII technical keys are edited in a reversible Latin-1 view. Every
    # untouched UTF-8/BOM/comment/newline byte survives this one-time template edit.
    text = path.read_bytes().decode('latin-1').removeprefix('\xef\xbb\xbf')
    if policy is None:
        policy = json.loads((Path(__file__).resolve().parents[1]/'h024/overlay/installer/retired-config.json').read_text())
    require(policy['schema'] == 1, 'Eski ayar temizleme şeması geçersiz.')
    retired_sections = {value.lower() for value in policy['removed_sections']}
    retired_keys = {key.lower(): {value.lower() for value in values} for key,values in policy['sections'].items()}
    retired_prefixes = {key.lower(): tuple(value.lower() for value in values) for key,values in policy['key_prefixes'].items()}
    lines = []
    section = ''
    language = False
    for line in text.splitlines(keepends=True):
        if line.removeprefix('\xef\xbb\xbf').lstrip().startswith((';','#')):
            continue
        match = re.match(r'^(?:\xef\xbb\xbf)?\s*\[([^]]+)\]', line)
        if match:
            section = match.group(1).lower()
            if host and section == 'menu':
                require(not language, 'Şablonda birden fazla menü bölümü var.')
                lines.append(line)
                if not line.endswith('\n'):
                    lines.append('\n')
                lines.append('Language=tr\n')
                language = True
                continue
        if host:
            if section in retired_sections:
                continue
            key = re.match(r'\s*([^=;#]+?)\s*=',line)
            if key and (key[1].strip().lower() in retired_keys.get(section,set()) or
                        key[1].strip().lower().startswith(retired_prefixes.get(section,()))):
                continue
        if host and section == 'dlssnr' and re.match(r'\s*NrBackend\s*=', line, re.I):
            line = 'NrBackend=mochizuki\n'
        if host and section == 'menu' and re.match(r'\s*Language\s*=', line, re.I):
            continue
        lines.append(line)
    if host and not language:
        lines.append('\n[Menu]\nLanguage=tr\n')
    header='; Lemmylevni 1.1 — Türkçe kurulum şablonu.\n; Teknik ayar adları korunur; açıklamalar için KULLANIM.md dosyasını okuyun.\n\n'
    body=''.join(lines).lstrip('\r\n')
    path.write_bytes(header.encode('utf-8')+body.encode('latin-1'))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def pe_exports_digest(path):
    """Fingerprint names and ordinals, independently of relocated code RVAs."""
    data = path.read_bytes()
    require(data[:2] == b'MZ', 'PE imzası bulunamadı: ' + str(path))
    offset = struct.unpack_from('<I', data, 60)[0]
    require(data[offset:offset+4] == b'PE\0\0', 'PE başlığı geçersiz.')
    count = struct.unpack_from('<H', data, offset+6)[0]
    optional_size = struct.unpack_from('<H', data, offset+20)[0]
    optional = offset+24
    magic = struct.unpack_from('<H', data, optional)[0]
    base = 96 if magic == 0x10b else 112
    header_bytes = struct.unpack_from('<I', data, optional+60)[0]
    sections = []
    for index in range(count):
        section = optional+optional_size+40*index
        virtual_size, virtual, raw_size, raw = struct.unpack_from('<4I', data, section+8)
        sections.append((virtual, max(virtual_size, raw_size), raw, raw_size))

    def at(rva, length):
        if rva < header_bytes and rva+length <= min(header_bytes, len(data)):
            return rva
        for virtual, span, raw, size in sections:
            if virtual <= rva < virtual+span and rva-virtual+length <= size and raw+rva-virtual+length <= len(data):
                return raw+rva-virtual
        raise RuntimeError('PE dışa aktarma adresi dosya dışında.')

    def string(rva):
        result = bytearray()
        for index in range(4096):
            value = data[at(rva+index, 1)]
            if value == 0:
                return result.decode('ascii')
            require(32 <= value < 127, 'PE dışa aktarma adı geçersiz.')
            result.append(value)
        raise RuntimeError('PE dışa aktarma adı sonlandırılmamış.')

    rva, size = struct.unpack_from('<II', data, optional+base)
    records = []
    if rva:
        values = struct.unpack_from('<IIHH7I', data, at(rva, 40))
        ordinal_base, functions, names, function_rva, name_rva, ordinal_rva = values[5:]
        require(functions <= 65536 and names <= functions, 'PE dışa aktarma tablosu çok büyük.')
        by_ordinal = {}
        for index in range(names):
            name = string(struct.unpack_from('<I', data, at(name_rva+index*4, 4))[0])
            ordinal = struct.unpack_from('<H', data, at(ordinal_rva+index*2, 2))[0]
            require(ordinal < functions, 'PE dışa aktarma sırası geçersiz.')
            by_ordinal.setdefault(ordinal, []).append(name)
        for index in range(functions):
            address = struct.unpack_from('<I', data, at(function_rva+index*4, 4))[0]
            if address:
                for name in sorted(by_ordinal.get(index, [''])):
                    records.append(f'{ordinal_base+index}\t{name}\n')
    return hashlib.sha256(''.join(records).encode()).hexdigest()


def validate_x86_transport(stage, helper=None):
    """Proxy DLL pins never change; a rebuilt helper needs its own full identity."""
    pins = (
        ('d3d9.dll', 180224, '288f10191451d94c669734de587df75286a01434819328893afed0b7aa2986b3', 0x14c, 0x10b, True),
        ('dxgi.dll', 185344, '019bb6f3c551fe7221fa9a647332a2797f9683080c7bb8927b63cc212fc3d9a3', 0x14c, 0x10b, True),
        ('opengl32.dll', 204800, 'd8801e755034c7203d78cc2a9519356b794555bdac3fd9854f26703a1137294d', 0x14c, 0x10b, True),
        (HELPER_HOST_NAME, helper['bytes'] if helper else HELPER_HOST_LEGACY_BYTES,
         helper['sha256'] if helper else HELPER_HOST_LEGACY_SHA256, 0x8664, 0x20b, False),
    )
    records = []
    for name, size, digest, machine, magic, is_dll in pins:
        relative = 'opennr/x86/' + name
        path = Path(stage) / relative
        if name == HELPER_HOST_NAME and helper:
            checked = helper_host_payload(path, helper.get('sha256'), helper.get('source_revision'))
            require(checked == helper, 'Yardımcı host hazırlama kimliği veya sabit yerleşimi değişti.')
        if path.is_symlink() or not path.is_file() or path.stat().st_size != size or sha(path) != digest:
            raise SystemExit('Unapproved x86 bridge payload: ' + relative)
        data = path.read_bytes()
        offset = struct.unpack_from('<I', data, 60)[0]
        if (data[:2] != b'MZ' or offset < 64 or offset + 26 > len(data)
                or data[offset:offset+4] != b'PE\0\0'
                or struct.unpack_from('<H', data, offset+4)[0] != machine
                or struct.unpack_from('<H', data, offset+24)[0] != magic
                or bool(struct.unpack_from('<H', data, offset+22)[0] & 0x2000) != is_dll):
            raise SystemExit('Wrong x86 bridge PE role: ' + relative)
        record = {'path': relative, 'bytes': size, 'sha256': digest,
                        'machine': 'I386' if machine == 0x14c else 'AMD64',
                        'role': 'game-proxy' if is_dll else 'helper-process',
                        'inherited_pinned_binary': not (name == HELPER_HOST_NAME and helper)}
        if name == HELPER_HOST_NAME:
            record['source_revision'] = helper['source_revision'] if helper else None
        records.append(record)
    return records

def component_catalog(stage, runtime_rows, metadata):
    language = json.loads((stage/'installer/tr-TR.json').read_text(encoding='utf-8-sig'))
    definitions = {
        'core': ('OptiScaler çekirdeği', '1.1', 'L11Core1', {'mochi': 'Mochi1', 'xefg': 'XeFG1.3', 'xell': 'XeLL1.3'}),
        'mochi': ('Mochizuki çalışma zamanı', '0.0.8.1-lemmylevni', 'Mochi1', {'core': 'L11Core1'}),
        'mfg': ('MFG Unlocker', '1.7.0', 'MFG1.7.0', {'xefg': 'XeFG1.3', 'xell': 'XeLL1.3'}),
        'xefg': ('XeFG SDK', '1.3.1.78', 'XeFG1.3', {'core': 'L11Core1'}),
        'xell': ('XeLL SDK', '1.3.2.10', 'XeLL1.3', {'core': 'L11Core1'}),
        'models': ('Sinir ağı modelleri', '310.8-pinned', 'PinnedModels3108', {'mochi': 'Mochi1'}),
        'bridges': ('32 bit oyun köprüleri', '1.0-pinned', 'Bridge1', {'core': 'L11Core1'}),
        'observer': ('Sunum gözlemcisi', '1.1', 'PresentationObserver1', {'core': 'L11Core1'}),
        'openrr': ('OpenRR isteğe bağlı modülü', '0', 'Unsupported', {}),
    }
    components = {key: {'id': key, 'name': language['component.'+key], 'version': value[1], 'abi': value[2],
                        'requires': value[3], 'files': [], 'supported': key != 'openrr'}
                  for key, value in definitions.items()}
    components['observer']['optional'] = True
    if metadata.get('helper_host'):
        components['bridges']['helper_host'] = metadata['helper_host']
        if metadata['helper_host']['rebuilt']:
            components['bridges']['version'] = '1.1-helper'

    def add(component, path, source, scope='runtime', selector=''):
        file = stage / source
        extension = file.suffix.lower()
        architecture = 'data'
        exports = ''
        if extension in ('.dll', '.exe', '.asi'):
            data = file.read_bytes()
            pe = struct.unpack_from('<I', data, 60)[0]
            machine = struct.unpack_from('<H', data, pe+4)[0]
            require(machine in (0x14c,0x8664), 'Paket bileşeninin PE mimarisi desteklenmiyor: '+source)
            is_dll = bool(struct.unpack_from('<H',data,pe+22)[0] & 0x2000)
            require(is_dll == (extension in ('.dll','.asi')), 'Paket bileşeninin DLL/EXE rolü yanlış: '+source)
            architecture = 'x86' if machine == 0x14c else 'x64'
            exports = pe_exports_digest(file)
        components[component]['files'].append({'scope': scope, 'path': path, 'source': source,
            'sha256': sha(file), 'bytes': file.stat().st_size, 'architecture': architecture,
            'exports_sha256': exports, 'selector': selector})

    add('core', '@host', 'opennr/OptiScaler.dll')
    for target, digest, source in runtime_rows:
        if target == OBSERVER_NAME:
            component = 'observer'
        elif target == 'OptiScaler/libxess_fg.dll':
            component = 'xefg'
        elif target == 'OptiScaler/libxell.dll':
            component = 'xell'
        elif target.startswith('OptiScaler/plugins/MFGUnlocker'):
            component = 'mfg'
        elif target == 'MochizukiNrRuntime.dll' or target.startswith('dlssnr-amd/'):
            component = 'mochi'
        else:
            component = 'core'
        add(component, target, source)
    for name in ('d3d9.dll', 'dxgi.dll', 'opengl32.dll'):
        add('bridges', name, 'opennr/x86/' + name, scope='game', selector=name)
    add('bridges', 'OptiScalerDx9Host.exe', 'opennr/x86/OptiScalerDx9Host.exe', selector='x86')
    return {'schema': 1, 'product': 'Lemmylevni', 'series': '1.1',
            'source_revision': metadata['source_revision'], 'components': list(components.values())}


def manifest(stage):
    critical = stage / 'installer/critical-files.txt'
    rows = []
    seen = set()
    for file in sorted(stage.rglob('*')):
        require(not file.is_symlink(), 'Paket bağlantı içeriyor: ' + str(file))
        if not file.is_file() or file == critical:
            continue
        relative = safe_relative(file.relative_to(stage).as_posix())
        require(relative.casefold() not in seen, 'Paket dosya adları çakışıyor: ' + relative)
        seen.add(relative.casefold())
        rows.append(sha(file) + '\t' + relative)
    critical.parent.mkdir(parents=True, exist_ok=True)
    critical.write_text('\n'.join(rows) + '\n', encoding='utf-8')
    return len(rows)


def build(args):
    source = args.source.resolve()
    baseline = args.baseline.resolve()
    stage = args.stage.resolve()
    host = args.host.resolve()
    runtime = args.runtime.resolve() if args.runtime else baseline / 'opennr/MochizukiNrRuntime.dll'
    observer = observer_payload(args.observer, args.observer_sha256, args.observer_revision)
    helper = helper_host_payload(getattr(args, 'helper_host', None), getattr(args, 'helper_host_sha256', None),
                                 getattr(args, 'helper_host_revision', None))
    require(not stage.exists(), 'Hazırlama klasörü yeni olmalıdır; mevcut paket değiştirilmedi.')
    require(host.is_file(), 'Derlenmiş OptiScaler DLL dosyası bulunamadı.')
    require(runtime.is_file(), 'Mochizuki çalışma zamanı DLL dosyası bulunamadı.')
    if args.host_sha256:
        require(sha(host) == args.host_sha256.lower(), 'OptiScaler derleme özeti eşleşmiyor.')
    if args.runtime_sha256:
        require(sha(runtime) == args.runtime_sha256.lower(), 'Mochizuki derleme özeti eşleşmiyor.')
    baseline_manifest = baseline / 'installer/critical-files.txt'
    trusted = {}
    for line in baseline_manifest.read_text(encoding='utf-8-sig').splitlines():
        if not line or line.startswith('#'):
            continue
        digest, relative = line.split('\t')
        safe_relative(relative)
        require(re.fullmatch('[0-9a-fA-F]{64}', digest) and relative.casefold() not in trusted,
                'Temel paketin dosya listesi geçersiz.')
        trusted[relative.casefold()] = digest.lower()

    def from_baseline(relative):
        safe_relative(relative)
        file = baseline / relative
        require(sha(file) == trusted.get(relative.casefold()), 'Temel paket dosyası doğrulanamadı: ' + relative)
        copy(file, stage / relative)

    original_rows = []
    for line in (baseline / 'installer/runtime-files.txt').read_text(encoding='utf-8-sig').splitlines():
        if not line or line.startswith('#'):
            continue
        target, digest, relative = line.split('\t')
        safe_relative(target); safe_relative(relative)
        original_rows.append((target, digest.lower(), relative))
    rows = []
    retired = []
    for target, digest, relative in original_rows:
        # The helper must be explicitly built and identified for this package.
        # Never silently inherit an old optional executable from the baseline.
        if target.casefold() == OBSERVER_NAME.casefold() or relative.casefold() == ('opennr/' + OBSERVER_NAME).casefold():
            continue
        if target.startswith('OptiScaler/NeuralHub09Present/'):
            retired.append(target)
            continue
        require(not re.search(r'(daniel|neuralhub)', target + '/' + relative, re.I),
                'Emekliye ayrılan motor çalışma zamanı eşleştirmesinde kaldı: ' + target)
        from_baseline(relative)
        require(sha(stage / relative) == digest, 'Çalışma zamanı dosyasının özeti eşleşmiyor: ' + relative)
        if relative == 'opennr/MochizukiNrRuntime.dll' and args.runtime:
            copy(runtime, stage / relative)
            digest = sha(runtime)
        rows.append((target, digest, relative))
    if observer['included']:
        relative = 'opennr/' + OBSERVER_NAME
        copy(args.observer, stage / relative)
        require(sha(stage / relative) == observer['sha256'], 'Gözlemci dosyası hazırlama sırasında değişti.')
        rows.append((OBSERVER_NAME, observer['sha256'], relative))
    baseline_info = json.loads((baseline / 'BUILD-INFO.json').read_text(encoding='utf-8-sig'))
    require(len(retired) == 1 or (not retired and baseline_info.get('product_version') == '1.1'),
            'Temel paket doğrulanmış 1.0 geçiş paketi veya 1.1 çalışma zamanı paketi olmalıdır.')
    for relative in ('opennr/OptiScaler.ini', 'opennr/dlssnr-amd.ini'):
        from_baseline(relative)
    retired_policy=json.loads((source/'packaging/h024/overlay/installer/retired-config.json').read_text())
    clean_ini(stage / 'opennr/OptiScaler.ini', host=True, policy=retired_policy)
    clean_ini(stage / 'opennr/dlssnr-amd.ini', policy=retired_policy)
    for name in ('d3d9.dll', 'dxgi.dll', 'opengl32.dll'):
        from_baseline('opennr/x86/' + name)
    if helper:
        copy(args.helper_host, stage / HELPER_HOST_SOURCE)
    else:
        from_baseline(HELPER_HOST_SOURCE)
    for file in sorted((baseline / 'compat-model-tools').rglob('*')):
        if file.is_file():
            from_baseline(file.relative_to(baseline).as_posix())
    copy(host, stage / 'opennr/OptiScaler.dll')
    # Keep upstream notices verbatim; they are legal records, not UI strings.
    for file in sorted((source / 'Licenses').rglob('*')):
        if file.is_file():
            copy(file, stage / 'Licenses' / file.relative_to(source / 'Licenses'))
    copy(source / 'LICENSE', stage / 'Licenses/Lemmylevni_LICENSE.txt')
    common = source / 'packaging/h024/overlay'
    for relative in ('installer/modern.ps1', 'installer/common.ps1', 'installer/tr.ps1', 'installer/tr-TR.json', 'installer/retired-config.json', 'KUR.bat', 'GERI-AL.bat', 'KALDIR.bat'):
        copy(common / relative, stage / relative)
    for file in sorted((common / 'installer/h024').rglob('*')):
        if file.is_file():
            copy(file, stage / file.relative_to(common))
    overlay = source / 'packaging/v11/overlay'
    if overlay.exists():
        for file in sorted(overlay.rglob('*')):
            if file.is_file():
                copy(file, stage / file.relative_to(overlay))
    map_file = stage / 'installer/runtime-files.txt'
    map_file.write_text('# Lemmylevni 1.1 çalışma zamanı: hedef / SHA-256 / kaynak\n' +
                        ''.join('\t'.join(row) + '\n' for row in rows), encoding='utf-8')
    # The release assembler reuses the established exact bridge pin contract.
    transports = validate_x86_transport(stage, helper)
    if helper is None:
        helper = {'path': HELPER_HOST_NAME, 'source': HELPER_HOST_SOURCE, 'architecture': 'x64',
                  'sha256': HELPER_HOST_LEGACY_SHA256, 'bytes': HELPER_HOST_LEGACY_BYTES,
                  'source_revision': None, 'inherited_pinned_binary': True, 'rebuilt': False}
    with (source / 'packaging/h024/int4-auxiliary-allowlist.tsv').open() as stream:
        auxiliary = {row['package_path']: (int(row['bytes']), row['sha256']) for row in csv.DictReader(stream, delimiter='\t')}
    for file in stage.rglob('*'):
        if not file.is_file():
            continue
        relative = file.relative_to(stage).as_posix()
        if file.suffix.lower() == '.bin':
            require(auxiliary.get(relative) == (file.stat().st_size, sha(file)),
                    'Dağıtılamayan model veya doğrulanmamış ikili veri: ' + relative)
        require(file.name.lower() not in {'neuralhub_host.dll', 'nvngx_dlssnr.dll'} and
                not re.match(r'dlssnr_amd_(?:pass[1-3]|present|host)', file.name, re.I) and
                not re.fullmatch(r'nr-[0-9a-f]{64}\.dll', file.name, re.I) and
                file.suffix.lower() not in {'.onnx', '.safetensors', '.gguf', '.pt', '.pth'},
                'Dağıtılamayan sağlayıcı veya model dosyası: ' + relative)
    revision = args.host_revision
    metadata = {'schema': 1, 'product': 'Lemmylevni 1.1', 'product_version': '1.1',
                'delivery_type': 'development',
                'source_revision': revision, 'host_sha256': sha(host),
                'mochi_runtime_sha256': sha(stage / 'opennr/MochizukiNrRuntime.dll'),
                'mochi_runtime_source_revision': args.runtime_revision,
                'mfg_unlocker_version': '1.7.0', 'mfg_unlocker_sha256': sha(stage / 'mfg/MFGUnlocker.dll'),
                'base_package_manifest_sha256': sha(baseline_manifest),
                'runtime_rows': len(rows), 'retired_runtime_targets': retired,
                'presentation_observer': observer,
                'helper_host': helper,
                'x86_transport': transports, 'model_weights_included': False,
                'native_host_build_required': bool(args.test_stage),
                'windows_gpu_verified': False, 'fps_gain_verified': False,
                'test_stage': bool(args.test_stage)}
    write_json(stage / 'BUILD-INFO.json', metadata)
    write_json(stage / 'installer/h024/payload.json', metadata)
    write_json(stage / 'installer/components.json', component_catalog(stage, rows, metadata))
    count = manifest(stage)
    print(json.dumps({'stage': str(stage), 'files': count + 1, 'runtime_rows': len(rows),
                      'host_sha256': sha(host), 'test_stage': bool(args.test_stage)}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--host', required=True, type=Path)
    parser.add_argument('--host-revision', required=True)
    parser.add_argument('--host-sha256')
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--runtime-revision', default='v0.0.8.1 + korunan Mochi değişiklikleri')
    parser.add_argument('--runtime-sha256')
    parser.add_argument('--observer', type=Path)
    parser.add_argument('--observer-sha256')
    parser.add_argument('--observer-revision')
    parser.add_argument('--helper-host', type=Path)
    parser.add_argument('--helper-host-sha256')
    parser.add_argument('--helper-host-revision')
    parser.add_argument('--stage', required=True, type=Path)
    parser.add_argument('--test-stage', action='store_true')
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.host_revision), 'Tam kaynak commit kimliği gereklidir.')
    build(args)


if __name__ == '__main__':
    main()
