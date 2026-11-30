#!/usr/bin/env python3
"""64 bit NR tekrar aracıu sabit Windows araç zinciriyle Linux üzerinde derler.

Bu tarif x86 proxy DLL'lerini değiştirmez ve Windows/oyun testi yapmaz.
Araçlar önce packaging/toolchain/bootstrap-pinned.py ile hazırlanmalıdır.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pe_version


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def local_sources(repo):
    """Trace quoted project headers; angle includes come from the pinned SDK."""
    root=repo.resolve();pending=[root/'tools/nr-replay-136.cpp',root/'tools/build-nr-replay-cross.py'];found={}
    while pending:
        path=pending.pop()
        require(path.is_file() and not path.is_symlink(), 'NR tekrar aracı kaynak dosyası eksik veya bağlantı içeriyor.')
        resolved=path.resolve();require(root in resolved.parents, 'NR tekrar aracı başlığı kaynak ağacı dışında.')
        relative=resolved.relative_to(root).as_posix()
        if relative in found:
            continue
        require(len(found)<128 and resolved.stat().st_size<=16*1024*1024, 'NR tekrar aracı kaynak sınırı aşıldı.')
        data=resolved.read_bytes();found[relative]=hashlib.sha256(data).hexdigest()
        for name in re.findall(rb'^\s*#\s*include\s*"([^"\r\n]+)"',data,re.M):
            pending.append(resolved.parent/name.decode('utf-8'))
    found.update(pe_version.source_hashes(root, pe_version.TEMPLATE))
    return found


def checked_sources(repo, revision=None):
    repo=Path(repo).resolve()
    require(revision is None or re.fullmatch('[0-9a-f]{40}',revision), 'Tam 40 haneli kaynak commit kimliği gereklidir.')
    if (repo/'.git').exists():
        if revision is None:
            result=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],capture_output=True,text=True)
            require(result.returncode==0, 'NR tekrar aracı kaynak commit kimliği okunamadı.')
            revision=result.stdout.strip()
        require(re.fullmatch('[0-9a-f]{40}',revision), 'Kaynak commit kimliği geçersiz.')
        hashes=local_sources(repo)
        for path,digest in hashes.items():
            result=subprocess.run(['git','-C',str(repo),'show',revision+':'+path],capture_output=True)
            require(result.returncode==0 and hashlib.sha256(result.stdout).hexdigest()==digest,
                    'Derlenecek NR tekrar aracı kaynağı belirtilen commit ile eşleşmiyor: '+path)
    else:
        marker=repo/'SOURCE_REVISION.txt';manifest=repo/'SOURCE-SHA256.json'
        require(marker.is_file() and manifest.is_file(), 'Kaynak arşivi tam kimlik ve SHA-256 manifesti gerektirir.')
        recorded=marker.read_text(encoding='ascii').strip()
        require(re.fullmatch('[0-9a-f]{40}',recorded) and (revision is None or revision==recorded),
                'Kaynak arşivi farklı bir commit kimliğiyle yeniden adlandırılamaz.')
        revision=recorded;identity=json.loads(manifest.read_text(encoding='utf-8'))
        require(identity.get('schema')==1 and identity.get('revision')==revision and isinstance(identity.get('files'),list),
                'Kaynak arşivinin SHA-256 manifesti eşleşmiyor.')
        hashes=local_sources(repo)
        for path,digest in hashes.items():
            rows=[row for row in identity['files'] if row.get('path')==path]
            require(len(rows)==1 and rows[0].get('sha256')==digest and rows[0].get('bytes')==(repo/path).stat().st_size,
                    'Kaynak arşivinde NR tekrar aracı dosyası doğrulanamadı: '+path)
    return revision,hashes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--toolchain',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--revision')
    args=parser.parse_args();repo=args.repo.resolve();out=args.out.resolve();cross=args.toolchain.resolve()
    if (cross/'windows-cross').is_dir():
        cross=cross/'windows-cross'
    revision,before=checked_sources(repo,args.revision)
    require(not out.exists() and repo not in out.parents and out!=repo, 'Derleme çıktısı kaynak dışında yeni bir klasör olmalıdır.')
    compiler=cross/'usr/lib/llvm-20/bin/clang';linker=compiler.with_name('lld-link');sdk=cross/'msvc'
    resource=compiler.with_name('llvm-rc')
    for tool in (compiler,linker,resource):
        require(tool.is_file(), 'Çapraz derleme aracı bulunamadı: '+str(tool))
    includes=['crt/include','sdk/include/ucrt','sdk/include/um','sdk/include/shared','sdk/include/winrt']
    for directory in includes:
        require((sdk/directory).is_dir(), 'Windows SDK/MSVC başlıkları eksik.')
    out.mkdir(parents=True);copied=out/'source'
    for path,digest in before.items():
        dest=copied/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((repo/path).read_bytes())
        require(sha(dest)==digest, 'Kaynak kopyalama sırasında değişti; derleme yapılmadı.')
    obj=out/'replay.obj';binary=out/'NR-TEKRAR.exe'
    compile_command=[str(compiler),'--driver-mode=cl','--target=x86_64-pc-windows-msvc','/nologo',
        '/std:c++20','/EHsc','/MT','/utf-8','/DNOMINMAX','/DUNICODE','/D_UNICODE',
        '/clang:-fms-compatibility-version=19.44','/W4','/O2','/DWIN32_LEAN_AND_MEAN']
    compile_command+=['/imsvc'+str(sdk/p) for p in includes]
    compile_command+=['/c','/Fo'+str(obj),'--',str(copied/'tools/nr-replay-136.cpp')]
    link_command=[str(linker),'/MACHINE:X64','/SUBSYSTEM:CONSOLE','/Brepro','/OUT:'+str(binary),str(obj),
                  'd3d12.lib','dxgi.lib','bcrypt.lib','user32.lib','kernel32.lib','dxguid.lib']
    link_command+=['/LIBPATH:'+str(sdk/p/'x86_64') for p in ['crt/lib','sdk/lib/ucrt','sdk/lib/um']]
    version_plan=pe_version.prepare_resource(copied,out/'version',binary.name,'Lemmylevni NR replay diagnostic',
                                               'exe',resource,[sdk/p for p in includes])
    link_command.append(str(version_plan['resource']))
    env=os.environ.copy();library=str(cross/'usr/lib/x86_64-linux-gnu')
    env['LD_LIBRARY_PATH']=library+(os.pathsep+env['LD_LIBRARY_PATH'] if env.get('LD_LIBRARY_PATH') else '')
    report=dict(source_revision=revision,source_sha256=before,commands=[],tool_sha256={str(p):sha(p) for p in (compiler,linker,resource)},
                build_script_sha256=sha(Path(__file__)),windows_executed=False,gpu_executed=False,cross_compiled=True,
                inherited_proxy_dlls_modified=False,full_clean_build=True,
                version_source_sha256=version_plan['source_sha256'])
    try:
        for label,command in [('compile',compile_command),('resource',version_plan['command']),('link',link_command)]:
            result=subprocess.run(command,env=env,capture_output=True,text=True)
            (out/(label+'.log')).write_text(result.stdout+result.stderr)
            report['commands'].append(dict(kind=label,command=command,exit_code=result.returncode))
            require(result.returncode==0, 'NR tekrar aracı '+label+' adımı başarısız; günlük dosyasını inceleyin.')
        report['pe_version']=pe_version.verify_pe(binary,version_plan['expected'])
        report['version_resource_sha256']=sha(version_plan['resource'])
        after_revision,after=checked_sources(repo,revision)
        require(after_revision==revision and before==after, 'Kaynak derleme sırasında değişti; üretilen EXE yayımlanmadı.')
        require(sha(Path(__file__))==report['build_script_sha256'], 'Derleme tarifi işlem sırasında değişti; EXE yayımlanmadı.')
        image=binary.read_bytes();require(len(image)>=64 and image[:2]==b'MZ', 'Derlenen NR tekrar aracı PE biçiminde değil.')
        pe=struct.unpack_from('<I',image,60)[0]
        require(pe>=64 and pe+26<=len(image) and image[pe:pe+4]==b'PE\0\0' and
                struct.unpack_from('<H',image,pe+4)[0]==0x8664 and struct.unpack_from('<H',image,pe+24)[0]==0x20b and
                not struct.unpack_from('<H',image,pe+22)[0]&0x2000, 'Derlenen NR tekrar aracı AMD64 EXE rolünde değil.')
        report.update(source_unchanged=True,source_matches_revision=True,source_sha256_after=after,sha256=sha(binary),bytes=binary.stat().st_size,path=binary.name,architecture='x64',passed=True)
    except Exception as error:
        if binary.exists():binary.unlink()
        report.update(passed=False,error=str(error))
    (out/'build-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('commands','source_sha256','tool_sha256')},ensure_ascii=False,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
