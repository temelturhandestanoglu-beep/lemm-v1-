"""Keep every original 2.1.2 and E4 payload. Only the optional switcher touches H1."""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
BASE_SHA = "100c42d1ff666e35e60dbb6c01d87e2b976b27097e9e1bd3230f3e487322df24"
OUT = Path("Lemmylevni-2.1.2-XeFG-H1-Tam-Kurulum.zip")

def installer(kur, checks):
    source = (HERE / "Hareket.ps1").read_text(encoding="utf-8")
    helpers = kur[kur.index("function Yaz("):kur.index("function IniYaz(")]
    assert "function KlasorSec" in helpers and "function PeMakine" in helpers
    exe = kur[kur.index("if ($Exe) {"):kur.index("if ($makine -ne 0x14c")]
    keys = ["OptiScaler.dll","Kur.ps1","H1/OptiScaler.dll","H1-E4/OptiScaler.dll","XeFG-E4/OptiScaler.dll"]
    for d in ("x86","XeFG-E4"):
        keys += [d+"/"+n for n in ("OptiScalerDx9Host.exe","d3d9.dll","dxgi.dll","opengl32.dll")]
    hashes = ["$beklenen = @{"]
    for k in keys:
        hashes.append("    '%s' = '%s'" % (k.replace("/","\\"),checks[k].lower()))
    hashes.append("}")
    for part,data in [("HELPERS",helpers),("HASHES","\n".join(hashes)),("EXE",exe)]:
        tag = "# INSERT_"+part
        assert source.count(tag) == 1
        source = source.replace(tag,data)
    return source.replace("\r\n","\n").replace("\n","\r\n").encode("utf-8-sig")

def checksum(data):
    return sha256(data).hexdigest()

def build():
    base = Path("base.zip")
    assert checksum(base.read_bytes()) == BASE_SHA
    extras = {}
    for key,folder in (("H1","normal"),("H1-E4","e4")):
        data = Path(folder,"OptiScaler.dll").read_bytes()
        offset = unpack_from("<I",data,60)[0]
        assert data[:2] == b"MZ" and data[offset:offset+6] == b"PE\0\0d\x86"
        assert b"XeFG 3x/4x motion repair (experimental)" in data and (b"LemmyLatencyV1" in data)==(key=="H1-E4")
        extras[key+"/OptiScaler.dll"] = data
    for name,action in (("HAREKET-KUR",""),("HAREKET-GERI-AL","-GeriAl ")):
        extras[name+".bat"] = ('@echo off\r\npowershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File '
                                '"%~dp0Hareket.ps1" '+action+'%*\r\nexit /b %errorlevel%\r\n').encode("ascii")
    note = Path("H1-OKU.md")
    note.write_bytes((HERE/"OKU.md").read_bytes())
    extras[note.name] = note.read_bytes()
    with ZipFile(base) as z, ZipFile(OUT,"w",ZIP_DEFLATED,compresslevel=3) as out:
        old = {}
        for line in z.read("SHA256SUMS.txt").decode().splitlines():
            digest,key = line.split(" *",1)
            old[key]=digest.lower()
        assert len(z.namelist())==len(old)+1 and not set(old)&set(extras)
        checks = old.copy()
        for k,digest in old.items():
            data=z.read(k)
            assert checksum(data)==digest,k
            out.writestr(k,data)
        checks.update({k:checksum(data) for k,data in extras.items()})
        extras["Hareket.ps1"] = installer(z.read("Kur.ps1").decode("utf-8-sig"),checks)
        for key,data in extras.items():
            assert key not in old
            checks[key]=checksum(data)
            out.writestr(key,data)
        manifest = "".join(f"{checks[k].upper()} *{k}\n" for k in sorted(checks)).encode()
        out.writestr("SHA256SUMS.txt",manifest)
    with ZipFile(OUT) as final:
        assert len(final.namelist())==len(checks)+1 and final.read("SHA256SUMS.txt")==manifest
        for key,h in checks.items():
            assert checksum(final.read(key))==h,key
        final.extractall("pkg")
    print("Original entries preserved",len(old),"new entries",len(extras),"all payload checks passed")
    Path("H1-SHA256SUMS.txt").write_bytes("".join(
        f"{checksum(p.read_bytes())} *{p.name}\n" for p in (OUT,note)).encode())

if __name__=="__main__":
    build()
