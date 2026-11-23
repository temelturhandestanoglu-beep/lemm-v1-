from pathlib import Path
import argparse,hashlib,json,lzma

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args()
here=Path(__file__).resolve().parent
source_lines=(here/'source.sha256').read_text().splitlines()
for line in source_lines:
    digest,name=line.split('  ',1)
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    assert hashlib.sha256((here/name).read_bytes()).hexdigest()==digest, name
inputs=here.parent/'v236-copy-carrier-input'
m=json.loads((inputs/'manifest.json').read_text())
assert m['schema']==1 and len(m['parts'])==18
parts=[]
for i,row in enumerate(m['parts']):
    assert row['path']==f'host-{i:03d}.xz.part'
    part=(inputs/row['path']).read_bytes()
    assert len(part)==row['bytes'] and hashlib.sha256(part).hexdigest()==row['sha256']
    parts.append(part)
packed=b''.join(parts)
assert len(packed)==13437352 and hashlib.sha256(packed).hexdigest()=='f829fc823331cc2cd880576de7249683d3d793ce3122964a791982c523df5605'
host=lzma.decompress(packed)
assert len(host)==15724544 and hashlib.sha256(host).hexdigest()=='2ca37e02af5730ad17add917fb1044b255f8dd06f9c41c6fe39899ab83828d89'
args.out.parent.mkdir(parents=True,exist_ok=True)
with args.out.open('xb') as stream:stream.write(host)
print(json.dumps(dict(verified=True,source_files=len(source_lines),host_bytes=len(host),host_sha256=hashlib.sha256(host).hexdigest())))
