from pathlib import Path
import argparse,hashlib,json,uuid

p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);args=p.parse_args()
token='probe-'+uuid.uuid4().hex
print('::stop-commands::'+token)
total=0
if not args.root.exists():
    print('PROBE_EVIDENCE_NO_OUTPUT_DIRECTORY')
else:
    files=sorted(p for p in args.root.rglob('*') if p.is_file() and p.suffix in {'.log','.json','.sha256'})
    for file in files:
        data=file.read_bytes();name=file.relative_to(args.root).as_posix()
        maximum=min(65536,384*1024-total)
        selected=data[:max(0,maximum)];total+=len(selected)
        print('PROBE_FILE_BEGIN '+json.dumps(dict(path=name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),printed_bytes=len(selected),truncated=len(selected)!=len(data))))
        print(selected.decode('utf-8-sig',errors='replace'))
        print('PROBE_FILE_END '+name)
print('::'+token+'::')
