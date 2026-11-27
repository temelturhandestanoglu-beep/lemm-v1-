#!/usr/bin/env python3
"""1.1 full-package transactions; the original lifecycle/tamper cases are retained.

Adapted from packaging/v20/test_install.py SHA256 5de63f80074e46ae48142eba962792346d4791c18582a8bf0242d2b06e1a6f04.
Only input identity, exact inherited transport provenance and new Mochi payload cases change.
Synthetic game PE files are never executed.
"""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
CASES=['fresh-64','fresh-32','upgrade-64','upgrade-32','tampered-sr','missing-sr','tampered-core','missing-core','tampered-host','missing-host','tampered-runtime','missing-runtime','tampered-native','missing-native','tampered-official-shader','missing-official-shader','tampered-legacy-shader','missing-legacy-shader']
RETIRED_MODEL_PINS={
    'dlssnr-int4.bin':'22a0e2d3db1c2101a67e0d9aad066e0916afbc32cba47820f5ad24d46602319c',
    'dlssnr-small-experimental.bin':'8bf68796d0994b543e539ce239b2914459c0d4a53fb48dbc1bfc392b08050755',
}

def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))

def require(ok,message):
    if not ok:raise AssertionError(message)

def inventory(game):
    return {p.relative_to(game).as_posix():sha(p) for p in game.rglob('*') if p.is_file() and 'lemmylevni-h024-history' not in p.parts}

def link_or_copy(source,dest):
    try:os.link(source,dest)
    except OSError:shutil.copy2(source,dest)
    return dest

def verified_retired_models(directory):
    result={}
    for name,digest in RETIRED_MODEL_PINS.items():
        source=directory/name
        if not source.is_file():source=directory/'legacy104'/name
        require(source.is_file() and sha(source)==digest,'Retired model fixture identity differs: '+name)
        result[name]=dict(path=str(source.resolve()),sha256=digest,bytes=source.stat().st_size)
    return result


class RetiredModelFixture:
    """Additional assertions in the existing upgrade-32 transactions, not new commands."""
    changed_path='dlssnr-amd/legacy104/aco/experimental/records/0401a3f73822ebd4.nrp'
    changed_bytes=b'USER MODIFIED RETIRED RECORD\x00\xff\r\n'

    def __init__(self,runtime,inputs):
        self.runtime=runtime
        self.inputs=inputs
        self.models={
            'dlssnr-amd/legacy104/dlssnr-int4.bin':RETIRED_MODEL_PINS['dlssnr-int4.bin'],
            'dlssnr-amd/legacy104/dlssnr-small-experimental.bin':RETIRED_MODEL_PINS['dlssnr-small-experimental.bin'],
        }
        self.graphs={
            'dlssnr-amd/int4/settings.txt':'bf6262a000c5f00a04e3a42e0099595cbcf83df8b834cd06527a8619b17ae52a',
            'dlssnr-amd/aco/experimental/records/0401a3f73822ebd4.nrp':'f38d24ecb613b6911c0f519065a6754fa9712d62c11041a07159e98cac0979b2',
        }
        self.known=dict(self.graphs,**self.models)
        self.phases=[]
        self.seeded=False

    def seed(self):
        require(not self.seeded,'Retired model fixture already seeded')
        require(all(not(self.runtime/relative).exists() for relative in self.models),
                'Retired fixture would overwrite an existing file')
        for relative,digest in self.graphs.items():
            require((self.runtime/relative).is_file() and sha(self.runtime/relative)==digest,
                    'Baseline did not install the expected old graph asset: '+relative)
        for relative,digest in self.models.items():
            source=Path(self.inputs[Path(relative).name]['path'])
            require(sha(source)==digest,'Retired source changed before fixture preparation')
            target=self.runtime/relative;target.parent.mkdir(parents=True,exist_ok=True)
            link_or_copy(source,target)
            require(sha(target)==digest,'Retired fixture copy differs')
        self.seeded=True

    def inspect(self,phase,*,restored=False,installed=True):
        require(self.seeded,'Retired fixture assertions ran before seeding')
        for relative,digest in self.known.items():
            target=self.runtime/relative
            require(target.is_file() and sha(target)==digest if restored else not target.exists(),
                    phase+': retired model '+('was not restored exactly: ' if restored else 'survived cleanup: ')+relative)
        changed=self.runtime/self.changed_path
        require(changed.is_file() and changed.read_bytes()==self.changed_bytes,
                phase+': user-modified retired asset changed')
        if installed and not restored:
            receipt=read(self.runtime/'OptiScaler/h024-assets.json')
            require(not any(row['path'] in self.known for row in receipt['model_files']),
                    phase+': receipt still advertises a deleted model')
            legacy=receipt['int4']
            require(legacy['files_ready'] is False and legacy['reason']=='retired' and
                    legacy['int4_model_verified'] is False and legacy['hardware_verified'] is False,
                    phase+': retired INT4 readiness is inconsistent')
            registry=read(self.runtime/'OptiScaler/components.json')
            model_rows=next(row['files'] for row in registry['components'] if row['id']=='models')
            require(not any(row['path'].removeprefix('OptiScaler64/') in self.known for row in model_rows),
                    phase+': component registry still advertises a deleted model')
        self.phases.append(dict(name=phase,restored=restored,installed=installed,
                                known_weights_verified=True,user_changed_preserved=True))

    def finish(self,repair):
        expected=['upgrade','rollback-upgrade','reupgrade','repeat','rollback-after-repeat','reupgrade-after-repeat']
        if repair:expected.append('repair-missing-runtime')
        expected.append('uninstall')
        require([row['name'] for row in self.phases]==expected,'Retired model lifecycle coverage is incomplete')
        return dict(requested=True,applicable=True,executed=True,passed=True,case='upgrade-32',
                    input_files=self.inputs,seeded_files=self.models,verified_retired_files=self.known,phases=self.phases,
                    user_changed=dict(path=self.changed_path,sha256=hashlib.sha256(self.changed_bytes).hexdigest()),
                    additional_installer_commands=0)

