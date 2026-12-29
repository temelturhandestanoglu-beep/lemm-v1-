"""Check the actual OpenSrRuntime x64 DLL, including delayed imports absent from the normal import table."""
from pathlib import Path
import struct
import sys


GRAPHICS = {"d3d12.dll": "D3D12SerializeRootSignature", "dxgi.dll": "CreateDXGIFactory2"}


def imports(data):
    def u16(off):
        return struct.unpack_from("<H", data, off)[0]

    def u32(off):
        return struct.unpack_from("<I", data, off)[0]

    pe = u32(60)
    opt = pe + 24
    assert data[:2] == b"MZ" and data[pe:pe+4] == b"PE\0\0"
    assert u16(pe+4) == 0x8664 and u16(opt) == 0x20b and u32(opt+108) > 13
    sections = opt + u16(pe+20)

    def offset(rva):
        for i in range(u16(pe+6)):
            section = sections + i*40
            pos = rva - u32(section+12)
            if 0 <= pos < u32(section+16):
                return u32(section+20) + pos
        raise AssertionError(f"RVA outside sections {rva:#x}")

    def string(rva):
        start = offset(rva)
        return data[start:data.index(0, start)].decode("ascii")

    def table(index, stride, name_field, thunk_field):
        rva = u32(opt + 112 + index*8)
        result = {}
        if not rva:
            return result
        entry = offset(rva)
        while u32(entry + name_field):
            name = string(u32(entry + name_field)).lower()
            names = result.setdefault(name, set())
            if name in GRAPHICS and index == 13:
                # MSVC x64 delay descriptors store RVAs. Read the name table, never the resolved addresses.
                assert u32(entry) & 1
                ptr = offset(u32(entry + thunk_field))
                while (thunk := struct.unpack_from("<Q", data, ptr)[0]):
                    if not (thunk >> 63):
                        names.add(string(thunk + 2))
                    ptr += 8
            entry += stride
        return result

    return table(1, 20, 12, 0), table(13, 32, 4, 16)


def check(data):
    early, delayed = imports(data)
    assert early, "missing regular PE dependencies"
    for dll, symbol in GRAPHICS.items():
        assert dll not in early, f"premature {dll} import"
        assert symbol in delayed.get(dll, set()), f"missing delay load {dll} {symbol}"


def fixture():
    # One section, one ordinary DLL and two delay descriptors, with mixed-case names.
    data = bytearray(2048)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 64)
    struct.pack_into("<4sHH12xH2xH", data, 64, b"PE\0\0", 0x8664, 1, 240, 0x20b)
    struct.pack_into("<I", data, 88+108, 16)
    struct.pack_into("<III", data, 328+12, 4096, 1536, 512)
    rva = lambda pos: 4096 + pos - 512
    struct.pack_into("<II", data, 88+112+8, rva(512), 40)
    struct.pack_into("<II", data, 88+112+104, rva(576), 96)
    struct.pack_into("<I", data, 512+12, rva(700))
    data[700:713] = b"kernel32.dll\0"
    for i, (dll, name) in enumerate(GRAPHICS.items()):
        base = 768 + i*128
        struct.pack_into("<II8xI", data, 576+i*32, 1, rva(base), rva(base+24))
        data[base:base+len(dll)] = dll.upper().encode()
        struct.pack_into("<Q", data, base+24, rva(base+48))
        data[base+50:base+50+len(name)] = name.encode()
    return data


def regression():
    check(fixture())
    for i in range(2):
        for kind in ("eager", "missing", "wrong symbol"):
            data = fixture()
            if kind == "eager":
                data[524:528] = data[580+i*32:584+i*32]
            elif kind == "missing":
                data[580+i*32:584+i*32] = bytes(4)
            else:
                data[818+i*128] = ord("X")
            try:
                check(data)
            except AssertionError:
                continue
            raise AssertionError((kind, i))
    print("PASS OpenSR PE regression, 6 negative controls")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (1, 2):
        raise SystemExit("python -B opensr_startup222.py [OpenSrRuntime.dll]")
    regression()
    if len(sys.argv) == 2:
        check(Path(sys.argv[1]).read_bytes())
        print("PASS OpenSrRuntime.dll D3D12 and DXGI imports delayed")
