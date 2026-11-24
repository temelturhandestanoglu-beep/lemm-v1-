#!/usr/bin/env python3
"""Verify and reconstruct this checkpoint's evidence archive without network access."""
from pathlib import Path
import argparse,base64,hashlib,io,json,tarfile

def digest(data):return hashlib.sha256(data).hexdigest()
def require(value,reason):
    if not value:raise ValueError(reason)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True,help='New .tar.gz file; must not already exist')
    args=p.parse_args()
    root=Path(__file__).resolve().parent
    meta=json.loads((root/'archive-parts.json').read_text())
    inventory=json.loads((root/'archive-contents.json').read_text())
    payload=[]
    for part in meta['parts']:
        path=(root/part['path']).resolve()
        require(path.is_relative_to(root),'Part outside checkpoint directory')
        encoded=path.read_bytes()
        require(digest(encoded)==part['encoded_sha256'],'Encoded part changed')
        decoded=base64.b64decode(encoded,validate=True)
        require(len(decoded)==part['bytes'] and digest(decoded)==part['sha256'],'Decoded part changed')
        payload.append(decoded)
    data=b''.join(payload)
    require(len(data)==meta['bytes'] and digest(data)==meta['sha256'],'Archive identity mismatch')
    require(inventory['archive_sha256']==meta['sha256'],'Inventory bound to another archive')
    expected={item['path']:item for item in inventory['members']}
    require(len(expected)==len(inventory['members']),'Duplicate inventory entry')
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tf:
        members=tf.getmembers()
        require(len(members)==len(expected) and {x.name for x in members}==set(expected),'Unexpected archive membership')
        for member in members:
            require(member.isfile() and not member.issym() and not member.islnk(),'Nonregular evidence member')
            body=tf.extractfile(member).read()
            item=expected[member.name]
            require(len(body)==item['bytes'] and digest(body)==item['sha256'],'Evidence member changed: '+member.name)
    with args.out.open('xb') as stream:stream.write(data)
    print(json.dumps(dict(passed=True,archive=str(args.out),bytes=len(data),sha256=digest(data),members=len(expected))))
if __name__=='__main__':main()