def verify_updated_anr(package, baseline, lock):
    spec=importlib.util.spec_from_file_location('v110_matrix_build',ROOT/'packaging/v110/build.py')
    builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
    identity=builder.verify_package(package)
    builder.c.verify_baseline(baseline)
    catalog=read(package/'installer/components.json')
    prior=read(baseline/'installer/components.json')
    old={row['id']:row for row in prior['components']}
    for row in catalog['components']:
        if row['id'] in ('core','mochi'):continue
        require(row==old[row['id']],'Protected component metadata changed: '+row['id'])
        for file in row['files']:
            require(sha(package/file['source'])==sha(baseline/file['source']),
                    'Protected provider/helper bytes changed: '+file['source'])
    return dict(version='V.B20',preserved=True,package_identity=identity,
                baseline_source=builder.c.BASE_REVISION,physical_gpu_executed=False)


def main(version='1.1', base_version='1.04', *, test_dxgi_proxy=True, test_rebuilt_transport=True):
    if test_rebuilt_transport:test_dxgi_proxy=True
    supported_cases=CASES+(['fresh-32-dxgi','upgrade-32-dxgi','tampered-proxy','missing-proxy'] if test_dxgi_proxy else [])
    if test_rebuilt_transport:
        supported_cases+=['fresh-32-opengl','upgrade-32-opengl']
        supported_cases+=[prefix+role for role in ('d3d9-proxy','opengl-proxy','anr-provider','anr-adapter','anr-hdr-program')
                          for prefix in ('tampered-','missing-')]
        supported_cases+=['mixed-'+role for role in ('core','host','runtime','proxy','d3d9-proxy','opengl-proxy')]
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('package','base','pwsh','out'):parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--cases',nargs='+',choices=supported_cases)
    parser.add_argument('--retired-models',type=Path,
                        help='Verified old Experimental and INT4 model files, used only by upgrade-32')
    args=parser.parse_args();args.out=args.out.resolve();args.package=args.package.resolve();args.base=args.base.resolve()
    selected=args.cases or supported_cases
    require(all(not args.out.is_relative_to(root) for root in (args.package,args.base)),
            'evidence output must be outside package inputs')
    retired_inputs={}
    if args.retired_models:
        args.retired_models=args.retired_models.resolve(strict=True)
        require(args.retired_models.is_dir() and not args.out.is_relative_to(args.retired_models)
                and not args.retired_models.is_relative_to(args.out),'Retired model inputs must be outside evidence output')
        if 'upgrade-32' in selected:retired_inputs=verified_retired_models(args.retired_models)
    input_before={str(root):{p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}
                  for root in (args.package,args.base)}
    require(not args.out.exists(),'Choose a fresh evidence directory');args.out.mkdir(parents=True)
    info=read(args.package/'BUILD-INFO.json');require(info['product_version']==version,'wrong package version')
    require(read(args.base/'BUILD-INFO.json')['product_version']==base_version,'incorrect delivered upgrade baseline')
    manifest=read(args.package/'installer/release-manifest.json');require(manifest['version']==version,'wrong manifest version')
    revision=info['source_revision'];selected=args.cases or supported_cases
    anr_identity=verify_updated_anr(args.package,args.base,read(ROOT/'packaging/v20/anr-b20.json'))
    spec=importlib.util.spec_from_file_location('game_fixtures',ROOT/'packaging/v11/tests/fixtures.py');fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
    result=dict(schema=1,version=version,source_revision=revision,passed=False,fixture_payload=info.get('fixture_build',False),
                expected_cases=selected,cases=[],commands=[],powershell_executed=False,windows_executed=os.name=='nt',
                gpu_executed=False,game_executed=False,anr_update=anr_identity,scope='Supplied full package bytes and actual PowerShell transactions; nonexecuted synthetic game PEs.')
    result['retired_model_cleanup']=dict(requested=bool(args.retired_models),applicable=bool(retired_inputs),
                                        executed=False,passed=False,case='upgrade-32',input_files=retired_inputs)
    env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',POWERSHELL_UPDATECHECK='Off',DOTNET_GCHeapHardLimit='0x20000000')
    def run(label,package,exe,action='install',mode='auto',success=True):
        started=time.monotonic()
        proc=subprocess.run([str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(package/'installer/h024/install.ps1'),
            '-Target',str(exe),'-Action',action,'-Mode',mode],env=env,capture_output=True,text=True,encoding='utf-8',errors='replace')
        result['powershell_executed']=True
        (args.out/(label+'.log')).write_text(proc.stdout+proc.stderr,encoding='utf-8')
        result['commands'].append(dict(name=label,exit_code=proc.returncode,seconds=round(time.monotonic()-started,3),log=label+'.log'))
        require((proc.returncode==0)==success,label+': unexpected exit '+str(proc.returncode)+'; inspect log')
        print(label+': OK',flush=True)
    def inspect_current(game,runtime,core,bits,api='dx9'):
        required={core:args.package/'opennr/OptiScaler.dll',runtime/'MochizukiNrRuntime.dll':args.package/'opennr/MochizukiNrRuntime.dll',runtime/'dlssnr-amd/lemmylevni/MochizukiNative.dll':args.package/'opennr/MochizukiNative.dll',
                  runtime/'OptiScaler/streamline/nvngx_dlss.dll':args.package/'bundled/OptiScaler/streamline/nvngx_dlss.dll'}
        if bits==32:required[runtime/'OptiScalerDx9Host.exe']=args.package/'opennr/x86/OptiScalerDx9Host.exe'
        for target,source in required.items():require(target.is_file() and sha(target)==sha(source),'installed binary differs: '+str(target))
        if bits==32:
            proxy=game/({'dxgi':'dxgi.dll','opengl':'opengl32.dll'}.get(api,'d3d9.dll'))
            require(proxy.is_file() and sha(proxy)==sha(args.package/('opennr/x86/'+proxy.name)), 'installed x86 proxy differs')
        registry=read(runtime/'OptiScaler/components.json');require(registry['source_revision']==revision,'registry revision differs')
        require(next(c for c in registry['components'] if c['id']=='core')['version']==version,'core component version differs')
        receipt=read(runtime/'OptiScaler/h024-assets.json')
        require(receipt['release']=='H024' and receipt['product_version']==version and receipt['source_revision']==revision,'receipt version/source differs')
        for target in required:
            row=next(r for r in receipt['runtime_files'] if r['path']==target.relative_to(runtime).as_posix())
            require(row['sha256']==sha(target) and row['bytes']==target.stat().st_size and row['architecture']=='x64'
                    and re.fullmatch('[0-9a-f]{64}',row['exports_sha256']),'receipt PE identity differs')
        if bits==32:
            bridge=next(c for c in registry['components'] if c['id']=='bridges')
            prior_bridge=next(c for c in read(args.base/'installer/components.json')['components'] if c['id']=='bridges')
            for key in ('helper_host','dxgi_proxy','d3d9_proxy','opengl32_proxy'):
                require(bridge[key]==prior_bridge[key],'Inherited transport provenance changed: '+key)
            require(bridge['helper_host']['sha256']==sha(runtime/'OptiScalerDx9Host.exe'),
                    'Inherited helper bytes differ')
            for kind in ('dxgi','d3d9','opengl32'):
                require(bridge[kind+'_proxy']['sha256']==sha(args.package/('opennr/x86/'+kind+'.dll')),
                        'Inherited proxy bytes differ: '+kind)
        if test_rebuilt_transport:
            for row in manifest['runtime']:
                target=runtime/row['destination']
                # Existing user settings are intentionally preserved byte-for-byte.
                if target.suffix.lower()=='.ini':continue
                require(target.is_file() and sha(target)==row['sha256'],'full installed runtime differs: '+row['destination'])
            anr=next(c for c in registry['components'] if c['id']=='anr')
            require(anr['version']=='V.B20' and len(anr['files'])==32,'whole B20 provider set not installed')
    try:
        with tempfile.TemporaryDirectory(prefix='release110-tests-',dir=args.out.parent) as td, ExitStack() as temporary:
            work=Path(td)
            external_staging=os.environ.get('LEMMYLEVNI_MATRIX_TEMP_ROOT')
            if external_staging:
                stage_root=Path(external_staging).resolve(strict=True)
                require(stage_root.is_dir() and all(not stage_root.is_relative_to(root) for root in (args.package,args.base,ROOT)),
                        'Matrix staging root must be an existing directory outside source/package inputs')
                staging=Path(temporary.enter_context(tempfile.TemporaryDirectory(prefix='mochi110-matrix-staging-',dir=stage_root)))
            else:
                staging=work/'staging';staging.mkdir()
            env.update(TMPDIR=str(staging),TMP=str(staging),TEMP=str(staging))
            for previous in (False,True):
                for bits,api in [(64,'native'),(32,'dx9')]+([(32,'dxgi')] if test_dxgi_proxy else [])+([(32,'opengl')] if test_rebuilt_transport else []):
                    name=('upgrade-' if previous else 'fresh-')+str(bits)+('-'+api if api in ('dxgi','opengl') else '')
                    if name not in selected:continue
                    game=work/name;game.mkdir();exe=game/'Game.exe'
                    imports={'dxgi':['d3d11.dll','dxgi.dll'],'opengl':['opengl32.dll']}.get(api,['d3d9.dll'])
                    exe.write_bytes(fx.pe_bytes(imports if bits==32 else ['vulkan-1.dll','version.dll'],0x14c if bits==32 else 0x8664))
                    runtime=game/'OptiScaler64' if bits==32 else game
                    # User-owned Daniel inputs and generated private settings are
                    # never package assets. These sentinels are not executed DLLs.
                    user_files={
                        'dlssnr-amd/user-assets/preserved-model-data.bin':b'USER OWNED MODEL ASSET\x00\xff\r\n',
                        'DanielMFG/runtime/neuralhub_host.dll':b'USER DANIEL RUNTIME SENTINEL\x00',
                        'DanielMFG/data/index.ini':b'[fg]\r\nFile=user-model.dll\r\nSha256='+b'a'*64+b'\r\n',
                        'DanielMFG/data/user-model.dll':b'USER MODEL SENTINEL\x00',
                        'DanielMFG/store/settings.ini':b'[Overlay]\r\nToggleKey=255\r\n',
                    }
                    retired=RetiredModelFixture(runtime,retired_inputs) if retired_inputs and name=='upgrade-32' else None
                    if retired:user_files[retired.changed_path]=retired.changed_bytes
                    for relative,data in user_files.items():
                        target=runtime/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                    (game/'save.dat').write_bytes(b'USER SAVE\x00');original=inventory(game)
                    user_file_stages=[]
                    def user_files_unchanged():
                        return ((game/'save.dat').is_file() and sha(game/'save.dat')==original['save.dat']
                                and all((runtime/p).is_file() and (runtime/p).read_bytes()==data for p,data in user_files.items()))
                    def write_user_file(relative,data):
                        target=runtime/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
                        user_files[relative]=data
                    custom_folder='NeuralHubPrivate'+({'dxgi':'#1','opengl':';Backup'}.get(api,''))
                    custom_prefix=custom_folder if bits==32 else 'OptiScaler/'+custom_folder
                    custom_runtime=custom_prefix+'/runtime';custom_data=custom_prefix+'/data'
                    def set_custom_daniel_paths(data):
                        values=('RuntimePath='+str(runtime/custom_runtime)+'\r\nDataPath='+str(runtime/custom_data)+'\r\n').encode()
                        section=re.search(rb'(?im)^[ \t]*\[DanielMFG\][ \t]*(?:\r?\n|$)',data)
                        if section is None:return data+b'\r\n[DanielMFG]\r\n'+values
                        following=re.search(rb'(?m)^[ \t]*\[',data[section.end():])
                        end=section.end()+following.start() if following else len(data)
                        body=re.sub(rb'(?im)^[ \t]*(?:RuntimePath|DataPath)[ \t]*=[^\r\n]*(?:\r?\n|$)',b'',data[section.end():end])
                        if body and not body.endswith(b'\n'):body+=b'\r\n'
                        return data[:section.end()]+body+values+data[end:]
                    def add_later_user_files(phase):
                        # Distinct paths expose files that were absent from the
                        # first generation's original/before snapshots.
                        for relative in ('DanielMFG/runtime/'+phase+'-helper.dll',
                                         'DanielMFG/data/'+phase+'-model.dll',
                                         'DanielMFG/store/'+phase+'.ini',
                                         'DanielMFG/cache/'+phase+'.dat',
                                         'dlssnr-amd/user-assets/'+phase+'/model.bin'):
                            require(not(runtime/relative).exists(),'late user fixture already exists: '+relative)
                            write_user_file(relative,('USER PRIVATE '+phase+' '+relative+'\r\n').encode()+b'\x00\xff')
                        # Parser-only model sentinels: these do not claim valid
                        # vendor weights or participate in NR execution.
                        for filename in ('dlssnr-small.bin','dlssnr.bin','dlssnr-int4.bin','dlssnr-user-cc.bin'):
                            write_user_file('dlssnr-amd/'+filename,('USER MODEL '+phase+' '+filename).encode()+b'\x00\xff')
                        write_user_file('DanielMFG/store/settings.ini',('[Overlay]\r\nToggleKey=255\r\n; '+phase+'\r\n').encode())
                        # Explicit absolute overrides are supported by Daniel.
                        # Keep these inside an actual managed root so uninstall
                        # would remove them unless the preservation code acts.
                        custom_model=('USER CUSTOM MODEL '+phase).encode()+b'\x00\xff'
                        model_name='models/'+phase+'.dll'
                        write_user_file(custom_runtime+'/neuralhub_host.dll',('USER CUSTOM HOST '+phase).encode()+b'\x00')
                        write_user_file(custom_data+'/'+model_name,custom_model)
                        write_user_file(custom_data+'/index.ini',('[fg]\r\nFile='+model_name+'\r\nSha256='+hashlib.sha256(custom_model).hexdigest()+'\r\n').encode())
                        # Keep the existing MFG serializer's compact form and
                        # required UI field; user choices must remain unchanged.
                        mfg=json.dumps(dict(followGame=False,mode='manual',multiplier=3,
                                            userSentinel=phase,optiScalerUi='optiscaler'),separators=(',',':')).encode()
                        for relative in ('RTXMFG-Universal.json','OptiScaler/plugins/RTXMFG-Universal.json'):
                            write_user_file(relative,mfg)
                        for relative in ('OptiScaler.ini','dlssnr-amd.ini','OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'):
                            target=runtime/relative;require(target.is_file(),'installed user settings absent: '+relative)
                            data=target.read_bytes()
                            if relative=='OptiScaler.ini':data=set_custom_daniel_paths(data)
                            if relative=='dlssnr-amd.ini':data=data.replace(b'Fast Passes = 1',b'Fast Passes = 0')
                            write_user_file(relative,data+('\r\n; USER 2.0 '+phase+'\r\n').encode())
                        user_file_stages.append(dict(phase=phase,known_user_files=len(user_files)))
                    def expected_removed_inventory():
                        # Build the oracle from fixture inputs, never from the
                        # post-action tree or the installer's own allowlist.
                        expected=dict(original)
                        expected.update({(runtime/p).relative_to(game).as_posix():hashlib.sha256(data).hexdigest()
                                         for p,data in user_files.items()})
                        return expected
                    core=runtime/('OptiScaler.dll' if bits==32 else 'version.dll');nr=runtime/'MochizukiNrRuntime.dll';helper=runtime/'OptiScalerDx9Host.exe'
                    nr_ini=runtime/'dlssnr-amd.ini'
                    ini=runtime/'OptiScaler.ini';anr_ini=runtime/'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'
                    anr=runtime/'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nvngx_dlssg.dll';sr=runtime/'OptiScaler/streamline/nvngx_dlss.dll'
                    mutable_runtime={'OptiScaler.ini','dlssnr-amd.ini','RTXMFG-Universal.json',
                                     'OptiScaler/plugins/RTXMFG-Universal.json',
                                     'OptiScaler/custom/Apex Neural Rendering FG/dlssg/nr_fg.ini'}
                    managed={runtime/row['destination'] for row in manifest['runtime'] if row['destination'] not in mutable_runtime}
                    managed.update((core,nr,sr,runtime/'OptiScaler/components.json',runtime/'OptiScaler/h024-assets.json'))
                    if bits==32:managed.update((helper,game/({'dxgi':'dxgi.dll','opengl':'opengl32.dll'}.get(api,'d3d9.dll'))))
                    def inspect_removed(action):
                        require(user_files_unchanged(),action+' lost latest private files or settings')
                        require(all(not path.exists() for path in managed),action+' left managed runtime files active')
                        actual=inventory(game);expected=expected_removed_inventory()
                        require(actual==expected,action+' changed unrelated files or retained unexpected managed files: '+
                                repr(sorted(k for k in set(actual)|set(expected) if actual.get(k)!=expected.get(k))))
                        expected_state='undone' if action=='initial rollback' else 'uninstalled'
                        require(read(game/'lemmylevni-h024-history/state.json')['status']==expected_state,
                                action+' did not reach the expected durable state')
                    if previous:
                        run(name+'-base',args.base,exe,mode='mfg')
                        require(sr.is_file(),'baseline SR carrier missing')
                        # Real pinned retired weights enter after the baseline
                        # install, before the first upgrade's rollback snapshot.
                        # The pre-existing top INT4 user-sentinel checks remain.
                        if retired:retired.seed()
                        proxy_name={'dxgi':'dxgi.dll','opengl':'opengl32.dll'}.get(api,'d3d9.dll')
                        prior={path:sha(path) for path in (core,nr,anr,*([helper,game/proxy_name] if bits==32 else []))}
                        add_later_user_files('after-base-before-upgrade')
                        settings=(sha(ini),sha(anr_ini),sha(nr_ini))
                    run(name,args.package,exe,mode='auto' if previous else 'mfg');inspect_current(game,runtime,core,bits,api)
                    if retired:retired.inspect('upgrade')
                    require(user_files_unchanged(),'upgrade changed user model asset')
                    if previous:require((sha(ini),sha(anr_ini),sha(nr_ini))==settings,'upgrade changed existing INI bytes')
                    add_later_user_files('after-upgrade' if previous else 'after-first-install')
                    if previous:
                        post_settings=(sha(ini),sha(anr_ini),sha(nr_ini))
                        run(name+'-rollback-upgrade',args.package,exe,action='rollback')
                        for path,digest in prior.items():require(path.is_file() and sha(path)==digest,'rollback failed to restore '+str(path))
                        require(sr.is_file() and sha(sr)==sha(args.base/'bundled/OptiScaler/streamline/nvngx_dlss.dll'),'rollback changed inherited SR')
                        require((sha(ini),sha(anr_ini),sha(nr_ini))==post_settings and user_files_unchanged(),'rollback lost settings/model data')
                        if retired:retired.inspect('rollback-upgrade',restored=True)
                        run(name+'-reupgrade',args.package,exe);inspect_current(game,runtime,core,bits,api)
                        if retired:retired.inspect('reupgrade')
                        require((sha(ini),sha(anr_ini),sha(nr_ini))==post_settings and user_files_unchanged(),'reupgrade lost settings/model data')
                    else:
                        first_state=read(game/'lemmylevni-h024-history/state.json')
                        operation=read(game/'lemmylevni-h024-history'/first_state['lastTransaction']/'operation.json')
                        require(operation['kind']=='install' and not operation['stateBeforeHash'],
                                'fresh fixture does not exercise first-install L11-Rollback fallback')
                        run(name+'-rollback-first-install',args.package,exe,action='rollback')
                        inspect_removed('initial rollback')
                        run(name+'-reinstall-after-rollback',args.package,exe);inspect_current(game,runtime,core,bits,api)
                        require(user_files_unchanged(),'reinstall after first rollback lost user data')
                    settings=(sha(ini),sha(anr_ini),sha(nr_ini))
                    run(name+'-repeat',args.package,exe);inspect_current(game,runtime,core,bits,api)
                    if retired:retired.inspect('repeat')
                    require((sha(ini),sha(anr_ini),sha(nr_ini))==settings and user_files_unchanged(),'repeat changed settings/model asset')
                    if previous:
                        run(name+'-rollback-after-repeat',args.package,exe,action='rollback')
                        for path,digest in prior.items():require(path.is_file() and sha(path)==digest,'no-op reinstall hid real upgrade rollback: '+str(path))
                        require((sha(ini),sha(anr_ini),sha(nr_ini))==settings and user_files_unchanged(),'rollback after repeat lost user data')
                        if retired:retired.inspect('rollback-after-repeat',restored=True)
                        run(name+'-reupgrade-after-repeat',args.package,exe);inspect_current(game,runtime,core,bits,api)
                        if retired:retired.inspect('reupgrade-after-repeat')
                    if test_rebuilt_transport:
                        # Repair is the existing repeat-install operation, not a new installer action.
                        sr.unlink()
                        run(name+'-repair-missing-runtime',args.package,exe);inspect_current(game,runtime,core,bits,api)
                        if retired:retired.inspect('repair-missing-runtime')
                        require((sha(ini),sha(anr_ini),sha(nr_ini))==settings and user_files_unchanged(),'repair lost settings/model data')
                    add_later_user_files('before-uninstall')
                    run(name+'-uninstall',args.package,exe,action='uninstall')
                    inspect_removed('uninstall')
                    if retired:
                        retired.inspect('uninstall',installed=False)
                        result['retired_model_cleanup']=retired.finish(test_rebuilt_transport)
                    result['cases'].append(dict(name=name,passed=True,renamed_x64_proxy=bits==64,model_assets_preserved=True,user_files_preserved=True,settings_preserved=True,nr_settings_preserved=True,
                                               missing_runtime_repaired=test_rebuilt_transport,full_runtime_verified=test_rebuilt_transport,
                                               initial_install_rollback_verified=not previous,managed_files_removed=True,
                                               latest_user_files_preserved=True,user_file_creation_stages=user_file_stages,
                                               custom_daniel_paths_preserved=True,
                                               custom_daniel_paths=dict(runtime=custom_runtime,data=custom_data),
                                               preserved_user_files={p:hashlib.sha256(data).hexdigest() for p,data in sorted(user_files.items())},
                                               rollback_core_sha256=prior[core] if previous else None))
                    shutil.rmtree(game)
            paths={'core':'opennr/OptiScaler.dll','host':'opennr/x86/OptiScalerDx9Host.exe','sr':'bundled/OptiScaler/streamline/nvngx_dlss.dll','runtime':'opennr/MochizukiNrRuntime.dll','native':'opennr/MochizukiNative.dll',
                   'official-shader':'mochi110/dlssnr-amd/shaders/runtime/runtime_blit.spv',
                   'legacy-shader':'compat-assets/dlssnr-amd/shaders/runtime/st_guard.spv'}
            if test_dxgi_proxy:paths['proxy']='opennr/x86/dxgi.dll'
            if test_rebuilt_transport:
                paths.update({'d3d9-proxy':'opennr/x86/d3d9.dll','opengl-proxy':'opennr/x86/opengl32.dll',
                              'anr-provider':'bundled/OptiScaler/custom/Apex Neural Rendering FG/dlssg/nvngx_dlssg.dll',
                              'anr-adapter':'bundled/OptiScaler/custom/Apex Neural Rendering FG/dlssg/adapters/pack.nrx',
                              'anr-hdr-program':'bundled/OptiScaler/custom/Apex Neural Rendering FG/dlssg/programs/fg-lite-any-coopmat-scrgb16/pack.nrx'})
            for role,path in paths.items():
                for missing in (False,True):
                    name=('missing-' if missing else 'tampered-')+role
                    if name not in selected:continue
                    candidate=work/name;shutil.copytree(args.package,candidate,copy_function=link_or_copy)
                    changed=candidate/path;changed.unlink()
                    if not missing:changed.write_bytes(b'tampered payload')
                    game=work/(name+'-game');game.mkdir();exe=game/'Game.exe';exe.write_bytes(fx.pe_bytes(['d3d12.dll'],0x8664));before=inventory(game)
                    run(name,candidate,exe,mode='mfg',success=False)
                    require(inventory(game)==before and not(game/'lemmylevni-h024-history').exists(),'bad payload touched target')
                    result['cases'].append(dict(name=name,passed=True,rejected_before_write=True));shutil.rmtree(candidate);shutil.rmtree(game)
            if test_rebuilt_transport:
                for role in ('core','host','runtime','proxy','d3d9-proxy','opengl-proxy'):
                    name='mixed-'+role
                    if name not in selected:continue
                    path=paths[role]
                    previous_sha256,current_sha256=sha(args.base/path),sha(args.package/path)
                    if previous_sha256==current_sha256:
                        result['cases'].append(dict(name=name,passed=True,applicable=False,
                            byte_identical_to_baseline=True,previous_release_binary_rejected=False,
                            sha256=current_sha256,reason='Same bytes; no distinct mixed-version binary to reject.'))
                        print(name+': not applicable (identical bytes; no transaction)',flush=True)
                        continue
                    candidate=work/name;shutil.copytree(args.package,candidate,copy_function=link_or_copy)
                    changed=candidate/path;changed.unlink();shutil.copyfile(args.base/path,changed)
                    game=work/(name+'-game');game.mkdir();exe=game/'Game.exe'
                    exe.write_bytes(fx.pe_bytes(['d3d11.dll','dxgi.dll'],0x14c));before=inventory(game)
                    run(name,candidate,exe,mode='mfg',success=False)
                    require(inventory(game)==before and not(game/'lemmylevni-h024-history').exists(),'mixed payload touched target')
                    result['cases'].append(dict(name=name,passed=True,rejected_before_write=True,
                                               previous_release_binary_rejected=True,applicable=True,byte_identical_to_baseline=False));shutil.rmtree(candidate);shutil.rmtree(game)
        for root in (args.package,args.base):
            require({p.relative_to(root).as_posix():sha(p) for p in root.rglob('*') if p.is_file()}==input_before[str(root)],
                    'installer test modified package input: '+str(root))
        for name,row in retired_inputs.items():
            require(sha(Path(row['path']))==row['sha256'],'Installer test modified retired model input: '+name)
        if retired_inputs:require(result['retired_model_cleanup']['passed'] is True,
                                  'Requested retired model upgrade coverage was not completed')
        require({row['name'] for row in result['cases']}==set(selected)
                and len(result['cases'])==len(selected),'selected installer cases incomplete or duplicated')
        result['input_immutable']=True
        result['passed']=True
    except Exception as exc:
        result['error']=str(exc);raise
    finally:(args.out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
