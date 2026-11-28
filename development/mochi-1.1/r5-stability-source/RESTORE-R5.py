#!/usr/bin/env python3
"""Recover pinned R5 Git source into a fresh repository; optionally materialize it."""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import subprocess
import tempfile


PINS = {'baseline_revision': '257ba6b7946b1d23c61d966cf9cc860a74802e07', 'baseline_tree': '0c8292cfc7bdc2c5e10bcd38a3e6da9069dd90a4', 'baseline_reachable_commits': 369, 'baseline_source_manifest_sha256': '041827720a0cd493dfec97f8fa1dc02bc17a8216031b2ebfc78176dd910ce071', 'source_revision': '7cb87d4125354a22355b99505aa9195dd85d0245', 'source_tree': 'd9fa033134677bf0be58c463146d942a7e40e68d', 'source_files': 11741, 'source_bytes': 755504035, 'source_manifest_sha256': 'aeef3b377ab430e26e9656a5be6a0556be57c11adc7d54562566a4f4aa3188aa', 'source_inventory_sha256': 'f27fb2b1564d7bf842ac1c6ae620a96c840a5fb84d329dcfeabe6eb2152dbb22', 'incremental_commits': ['bdcff2fb31d8299ee7988e944589b0a555db7df5', '96e43862ef675bd31ae1190d2cc7cf6744b7dc9b', '7cb87d4125354a22355b99505aa9195dd85d0245'], 'reachable_commits': 372, 'bundle_sha256': 'da1e553442e24be230da04583956d8b717c45d1d95a721be14937dbc05e70400'}


