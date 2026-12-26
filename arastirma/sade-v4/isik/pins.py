"""Read-only production shader hash comparison. Never extract or modify an installer."""
import sys,json,hashlib
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from model_audit import SADE
rows={}
for p in map(Path,sys.argv[1:]):
    record=rows[p.name]={}
    with ZipFile(p) as z:
        for name,pin in SADE.items():
            assert z.namelist().count(name)==1
            value=hashlib.sha256(z.read(name)).hexdigest()
            record[name]=dict(sha256=value,equal=value==pin)
            print(p.name,name,record[name]['equal'])
assert rows
Path('evidence/installed.json').write_text(json.dumps(rows,indent=2)+'\n')
