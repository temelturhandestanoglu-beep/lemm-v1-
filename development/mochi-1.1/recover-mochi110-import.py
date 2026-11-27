#!/usr/bin/env python3
"""Reconstruct the exact official import without duplicating 190 MB on GitHub.

Requires the existing verified rc2 repository and the pinned official v0.1.0
source directory. Only Git objects and a private temporary index are written;
the working tree, current branch and normal index are left untouched.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import subprocess
import tempfile

BASE='5366a762494729e3e8c5c15e19392a5218b1ee59'
IMPORT='05fa4e0ae10db5abe53692f4629d77a2b279c96e'
UPSTREAM='a0b75c37f9cb78d59fee830301607f1a5f72c875'

def git(repo,*args,data=None,env=None):
    return subprocess.check_output(['git','-C',str(repo),*args],input=data,env=env)

def blob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def export(repo,out):
    commit=git(repo,'cat-file','commit',IMPORT)
    tree=git(repo,'rev-parse',IMPORT+'^{tree}').decode().strip()
    pin=json.loads(git(repo,'show',IMPORT+':provenance/mochi110-upstream.json'))
    assert pin['commit']==UPSTREAM and len(pin['files'])==1991
    chunks=git(repo,'diff','--raw','--no-abbrev','--no-renames','-z',BASE,IMPORT).split(b'\0')
    changes=[];inline={}
    for index in range(0,len(chunks)-1,2):
        header=chunks[index].decode().split();path=chunks[index+1].decode()
        mode,oid=header[1],header[3]
        row={'path':path,'mode':mode,'git_blob':oid}
        if mode!='000000':
            rel=path.removeprefix('third_party/mochizuki/')
            if path.startswith('third_party/mochizuki/') and pin['files'].get(rel,{}).get('git_blob')==oid:
                row['official_path']=rel
            else:
                data=git(repo,'cat-file','blob',oid);assert blob(data)==oid
                inline[path]=base64.b64encode(data).decode()
        changes.append(row)
    record={'schema':1,'baseline':BASE,'import_revision':IMPORT,'import_tree':tree,
            'upstream_commit':UPSTREAM,'upstream_tag':'v0.1.0',
            'upstream_source_archive_sha256':'6ac7ee8738af33b5b839e3926880cf5997184f328170c13650fd6ca796466cf9',
            'upstream_url':'https://gitlab.com/mochizuki0323/DLSSNR-AMD',
            'commit_base64':base64.b64encode(commit).decode(),'changes':changes,
            'inline_gzip_base64':base64.b64encode(gzip.compress(json.dumps(inline,separators=(',',':')).encode(),mtime=0)).decode()}
    out.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'import':IMPORT,'changes':len(changes),'inline_files':len(inline),'bytes':out.stat().st_size}))

def restore(repo,official,metadata):
    raw=metadata.read_bytes()
    record=json.loads(gzip.decompress(raw) if metadata.suffix=='.gz' else raw)
    assert record['schema']==1 and record['baseline']==BASE and record['import_revision']==IMPORT and record['upstream_commit']==UPSTREAM
    git(repo,'cat-file','-e',BASE+'^{commit}')
    commit=base64.b64decode(record['commit_base64'],validate=True)
    assert hashlib.sha1(b'commit '+str(len(commit)).encode()+b'\0'+commit).hexdigest()==IMPORT
    assert commit.startswith(('tree '+record['import_tree']+'\nparent '+BASE+'\n').encode())
    inline=json.loads(gzip.decompress(base64.b64decode(record['inline_gzip_base64'],validate=True)))
    edits=[]
    for row in record['changes']:
        path=PurePosixPath(row['path']);assert not path.is_absolute() and '..' not in path.parts and '\0' not in row['path']
        mode,oid=row['mode'],row['git_blob']
        if mode!='000000':
            if 'official_path' in row:
                name=PurePosixPath(row['official_path']);assert not name.is_absolute() and '..' not in name.parts
                source=official/name
                assert source.resolve().is_relative_to(official) and not source.is_symlink() and source.is_file()
                data=source.read_bytes()
            else:data=base64.b64decode(inline[row['path']],validate=True)
            assert blob(data)==oid, 'Different source bytes: '+str(path)
            assert git(repo,'hash-object','-w','--stdin',data=data).decode().strip()==oid
        edits.append((mode+' '+oid+'\t'+str(path)).encode()+b'\0')
    with tempfile.TemporaryDirectory(prefix='mochi110-recovery-index-') as temporary:
        env=dict(os.environ,GIT_INDEX_FILE=str(Path(temporary)/'index'))
        git(repo,'read-tree',BASE,env=env)
        git(repo,'update-index','-z','--index-info',data=b''.join(edits),env=env)
        actual=git(repo,'write-tree',env=env).decode().strip()
        assert actual==record['import_tree'],'Reconstructed import tree differs'
    assert git(repo,'hash-object','-t','commit','-w','--stdin',data=commit).decode().strip()==IMPORT
    print(json.dumps({'passed':True,'reconstructed_import':IMPORT,'tree':actual,'changes':len(edits),'working_tree_changed':False}))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=('export','restore'))
    parser.add_argument('--repo',type=lambda p:Path(p).resolve(),required=True)
    parser.add_argument('--metadata',type=lambda p:Path(p).resolve(),required=True)
    parser.add_argument('--official-source',type=lambda p:Path(p).resolve())
    args=parser.parse_args()
    if args.operation=='export':export(args.repo,args.metadata)
    else:
        if not args.official_source:parser.error('--official-source is required for restore')
        restore(args.repo,args.official_source,args.metadata)

if __name__=='__main__':main()
