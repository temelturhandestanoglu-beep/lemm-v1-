"""Check native carrier coverage for the selected normal and INT4 ACO assets."""
import re
import struct


NETWORK_PREFIXES = ('g_', 'temporal_pre_fp32', 'temporal_post_fp32')
SPIRV_MAGIC = b'\x03\x02\x23\x07'


def read_aliases(path, require):
    aliases = {}
    for line in path.read_text(encoding='ascii').splitlines():
        parts = line.split()
        if not parts:
            continue
        require(len(parts) == 2 and all(re.fullmatch(r'[A-Za-z0-9_.-]+\.spv', item) for item in parts) and
                parts[0] not in aliases, 'Malformed or duplicate ACO alias in ' + str(path))
        aliases[parts[0]] = parts[1]
    return aliases


def network_requirements(path, require):
    data = path.read_bytes()
    require(len(data) >= 20 and len(data) % 4 == 0 and data.startswith(SPIRV_MAGIC),
            'Invalid ACO network SPIR-V: ' + str(path))
    pos = 20
    matrix = standin = False
    while pos < len(data):
        word, = struct.unpack_from('<I', data, pos)
        words, opcode = word >> 16, word & 0xffff
        end = pos + words * 4
        require(words and end <= len(data), 'Invalid ACO network instruction: ' + str(path))
        if opcode == 54:
            break
        if opcode == 17 and words == 2:
            matrix |= struct.unpack_from('<I', data, pos + 4)[0] == 6022
        if opcode == 330:
            name = data[pos + 4:end].partition(b'\0')[0]
            standin |= re.fullmatch(rb'nr-aco-record [0-9a-f]{16}', name) is not None and name[-16:] != b'0000000000000000'
        pos = end
    return matrix, standin


def native_template(data, name, aliases, locked, require):
    # The first pass keeps the kernel's name. Aliases supply the second pass.
    # The exact official alias tables are already pinned by assembly.
    for candidate in (name, aliases.get(name)):
        if not candidate:
            continue
        search = (f'temporal/{candidate}', candidate) if name.startswith('temporal_') else (candidate,)
        for directory in ('aco/shell', 'shaders', 'shaders/temporal'):
            for relative in search:
                key = f'{directory}/{relative}'
                if key in locked:
                    path = data / key
                    with path.open('rb') as stream:
                        require(not path.is_symlink() and stream.read(4) == SPIRV_MAGIC,
                                'Invalid ACO native template: ' + str(path))
                    return True
    return False


def verify_native_templates(data, packaged_files, require):
    prefix = 'dlssnr-amd/'
    locked = {key.removeprefix(prefix) for key in packaged_files if key.startswith(prefix)}
    normal_aliases = 'aco/shell-aliases.txt'
    int4_aliases = 'aco/int4/shell-aliases.txt'
    require({normal_aliases, int4_aliases} <= locked, 'Both ACO alias tables must be in the shipping catalog')
    normal = read_aliases(data / normal_aliases, require)
    int4 = read_aliases(data / int4_aliases, require)
    missing = []
    checked = standins = 0
    for key in sorted(locked):
        sections = key.split('/')
        int4_kernel = key.startswith('aco/int4/shaders/')
        normal_kernel = key.startswith('aco/shaders/') or (
            len(sections) >= 3 and sections[0].startswith('CC_') and sections[1] == 'shaders')
        name = sections[-1]
        if not ((int4_kernel or normal_kernel) and name.startswith(NETWORK_PREFIXES) and name.endswith('.spv')):
            continue
        cooperative, record_standin = network_requirements(data / key, require)
        if record_standin:
            # A verified record reference is its own carrier interface.
            standins += 1
        elif cooperative:
            checked += 1
            if not native_template(data, name, int4 if int4_kernel else normal, locked, require):
                missing.append(key)
    require(not missing, 'Missing native template for ACO cooperative-matrix kernel(s): ' + ', '.join(missing))
    return dict(checked_cooperative_kernels=checked, record_standins=standins)
