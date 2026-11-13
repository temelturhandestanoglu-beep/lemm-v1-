#!/usr/bin/env python3
"""PRIVATE installer fixture only: nonexecuted synthetic replacement PEs.
Never deliver its output to users. Production build.py rejects fixture build evidence.
"""
import argparse
import importlib.util
from pathlib import Path
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[3]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
b=module('builder',ROOT/'packaging/v155patch/build.py')
f=module('fixtures',ROOT/'packaging/v11/tests/fixtures.py')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-zip',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();b.verify_base(a.base_zip);b.v155.assert_new_output(a.out);a.out.mkdir(parents=True)
    base=a.out/'Lemmylevni-1.5.5'
    with zipfile.ZipFile(a.base_zip) as z:z.extractall(a.out)
    patch=a.out/'PRIVATE-INSTALLER-FIXTURE';patch.mkdir();b.copy_engine(a.base_zip,patch)
    for name in ('patch.ps1','README.md'):shutil.copy2(b.HERE/name,patch/name)
    b.write_launchers(patch)
    rows=[]
    for row in b.BINARY_ROWS:
        binary=patch/row['source'];binary.parent.mkdir(parents=True,exist_ok=True)
        data=bytearray(f.pe_bytes(['kernel32.dll'],0x8664))
        if binary.suffix=='.dll':data[0x96:0x98]=(0x2022).to_bytes(2,'little')
        data.extend(('PRIVATE NONEXECUTED FIXTURE '+row['id']).encode('ascii'));binary.write_bytes(data)
        record={k:v for k,v in row.items() if k!='base'};record.update(b.v155.file_identity(binary));rows.append(record)
    b.write(patch/'patch.json',dict(schema=1,product='Lemmylevni',version=b.VERSION,source_revision='a'*40,fixture=True,files=rows,helper_host_build=dict(source_revision='a'*40,sha256=rows[2]['sha256'],passed=True,fixture=True)))
    b.seal(patch)
    print(patch)

if __name__=='__main__':main()