def require(condition,message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')


def git_command(repo,*args):
    return ['git','--no-optional-locks','-c','core.hooksPath=/dev/null','-C',str(repo),*args]


def git(repo,*args):
    run=subprocess.run(git_command(repo,*args),capture_output=True)
    require(run.returncode==0,'Git failed: '+' '.join(args)+'\n'+run.stderr.decode(errors='replace'))
    return run.stdout


def textgit(repo,*args):
    return git(repo,*args).decode('utf-8').strip()


def safe_file(root,relative):
    require(isinstance(relative,str) and relative and '\\' not in relative,'Invalid checkpoint/source path')
    path=root/relative
    require(not Path(relative).is_absolute() and '..' not in Path(relative).parts and
            path.resolve().is_relative_to(root) and path.is_file() and not path.is_symlink(),
            'Missing or unsafe file: '+relative)
    return path


def verify(data,record,name):
    require(len(data)==record['bytes'] and digest(data)==record['sha256'],'Size/SHA-256 mismatch: '+name)
    return data


def read_object(root,record):
    encoded=bytearray();seen=set()
    require(record['parts'],'Empty part inventory')
    for index,part in enumerate(record['parts'],1):
        name=part['file']
        require(name not in seen and part['index']==index and part['offset']==len(encoded),
                'Duplicate, reordered or misaligned transport part')
        require(0<part['bytes']<=48000,'Transport part exceeds the connector limit')
        seen.add(name)
        encoded.extend(verify(safe_file(root,name).read_bytes(),part,name))
    verify(encoded,record['encoded'],'joined Base64')
    transport=base64.b64decode(encoded,validate=True)
    verify(transport,record['transport'],'decoded transport')
    require(record['raw']['bytes']<=64*1024*1024,'Unexpectedly large checkpoint object')
    if record['codec']=='gzip+base64':
        with gzip.GzipFile(fileobj=io.BytesIO(transport)) as stream:
            raw=stream.read(record['raw']['bytes']+1)
    else:
        require(record['codec']=='base64','Unknown transport codec')
        raw=transport
    return verify(raw,record['raw'],'restored object')


def inventory(repo,revision,cache=None):
    cache={} if cache is None else cache
    files={}
    process=subprocess.Popen(git_command(repo,'cat-file','--batch'),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    finished=False
    try:
        for entry in git(repo,'ls-tree','-r','-z',revision).split(b'\0'):
            if not entry:
                continue
            attributes,name=entry.split(b'\t',1)
            mode,kind,blob=attributes.decode('ascii').split()
            path=name.decode('utf-8')
            require(kind=='blob' and mode in ('100644','100755'),'Unsupported tree entry: '+path)
            require(path and not Path(path).is_absolute() and '..' not in Path(path).parts and '\\' not in path,
                    'Unsafe tree path: '+path)
            if blob not in cache:
                process.stdin.write(blob.encode('ascii')+b'\n');process.stdin.flush()
                answer=process.stdout.readline().split()
                require(len(answer)==3 and answer[0].decode()==blob and answer[1]==b'blob','Invalid Git blob response')
                size=int(answer[2]);remaining=size;sha=hashlib.sha256()
                object_hash=hashlib.sha1(b'blob '+str(size).encode('ascii')+b'\0')
                while remaining:
                    chunk=process.stdout.read(min(1024*1024,remaining))
                    require(chunk,'Truncated Git object')
                    sha.update(chunk);object_hash.update(chunk);remaining-=len(chunk)
                require(process.stdout.read(1)==b'\n' and object_hash.hexdigest()==blob,'Git blob content mismatch')
                cache[blob]=(size,sha.hexdigest())
            size,sha256=cache[blob]
            require(path not in files,'Duplicate tree path')
            files[path]={'mode':mode,'git_blob':blob,'bytes':size,'sha256':sha256}
        finished=True
    finally:
        process.stdin.close()
        if not finished and process.poll() is None:
            process.terminate()
        stderr=process.stderr.read();process.stdout.close();process.stderr.close();code=process.wait()
        if finished:
            require(code==0,'Git cat-file failed: '+stderr.decode(errors='replace'))
    return {'schema':2,'revision':revision,'tree':textgit(repo,'rev-parse',revision+'^{tree}'),'files':files},cache


def compatibility_manifest_digest(manifest):
    projected={'schema':1,'revision':manifest['revision'],
               'files':{path:entry['sha256'] for path,entry in manifest['files'].items()}}
    return digest(canonical(projected))


def validate_bundle_header(bundle,base,target):
    header,separator,_=bundle.partition(b'\n\n');lines=header.splitlines()
    require(separator and len(lines)==3 and lines[0]==b'# v2 git bundle' and
            lines[1].startswith(b'-'+base.encode()+b' ') and lines[2]==target.encode()+b' HEAD',
            'Unexpected bundle prerequisite/ref inventory')


def validate_history(repo,base,target,chain,count):
    require(textgit(repo,'rev-parse','--is-shallow-repository')=='false','Shallow source history')
    require(git(repo,'rev-list','--reverse',base+'..'+target).decode().splitlines()==chain,'Incremental history mismatch')
    previous=base
    for commit in chain:
        require(textgit(repo,'show','-s','--format=%P',commit)==previous,'Unexpected parent/merge in incremental source history')
        previous=commit
    require(previous==target and int(textgit(repo,'rev-list','--count',target))==count,'Wrong reachable source history')


def verify_worktree(repo,manifest):
    require(not git(repo,'status','--porcelain=v1','--untracked-files=all'),'Recovered worktree is dirty')
    for relative,entry in manifest['files'].items():
        path=safe_file(repo,relative)
        sha=hashlib.sha256()
        with path.open('rb') as handle:
            for chunk in iter(lambda:handle.read(1024*1024),b''):
                sha.update(chunk)
        require(path.stat().st_size==entry['bytes'] and sha.hexdigest()==entry['sha256'],'Recovered file mismatch: '+relative)
        require(bool(path.stat().st_mode&stat.S_IXUSR)==(entry['mode']=='100755'),'Executable mode mismatch: '+relative)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline-repo',type=Path,required=True,help='read-only local Git source containing complete pinned R4 ancestry')
    ap.add_argument('--checkpoint',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True,help='new output repository; must not already exist')
    ap.add_argument('--receipt',type=Path,required=True,help='new receipt path outside both source repositories')
    ap.add_argument('--checkout',action='store_true',help='materialize and verify working files; default is a complete bare Git repository')
    args=ap.parse_args()
    baseline,checkpoint,out,receipt=(p.resolve() for p in (args.baseline_repo,args.checkpoint,args.out,args.receipt))
    require(PINS and not out.exists() and not receipt.exists(),'Pinned helper, new output and new receipt are required')
    require(not out.is_relative_to(baseline) and not out.is_relative_to(checkpoint) and
            not receipt.is_relative_to(out) and not receipt.is_relative_to(baseline) and
            not checkpoint.is_relative_to(out),'Source/checkpoint/output/receipt locations overlap')
    metadata_bytes=safe_file(checkpoint,'CHECKPOINT-R5.json').read_bytes()
    info=json.loads(metadata_bytes)
    require(info['schema']==1 and info['kind']=='incremental-source-checkpoint','Wrong checkpoint schema')
    for field,value in PINS.items():
        require(info[field]==value,'Checkpoint differs from pinned helper: '+field)
    verify(Path(__file__).read_bytes(),info['restore_helper'],'restore helper')
    base,target=info['baseline_revision'],info['source_revision']
    require(all(re.fullmatch(r'[0-9a-f]{40}',value) for value in [base,target,info['baseline_tree'],info['source_tree']]),'Invalid Git identities')
    bundle=read_object(checkpoint,info['bundle'])
    require(digest(bundle)==info['bundle_sha256'],'Wrong pinned incremental bundle')
    validate_bundle_header(bundle,base,target)
    manifest_bytes=read_object(checkpoint,info['source_file_manifest']);manifest=json.loads(manifest_bytes)
    require(manifest['schema']==2 and manifest['revision']==target and manifest['tree']==info['source_tree'] and
            digest(canonical(manifest))==info['source_inventory_sha256'] and
            compatibility_manifest_digest(manifest)==info['source_manifest_sha256'] and
            len(manifest['files'])==info['source_files'] and
            sum(row['bytes'] for row in manifest['files'].values())==info['source_bytes'],'Invalid full source inventory')
    require(textgit(baseline,'rev-parse',base+'^{tree}')==info['baseline_tree'] and
            int(textgit(baseline,'rev-list','--count',base))==info['baseline_reachable_commits'] and
            textgit(baseline,'rev-parse','--is-shallow-repository')=='false','Missing or incorrect complete R4 baseline')
    # Fetch only R4 reachability into a fresh object database. A shared clone of
    # a newer source could otherwise hide missing objects in the incremental bundle.
    out.parent.mkdir(parents=True,exist_ok=True)
    git(out.parent,'init',*(() if args.checkout else ('--bare',)),str(out))
    git(out,'fetch','--no-tags','--no-recurse-submodules',str(baseline),base+':refs/heads/recovery/r4-baseline')
    target_exists=subprocess.run(git_command(out,'cat-file','-e',target+'^{commit}'),capture_output=True).returncode==0
    require(not target_exists,'Final source unexpectedly exists before applying the incremental bundle')
    base_manifest,cache=inventory(out,base)
    require(compatibility_manifest_digest(base_manifest)==info['baseline_source_manifest_sha256'],'R4 file bytes differ from pinned baseline')
    with tempfile.TemporaryDirectory(prefix='r5-source-bundle-') as temporary:
        path=Path(temporary)/'source.bundle';path.write_bytes(bundle)
        git(out,'bundle','verify',str(path))
        git(out,'fetch','--no-tags','--no-recurse-submodules',str(path),'HEAD:refs/heads/recovery/r5')
    require(textgit(out,'rev-parse','refs/heads/recovery/r5')==target and
            textgit(out,'rev-parse',target+'^{tree}')==info['source_tree'],'Wrong recovered source commit/tree')
    validate_history(out,base,target,info['incremental_commits'],info['reachable_commits'])
    actual,_=inventory(out,target,cache)
    require(actual==manifest,'Recovered Git blobs/modes differ from full tracked inventory')
    if args.checkout:
        git(out,'-c','core.autocrlf=false','checkout','--detach',target)
        verify_worktree(out,manifest)
    else:
        git(out,'symbolic-ref','HEAD','refs/heads/recovery/r5')
    fsck=git(out,'fsck','--full','--strict','--no-reflogs')
    record={'schema':1,'passed':True,'source_recovery_passed':True,'strict_fsck_passed':True,
            'strict_fsck_stdout_sha256':digest(fsck),'source_only':True,
            'source_revision':target,'source_tree':info['source_tree'],'source_files':info['source_files'],
            'source_bytes':info['source_bytes'],'source_manifest_sha256':info['source_manifest_sha256'],
            'source_inventory_sha256':info['source_inventory_sha256'],'baseline_revision':base,
            'incremental_commits':info['incremental_commits'],'reachable_commits':info['reachable_commits'],
            'history_shallow':False,'bundle_sha256':digest(bundle),'checkpoint_sha256':digest(metadata_bytes),
            'restore_helper_sha256':digest(Path(__file__).read_bytes()),'target_existed_before_bundle':False,
            'shared_object_alternates_used':False,'working_tree_materialized':args.checkout,
            'working_tree_files_and_modes_verified':args.checkout,'source_clean':True if args.checkout else None,
            'verification_mode':'working-tree-and-git-objects' if args.checkout else 'git-objects-and-tree-modes',
            'windows_runtime_executed':False,'physical_gpu_executed':False,'game_executed':False}
    receipt.parent.mkdir(parents=True,exist_ok=True)
    with receipt.open('x',encoding='utf-8') as handle:
        json.dump(record,handle,indent=2);handle.write('\n')
    print(json.dumps({key:record[key] for key in ['passed','source_revision','source_files','reachable_commits','verification_mode']},indent=2))


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError) as error:
        raise SystemExit(str(error)) from error
