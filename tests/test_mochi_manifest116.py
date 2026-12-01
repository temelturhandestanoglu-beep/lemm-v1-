#!/usr/bin/env python3
"""Execute the real Mochi validator and installer-to-C++ version contract."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import importlib.util
import json
import os
import posixpath
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HEADER = 'OptiScaler/dlssnr/backend/NrEngineAssets.h'
BASE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(repo, revision, destination):
    """Copy the actual baseline header include graph, without changing production bodies."""
    queue, seen = [HEADER], {}
    while queue:
        name = posixpath.normpath(queue.pop())
        if name in seen:
            continue
        if name.startswith('../') or PurePosixPath(name).is_absolute():
            raise RuntimeError('Header dependency escaped repository')
        data = subprocess.check_output(['git','-C',str(repo),'show',revision+':'+name])
        seen[name] = sha(data)
        path = destination/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        for include in re.findall(r'^\s*#\s*include\s*"([^"\n]+)"', data.decode(), re.M):
            queue.append(posixpath.join(posixpath.dirname(name), include))
    return seen


def installer_versions(repo, package, out):
    if package is None:
        base = Path('/workspace/library-files/lemmylevni-1.1.5-20261130/package')
        package = out/'installer-contract'
        spec = importlib.util.spec_from_file_location('manifest116_installer',repo/'packaging/v116/installer.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        names = ['installer/h024/'+x for x in ['transaction.ps1','components.ps1','v156-metadata.ps1',
                 'diagnostics.ps1','layout.ps1']] + ['installer/tr-TR.json']
        names += ['opennr/x86/'+x+'.dll' for x in ['dxgi','d3d9','opengl32']]
        records = {}
        for name in names:
            data = (base/name).read_bytes(); target = package/name
            target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(data)
            records[name] = {'sha256':sha(data)}
        module.apply(package, records, records, e5_included=False)
    result = []
    for name in ['transaction.ps1','components.ps1','v156-metadata.ps1']:
        path = package/'installer/h024'/name
        text = path.read_text(encoding='utf-8-sig')
        pattern = (r"product_version\s*=\s*'([^']+)'" if name == 'transaction.ps1' else
                   r"-NotePropertyName\s+product_version\s+-NotePropertyValue\s+'([^']+)'")
        values = re.findall(pattern,text)
        if len(values) != 1:
            raise RuntimeError('Exactly one installer version assignment required: '+name)
        result.append({'script':name,'value':values[0],'script_sha256':sha(path.read_bytes())})
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--revision',help='Read the actual prior header graph from this commit')
    ap.add_argument('--red',action='store_true',help='Run legacy positive control and the required 1.1.5 regression')
    ap.add_argument('--package',type=Path,help='Read the three scripts from the final assembled package')
    args = ap.parse_args(); repo,out = args.repo.resolve(),args.out.resolve()
    if out.exists() or out.is_relative_to(repo):
        ap.error('Output must be new and outside source')
    out.mkdir(parents=True)
    include = out/'snapshot' if args.revision else repo
    sources = snapshot(repo,args.revision,include) if args.revision else {HEADER:sha((repo/HEADER).read_bytes())}
    present = 'inline bool ProductVersionAccepted(' in (include/HEADER).read_text()
    executable = out/'manifest116'
    command = ['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
               '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer',
               '-DA1_HAS_ACCEPTOR='+str(int(present)),'-I'+str(include),'-I'+str(repo/'external/nlohmann'),
               str(repo/'tests/mochi_manifest116.cpp'),str(repo/'tests/mochi_manifest116_peer.cpp'),
               '-pthread','-lcrypto','-o',str(executable)]
    built = subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    (out/'compile-command.json').write_text(json.dumps(command,indent=2))
    if built.returncode:
        raise RuntimeError('Fixture compilation failed; see compile.log')
    env = dict(os.environ,ASAN_OPTIONS='detect_leaks=0',LSAN_OPTIONS='detect_leaks=0')
    cases = [('legacy-control',['manifest','1.1']),('installed-115',['manifest','1.1.5'])]
    versions = []
    if not args.red:
        if not present:
            raise RuntimeError('ProductVersionAccepted missing')
        cases += [('version-unit',['versions']),('once-diagnostics',['diagnostics'])]
        versions = installer_versions(repo,args.package,out)
        cases += [('installer-'+row['script'],['manifest',row['value']]) for row in versions]
    rows = []
    for name,arguments in cases:
        cmd = [str(executable),arguments[0],str(out/('files-'+name)),*arguments[1:]]
        ran = subprocess.run(cmd,capture_output=True,text=True,env=env)
        (out/(name+'.log')).write_text(ran.stdout+ran.stderr)
        result = json.loads(ran.stdout) if ran.stdout.strip() else {}
        rows.append({'name':name,'exit':ran.returncode,'passed':ran.returncode==0 and result.get('passed') is True,
                     'result':result,'log_sha256':sha((ran.stdout+ran.stderr).encode())})
    report = {'item':'A1','passed':all(x['passed'] for x in rows),'source_revision':args.revision,
              'source_sha256':sources,'cases':rows,'installer_versions':versions,'asan_executed':True,
              'ubsan_executed':True,'leak_detection':False,'windows_executed':False,'physical_gpu_executed':False,
              'scope':'Actual VerifyMochi with real small-file SHA-256; controlled valid model selection; shader-missing guard; two-TU and concurrent warning lifetime.'}
    (out/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    executable.unlink()
    print(json.dumps({'passed':report['passed'],'cases':len(rows),'failed':[x['name'] for x in rows if not x['passed']]}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
