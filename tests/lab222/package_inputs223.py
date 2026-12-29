"""Read-only checks on verified 2.1.19, 2.1.22 and the 2.1.22 open-runtimes artifact."""
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import hashlib, tempfile, sys

sys.path.insert(0,str(Path('tests/lemmylevni2').resolve()))
import sade217 as suite
from yayin_kanit import package_info

base, current, runtimes = map(Path,sys.argv[1:])
for archive, size, digest in (
    (base,425732672,suite.BASE_SHA),
    (current,392057798,"5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759"),
    (runtimes,9120326,"277b47f294bde074f0f098b741e75f5df56b7a68d0fb8919b9ee9b7b4469fd50")):
    with archive.open('rb') as stream:
        suite.require(size==archive.stat().st_size and hashlib.file_digest(stream,'sha256').hexdigest()==digest, "invalid input")
    print("SHA256",digest,"bytes",size,flush=True)
with ZipFile(base) as old, ZipFile(current) as new, ZipFile(runtimes) as runtime:
    suite.require(old.testzip() is None and new.testzip() is None and runtime.testzip() is None,"CRC")
    suite.check(new.namelist(),new.read)
    suite.new_ini(old.read(suite.INI),new.read(suite.INI))
    print("PASS full package inventory, CRC, 2.1.19 INI projection", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        runtime.extractall(tmp)
        values=suite.from_runtimes(Path(tmp),old)
        for key, data in values.items(): suite.require(new.read(key)==data, key)
        print("PASS open-runtimes exact bytes",len(values),flush=True)
        cut=Path(tmp)/"cut.zip"
        with current.open("rb") as f: cut.write_bytes(f.read(391118848))
        try: package_info(cut)
        except BadZipFile: print("PASS truncated copy rejected 391118848 bytes")
        else: raise AssertionError("accepted truncated package")
    for name, digest in {**suite.renodx217.PUBLISHED,**suite.renodx217.GIVEN,**suite.full.MODELS}.items():
        body=new.read(name)
        suite.require(body==old.read(name) and suite.digest(body)==digest,name)
        print("MATCH",name,digest)
    # Keep the original manifest consistent while changing only one file in memory.
    # This exercises the independent digest pins in sade217 rather than ZIP CRC failure.
    data = {name:new.read(name) for name in new.namelist()}
    for name in (*suite.renodx217.PUBLISHED, *suite.renodx217.GIVEN):
        old_data = data[name]
        replacement = old_data[:-1] + bytes([old_data[-1] ^ 1])
        manifest = data[suite.SUMS]
        prior = suite.digest(old_data).upper().encode()
        after = suite.digest(replacement).upper().encode()
        suite.require(manifest.count(prior) == 1,"manifest row")
        updated = data | {name: replacement, suite.SUMS: manifest.replace(prior,after)}
        try: suite.check(list(updated),updated.__getitem__)
        except ValueError as exc:
            suite.require(str(exc) == "Not the 2.1.22 package",str(exc))
            print("REJECT resealed shader",name,flush=True)
        else: raise AssertionError("accepted changed shader: "+name)
