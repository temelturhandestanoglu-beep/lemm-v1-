"""Parser-only PE and private model material for filesystem tests.
No provider, graphics API, GPU or game is executed by these fixtures.
"""
import struct

PINS = {
    "provider": "43e4a7ee47e975a8f756b614b75ba5a0f42239d5fcdd036c31a01cf96b9a4f06",
    "small": "7e966e2639dbec6596aa0bac3b8761137d2c40ca8cb4aca30df7ca10043c6e33",
    "classic": "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd",
    "int4": "22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c",
    "extractor": "a710f1e405ccb9de8331cb4ec0e8f037dff316d707b5102fc1667dd02c4cba79",
    "converter": "4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580",
}
# Literal values are shared only by the private native-tool fixtures below.
MATERIAL = {name: ("H025 PRIVATE MATERIAL " + name + "\n").encode()
            for name in ("provider", "small", "classic", "int4", "model")}

BOUNDARY = r'''
# PRIVATE TEST COPY ONLY: exact material digests under this test's owned root.
$script:H025Root=[IO.Path]::GetFullPath($env:H025_TEST_ROOT).TrimEnd('/','\')
$script:H025Pins=@{}
$pinRows=Get-Content -LiteralPath (Join-Path $script:H025Root 'material-pins.json') -Raw|ConvertFrom-Json
foreach($row in $pinRows){$script:H025Pins[$row.actual]=$row.pinned}
function H024-Hash([string]$Path){
 $actual=(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
 $full=[IO.Path]::GetFullPath($Path)
 if($full.StartsWith($script:H025Root+[IO.Path]::DirectorySeparatorChar,[StringComparison]::Ordinal) -and $script:H025Pins.ContainsKey($actual)){return $script:H025Pins[$actual]}
 return $actual
}
'''

def pe_bytes(imports, machine=0x14C, *, delay_imports=()):
    """A structurally complete synthetic PE image; never execute the image."""
    is64 = machine == 0x8664
    optional_size = 240 if is64 else 224
    result = bytearray(0x1200)
    result[:2] = b"MZ"
    struct.pack_into("<I", result, 0x3C, 0x80)
    result[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", result, 0x84, machine, 1, 0, 0, 0, optional_size, 0x22 if is64 else 0x102)
    opt = 0x98
    struct.pack_into("<H", result, opt, 0x20B if is64 else 0x10B)
    struct.pack_into("<II", result, opt + 16, 0x1000, 0x1000)
    if is64:
        struct.pack_into("<Q", result, opt + 24, 0x140000000)
    else:
        struct.pack_into("<II", result, opt + 24, 0x1000, 0x400000)
    struct.pack_into("<II", result, opt + 32, 0x1000, 0x200)
    struct.pack_into("<HH", result, opt + 40, 6, 0)
    struct.pack_into("<HH", result, opt + 48, 6, 0)
    struct.pack_into("<II", result, opt + 56, 0x2000, 0x200)
    struct.pack_into("<H", result, opt + 68, 3)
    if is64:
        struct.pack_into("<QQQQII", result, opt + 72, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    else:
        struct.pack_into("<IIIIII", result, opt + 72, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    directories = opt + (112 if is64 else 96)
    if imports:
        struct.pack_into("<II", result, directories + 8, 0x1100, 20 * (len(imports) + 1))
    if delay_imports:
        struct.pack_into("<II", result, directories + 13 * 8, 0x1300, 32 * (len(delay_imports) + 1))
    section = opt + optional_size
    result[section:section + 8] = b".text\0\0\0"
    struct.pack_into("<IIIIIIHHI", result, section + 8, 0x1000, 0x1000, 0x1000, 0x200, 0, 0, 0, 0, 0x60000020)
    result[0x200] = 0xC3
    for i, dll in enumerate(imports):
        thunk, name, symbol = 0x1200 + i * 32, 0x1400 + i * 64, 0x1800 + i * 64
        struct.pack_into("<IIIII", result, 0x300 + i * 20, thunk, 0, 0, name, thunk + 16)
        value_format = "<Q" if is64 else "<I"
        struct.pack_into(value_format, result, thunk - 0xE00, symbol)
        struct.pack_into(value_format, result, thunk + 16 - 0xE00, symbol)
        raw = dll.encode("ascii") + b"\0"
        result[name - 0xE00:name - 0xE00 + len(raw)] = raw
        raw = b"\0\0FixtureImport\0"
        result[symbol - 0xE00:symbol - 0xE00 + len(raw)] = raw
    for i, dll in enumerate(delay_imports):
        thunk, name, symbol = 0x1600 + i * 32, 0x1700 + i * 64, 0x1C00 + i * 64
        # RVA-based IMAGE_DELAYLOAD_DESCRIPTOR; this is not an eager import.
        struct.pack_into("<IIIIIIII", result, 0x500 + i * 32, 1, name, 0, thunk + 16, thunk, 0, 0, 0)
        value_format = "<Q" if is64 else "<I"
        struct.pack_into(value_format, result, thunk - 0xE00, symbol)
        struct.pack_into(value_format, result, thunk + 16 - 0xE00, symbol)
        raw = dll.encode("ascii") + b"\0"
        result[name - 0xE00:name - 0xE00 + len(raw)] = raw
        raw = b"\0\0FixtureImport\0"
        result[symbol - 0xE00:symbol - 0xE00 + len(raw)] = raw
    return bytes(result)

