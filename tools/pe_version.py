"""Shared fork version resources and strict PE VERSIONINFO verification.

Uses only the standard library. No compiler is run at import time; builders keep
their own command execution, logs and source identity checks.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
import struct


HEADER = 'OptiScaler/resource.h'
HELPER = 'tools/pe_version.py'
TEMPLATE = 'tools/pe-version-resource.rc.in'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_version(repo):
    text = (Path(repo) / HEADER).read_text(encoding='utf-8')
    labels = re.findall(r'^#define VER_FORK_VERSION "([0-9]+\.[0-9]+\.[0-9]+(?:\.[0-9]+)?)"$', text, re.M)
    fixed = re.findall(r'^#define VER_FORK_FILE_VERSION ([0-9]+),\s*([0-9]+),\s*([0-9]+),\s*([0-9]+)$', text, re.M)
    require(len(labels) == len(fixed) == 1, 'Missing or ambiguous fork version')
    numbers = [int(value) for value in fixed[0]]
    require(all(0 <= value <= 65535 for value in numbers)
            and (numbers == [int(value) for value in labels[0].split('.')]
                 or (labels[0].count('.') == 2 and numbers[:3] == [int(value) for value in labels[0].split('.')]
                     and numbers[3] == 0)), 'Fork text and fixed PE version disagree')
    return {'text': labels[0], 'fixed': numbers}


def source_hashes(repo, *templates):
    root = Path(repo).resolve()
    result = {}
    for name in (HEADER, HELPER, *templates):
        path = root / name
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
                'Missing or linked version source: ' + str(name))
        result[str(name)] = sha(path)
    return result


def prepare_resource(repo, out, filename, description, file_type, compiler, includes):
    """Write only build-local RC text; return the exact logged compiler command."""
    root, output = Path(repo).resolve(), Path(out).resolve()
    require(not output.is_relative_to(root), 'Version output must be outside the source tree')
    require(re.fullmatch(r'[A-Za-z0-9_.-]+\.(?:dll|exe)', filename) is not None,
            'Invalid version resource filename')
    require(file_type in ('dll', 'exe') and filename.endswith('.' + file_type), 'Version file type mismatch')
    require(description and all(32 <= ord(c) < 127 and c not in '\\"' for c in description),
            'Version description must be safe ASCII')
    expected = read_version(root)
    template = (root / TEMPLATE).read_text(encoding='utf-8')
    replacements = {'@FILENAME@': filename, '@DESCRIPTION@': description,
                    '@INTERNAL_NAME@': Path(filename).stem, '@FILETYPE@': 'VFT_DLL' if file_type == 'dll' else 'VFT_APP'}
    for token, value in replacements.items():
        require(template.count(token) == 1, 'Version resource token differs: ' + token)
        template = template.replace(token, value)
    output.mkdir(parents=True, exist_ok=True)
    rc, res = output / (filename + '.version.rc'), output / (filename + '.version.res')
    rc.write_text(template, encoding='utf-8')
    command = [str(compiler), '/I' + str(root / 'OptiScaler')]
    command += ['/I' + str(path) for path in includes]
    command += ['/FO' + str(res), '--', str(rc)]
    return {'resource': res, 'command': command, 'expected': expected,
            'source_sha256': source_hashes(root, TEMPLATE), 'generated_rc_sha256': sha(rc)}


def _version_blob(data):
    """Parse the aligned VS_VERSION_INFO tree, rather than searching byte strings."""
    def word(offset):
        require(0 <= offset <= len(data) - 2, 'Truncated version resource')
        return struct.unpack_from('<H', data, offset)[0]

    def block(offset, limit):
        require(offset + 6 <= limit <= len(data), 'Invalid version block boundary')
        length, value_length, kind = struct.unpack_from('<HHH', data, offset)
        end = offset + length
        require(length >= 6 and end <= limit and kind in (0, 1), 'Invalid version block length or type')
        cursor = offset + 6
        start = cursor
        while cursor + 2 <= end and word(cursor):
            cursor += 2
        require(cursor + 2 <= end, 'Unterminated version key')
        key = data[start:cursor].decode('utf-16le')
        cursor = (cursor + 2 + 3) & ~3
        size = value_length * (2 if kind else 1)
        require(cursor + size <= end, 'Version value exceeds block')
        value = data[cursor:cursor + size]
        cursor = (cursor + size + 3) & ~3
        children = []
        while cursor < end:
            require(cursor + 6 <= end, 'Trailing malformed version child')
            child, cursor = block(cursor, end)
            children.append(child)
            cursor = (cursor + 3) & ~3
        return {'key': key, 'kind': kind, 'value': value, 'children': children}, end

    root, end = block(0, len(data))
    # MSVC may round the resource data entry up to an eight-byte boundary;
    # wLength still describes the actual VERSIONINFO tree.
    require(len(data) - end < 8 and not any(data[end:])
            and root['key'] == 'VS_VERSION_INFO' and root['kind'] == 0
            and len(root['value']) == 52, 'Invalid VS_VERSION_INFO root')
    fixed = struct.unpack('<13I', root['value'])
    require(fixed[0] == 0xFEEF04BD and fixed[1] == 0x00010000, 'Invalid fixed version info')
    values = []
    for child in root['children']:
        if child['key'] != 'StringFileInfo':
            continue
        for table in child['children']:
            strings = {}
            for entry in table['children']:
                require(entry['kind'] == 1 and entry['key'] not in strings, 'Duplicate or binary version string')
                strings[entry['key']] = entry['value'].decode('utf-16le').rstrip('\0')
            values.append(strings)
    require(values, 'PE has no version string table')
    return {'file': [fixed[2] >> 16, fixed[2] & 65535, fixed[3] >> 16, fixed[3] & 65535],
            'product': [fixed[4] >> 16, fixed[4] & 65535, fixed[5] >> 16, fixed[5] & 65535],
            'tables': values}


def read_pe(path):
    """Read every RT_VERSION leaf from PE32 or PE32+ with checked RVA bounds."""
    data = Path(path).read_bytes()
    require(len(data) >= 64 and data[:2] == b'MZ', 'Missing PE DOS header')
    pe = struct.unpack_from('<I', data, 60)[0]
    require(64 <= pe <= len(data) - 24 and data[pe:pe + 4] == b'PE\0\0', 'Missing PE signature')
    _, count, _, _, _, optional_size, _ = struct.unpack_from('<HHIIIHH', data, pe + 4)
    optional = pe + 24
    require(optional + optional_size <= len(data) and optional_size >= 2, 'Truncated optional header')
    magic = struct.unpack_from('<H', data, optional)[0]
    require(magic in (0x10B, 0x20B), 'Unknown PE optional header')
    directories = optional + (96 if magic == 0x10B else 112)
    require(directories + 24 <= optional + optional_size
            and struct.unpack_from('<I', data, directories - 4)[0] >= 3, 'PE lacks resource directory')
    rva, resource_size = struct.unpack_from('<II', data, directories + 16)
    require(rva and resource_size >= 16, 'PE lacks VERSIONINFO resources')
    table = optional + optional_size
    require(0 < count <= 96 and table + count * 40 <= len(data), 'Invalid PE section table')
    sections = [struct.unpack_from('<IIII', data, table + n * 40 + 8) for n in range(count)]

    def at(address, size):
        matches = []
        for virtual_size, start, raw_size, raw in sections:
            if start <= address and address + size <= start + max(virtual_size, raw_size):
                delta = address - start
                require(delta + size <= raw_size and raw + delta + size <= len(data), 'PE RVA exceeds raw data')
                matches.append(raw + delta)
        require(len(matches) == 1, 'Unmapped or ambiguous PE resource RVA')
        return matches[0]

    base = at(rva, resource_size)

    def entries(relative):
        require(0 <= relative <= resource_size - 16, 'Resource directory outside resource section')
        named, ids = struct.unpack_from('<HH', data, base + relative + 12)
        total = named + ids
        require(total <= 65535 and relative + 16 + total * 8 <= resource_size, 'Invalid resource entries')
        return [struct.unpack_from('<II', data, base + relative + 16 + n * 8) for n in range(total)]

    types = [target for key, target in entries(0) if key == 16]
    require(len(types) == 1 and types[0] & 0x80000000, 'Missing or duplicate RT_VERSION type')
    versions = []
    for _, names in entries(types[0] & 0x7FFFFFFF):
        require(names & 0x80000000, 'Version resource name is not a directory')
        for _, leaf in entries(names & 0x7FFFFFFF):
            require(not leaf & 0x80000000 and leaf <= resource_size - 16, 'Invalid version resource leaf')
            address, size, _, reserved = struct.unpack_from('<IIII', data, base + leaf)
            require(size >= 6 and reserved == 0, 'Invalid version data entry')
            start = at(address, size)
            versions.append(_version_blob(data[start:start + size]))
    require(versions, 'PE has no VERSIONINFO leaf')
    return versions


def verify_pe(path, expected):
    versions = read_pe(path)
    for version in versions:
        require(version['file'] == version['product'] == expected['fixed'],
                'PE fixed FileVersion/ProductVersion differs: ' + str(path))
        for strings in version['tables']:
            require(strings.get('FileVersion') == strings.get('ProductVersion') == expected['text'],
                    'PE string FileVersion/ProductVersion differs: ' + str(path))
    return {'file_version': expected['fixed'], 'product_version': expected['fixed'],
            'file_version_string': expected['text'], 'product_version_string': expected['text'],
            'resource_count': len(versions), 'verified': True}
