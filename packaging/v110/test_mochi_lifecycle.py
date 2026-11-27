#!/usr/bin/env python3
"""Actual installer transactions with active Mochi profiles and real pinned weights.

Game PE files are parser fixtures. Existing verified model data is seeded into
the game directory; no Windows executable or GPU is run by this Linux harness.
The separate model-preparation test validates actual weight generation.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SCENARIOS=('fresh-native-small','fresh-native-layers','upgrade-compatibility','upgrade-x86-compatibility')
PROFILE_MANAGED={
    'dlssnr':{'enabled','applyafterrr','presentwithoutupscaler','mochienabled','mochiapplyafterrr',
              'mochipresentwithoutupscaler','nrbackend','h024profileversion'},
    'plugins':{'path','loadasiplugins'},'framegen':{'enabled'},'xefg':{'xefgflipqueue'},'menu':{'language'},
}
USER_PROFILE={'DlssNr':{'MochizukiOriginalModel':'false','MochizukiInt4':'false',
    'MochizukiRenoIntensity':'1.125','MochizukiHistoryStrength':'0.75','MochizukiStabilizerStrength':'0.125'},
    'Mochi110User':{'Keep':'exact bytes; protected'}}

def profile_user_bytes(data):
    """Ignore only the installer's documented activation/metadata keys.

    Every other byte, including unrelated values, comments and line endings,
    stays protected during the first normalization and all later operations.
    """
    section='';kept=[]
    for line in data.splitlines(keepends=True):
        body=line.lstrip(b'\xef\xbb\xbf').strip()
        header=re.match(rb'^\[([^]]+)\]',body)
        if header:section=header[1].decode('ascii').lower()
        key=re.match(rb'^([^=;#]+)=',body)
        if key and key[1].strip().decode('ascii').lower() in PROFILE_MANAGED.get(section,set()):continue
        kept.append(line)
    return b''.join(kept)

def scenario_models(scenario,pins):
    if scenario=='fresh-native-layers':return dict(pins)
    small=scenario=='fresh-native-small'
    return {path:digest for path,digest in pins.items() if ('small' in path.lower())==small}

def expected_selection(scenario):
    if scenario=='fresh-native-layers':return 'native',{
        'dlssnr-amd/CC_SMALL_FP8.bin','dlssnr-amd/CC_SILVER_AARDWOLD.bin',
        'dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED.bin','dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin'}
    if scenario=='fresh-native-small':return 'native',{'dlssnr-amd/CC_SMALL_FP8.bin'}
    return 'compatibility',{'dlssnr-amd/CC_SILVER_AARDWOLD.bin'}

def link_or_copy(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    try:os.link(source,destination)
    except OSError as error:
        import errno
        if error.errno!=errno.EXDEV:raise
        shutil.copyfile(source,destination)

def live_sizes(game):
    result={}
    for parent,directories,files in os.walk(game):
        if Path(parent)==game:directories[:]=[name for name in directories if name!='lemmylevni-h024-history']
        for name in files:
            path=Path(parent)/name
            if path.is_file():result[path.relative_to(game).as_posix()]=path.stat().st_size
    return result

def transaction_budget(before,after,new_generation):
    # Exact copy-root shape of H024: rollback + stage; first install also
    # reconstructs original and two generation copies. Existing durable
    # history is already included in the filesystem's used space.
    margin=32*1024*1024
    if new_generation:return after+2*before+margin,after+4*before+margin
    return max(before,after)+margin,before+after+margin

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('package','baseline','models','pwsh','verified-host-fixture','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--temp-root',type=Path,default=Path(tempfile.gettempdir()),
                        help='Existing directory for actual transaction staging; may be on another filesystem.')
    args=parser.parse_args()
    for key,value in vars(args).items():setattr(args,key,value.resolve())
    b=load('lifecycle110_build',HERE/'build.py')
    b.require(os.name=='posix','This bounded fixture prohibits Windows PE model execution and runs on the POSIX harness')
    b.require(all(not args.out.is_relative_to(path) and not path.is_relative_to(args.out) for path in (args.package,args.baseline,args.models,ROOT)),
              'Lifecycle evidence must be disjoint from all source/package/model inputs')
    before=b.verify_package(args.package);b.c.verify_baseline(args.baseline)
    host_inputs=load('lifecycle110_host',ROOT/'packaging/v238/integrated_fixtures.py')
    host=host_inputs.verified_host(args.verified_host_fixture)
    fx=load('lifecycle110_game',ROOT/'packaging/v11/tests/fixtures.py')
    ini=load('lifecycle110_ini',ROOT/'packaging/v236/test_nr_daniel_install.py')
    # Pins are parsed from the production helper; the preparation report and
    # installer independently verify the bytes using their expected hashes.
    pins=dict(re.findall(r"^  '(dlssnr-amd/[^']+)'='([a-f0-9]{64})'$",
                         (HERE/'mochi-assets.ps1').read_text(),re.M))
    b.require(len(pins)==7,'Incomplete official model inventory or retired model included')
    for relative,digest in pins.items():
        source=args.models/relative.removeprefix('dlssnr-amd/')
        b.require(source.is_file() and not source.is_symlink() and b.sha(source)==digest,
                  'Real model fixture changed: '+relative)
    b.require(not args.out.exists(),'Choose a fresh lifecycle evidence directory')
    args.out.mkdir(parents=True)
    result=dict(schema=1,passed=False,package_identity=before,scenarios=[],commands=[],
                disk_budgets=[],
                powershell_executed=False,windows_executed=False,physical_gpu_executed=False,
                model_tools_executed=False,game_executed=False,model_fixture_sha256=pins,
                scope='Actual installed bytes, active profiles, repeat/repair/rollback/uninstall; external verified model inputs and an existing user model, nonexecuted game PE fixtures.')
    env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',
             VSCMD_SKIP_SENDTELEMETRY='1',POWERSHELL_UPDATECHECK='Off',DOTNET_GCHeapHardLimit='0x20000000')
    model_pool=None;tool_attempt=None;current_models={}
    def run(name,package,exe,action='install',mode='nr'):
        command=[str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(package/'installer/h024/install.ps1'),
                 '-Target',str(exe),'-Action',action,'-Mode',mode]
        if package==args.package:command+=['-Models',str(model_pool)]
        live=live_sizes(exe.parent);projected=dict(live)
        if action=='install':
            prefix=runtime.relative_to(exe.parent).as_posix();prefix='' if prefix=='.' else prefix+'/'
            for row in b.read(package/'installer/release-manifest.json')['runtime']:
                projected[prefix+row['destination']]=(package/row['source']).stat().st_size
            projected[core.relative_to(exe.parent).as_posix()]=(package/'opennr/OptiScaler.dll').stat().st_size
            if package==args.package:
                for relative in current_models:projected[prefix+relative]=(args.models/relative.removeprefix('dlssnr-amd/')).stat().st_size
        initial=not (exe.parent/'lemmylevni-h024-history/state.json').exists()
        game_need,temp_need=transaction_budget(sum(live.values()),sum(projected.values()),initial and action=='install')
        game_free=shutil.disk_usage(exe.parent).free;temp_free=shutil.disk_usage(stage).free
        shared=exe.parent.stat().st_dev==stage.stat().st_dev
        result['disk_budgets'].append(dict(name=name,live_bytes=sum(live.values()),projected_bytes=sum(projected.values()),
            game_additional_bytes=game_need,temporary_additional_bytes=temp_need,game_free_bytes=game_free,
            temporary_free_bytes=temp_free,shared_volume=shared))
        b.require((game_free>=game_need+temp_need) if shared else (game_free>=game_need and temp_free>=temp_need),
                  'Insufficient transaction space before '+name+': additional game='+str(game_need)+', staging='+str(temp_need)+
                  '; free game='+str(game_free)+', staging='+str(temp_free)+', shared='+str(shared))
        started=time.monotonic()
        done=subprocess.run(command,env=env,capture_output=True,text=True,timeout=600)
        log=name+'.log';(args.out/log).write_text(done.stdout+done.stderr)
        result['powershell_executed']=True
        result['commands'].append(dict(name=name,exit_code=done.returncode,log=log,
            log_sha256=b.sha(args.out/log),seconds=round(time.monotonic()-started,3)))
        b.require(not tool_attempt.exists(),'Unexpected model-tool attempt; no model PE was executed: '+name)
        b.require(done.returncode==0,'Installer failed: '+name+'; inspect '+log)
        print(name+': PASS',flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix='mochi110-active-',dir=args.out.parent) as temporary, \
             tempfile.TemporaryDirectory(prefix='mochi110-model-input-',dir=args.models.parent) as inputs, \
             tempfile.TemporaryDirectory(prefix='mochi110-staging-',dir=args.temp_root) as staging:
            work=Path(temporary);env['LOCALAPPDATA']=str(work/'local-app-data')
            host_path=Path(env['LOCALAPPDATA'])/host_inputs.HOST_RELATIVE
            host_path.parent.mkdir(parents=True);host_path.write_bytes(host)
            # H024 copies and replaces roots; it does not rename across volumes.
            stage=Path(staging);env.update(TMPDIR=str(stage),TMP=str(stage),TEMP=str(stage))
            tool_attempt=work/'unexpected-model-tool.txt'
            guard=work/'reject-model-tool';guard.write_text('#!/bin/sh\nprintf "%s\\n" "blocked model tool" >> '+shlex.quote(str(tool_attempt))+'\nexit 86\n');guard.chmod(0o700)
            env['LEMMYLEVNI_WINDOWS_RUNNER']=str(guard)
            # A valid explicit Daniel data preference avoids repeatedly copying
            # unrelated vendor weights into this Mochi lifecycle's history.
            daniel=Path(inputs)/'daniel';daniel.mkdir();index=[]
            for slot,relative,digest in (
                ('nr','Ekler/NeuralHub-NR/nvngx_dlssnr.dll','2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f'),
                ('fg','bundled/OptiScaler/streamline/nvngx_dlssg.dll','8d59d49b36410dd6b62fef2503a5871d347415bd85d943fa0848563a95dd50c7')):
                source=args.package/relative;b.require(b.sha(source)==digest,'Daniel fixture input identity changed')
                target=daniel/source.name;link_or_copy(source,target)
                index+=['['+slot+']','File='+target.name,'Sha256='+digest,'']
            (daniel/'index.ini').write_text('\r\n'.join(index),encoding='utf-16')
            for scenario in SCENARIOS:
                game=work/scenario;game.mkdir();exe=game/'Game.exe'
                x86='x86' in scenario;upgrade=scenario.startswith('upgrade')
                exe.write_bytes(fx.pe_bytes(['d3d9.dll'] if x86 else ['vulkan-1.dll','version.dll'],0x14c if x86 else 0x8664))
                runtime=game/'OptiScaler64' if x86 else game
                core=runtime/'OptiScaler.dll' if x86 else game/'version.dll'
                runtime.mkdir(parents=True,exist_ok=True)
                profile=runtime/'OptiScaler.ini'
                ini_source=next(row['path'] for row in b.read(args.package/'installer/release-manifest.json')['files'] if row['path']=='opennr/OptiScaler.ini')
                data=profile.read_bytes() if profile.exists() else (args.package/ini_source).read_bytes()
                data=ini.put_ini(data,'DanielMFG','DataPath',str(daniel));profile.write_bytes(data)
                if upgrade:run(scenario+'-baseline',args.baseline,exe,mode='mfg');data=profile.read_bytes()
                for section,values in dict(USER_PROFILE,**{
                    'DlssNr':{'NrBackend':'mochizuki','Enabled':'true','PresentWithoutUpscaler':'true',
                              'MochiEnabled':'true','MochiPresentWithoutUpscaler':'true',**USER_PROFILE['DlssNr']},
                }).items():
                    for key,value in values.items():data=ini.put_ini(data,section,key,value)
                profile.write_bytes(data)
                network=runtime/'dlssnr-amd.ini'
                if upgrade:
                    settings='; Old custom choices must remain exact during installation\r\n[Network]\r\nModel=CC_SILVER_AARDWOLD\r\nOptimized=0\r\n[NRFast]\r\nMode=0\r\n[Unknown]\r\nKeep=before\r\n'
                else:
                    settings='; Native controls and comments\r\n[Lemmylevni]\r\nSettingsSchema=110\r\nAdapter=native\r\n[Network]\r\nModel=CC_SMALL_FP8\r\n[Unknown]\r\nKeep=before\r\n'
                    if scenario.endswith('layers'):
                        settings+='[NRControl]\r\nLayers=1\r\n[Layer1]\r\nNetwork=CC_SMALL_FP8\r\n[Layer2]\r\nNetwork=CC_SILVER_AARDWOLD_OPTIMIZED\r\n[CC_SILVER_AARDWOLD_OPTIMIZED]\r\nLayers=3\r\n'
                network.write_bytes(settings.encode())
                current_models=scenario_models(scenario,pins);model_pool=Path(inputs)/scenario;model_pool.mkdir()
                for relative in current_models:
                    destination=model_pool/relative.removeprefix('dlssnr-amd/')
                    source=args.models/relative.removeprefix('dlssnr-amd/')
                    link_or_copy(source,destination)
                # Preserve one actual pre-existing user pack across all phases.
                user_model=runtime/'dlssnr-amd'/('dlssnr.bin' if upgrade else 'CC_SMALL_FP8.bin')
                source_key='dlssnr-amd/CC_SILVER_AARDWOLD.bin' if upgrade else 'dlssnr-amd/CC_SMALL_FP8.bin'
                if user_model.exists():user_model.unlink()
                link_or_copy(args.models/source_key.removeprefix('dlssnr-amd/'),user_model)
                save=game/'save.dat';save.write_bytes(b'USER SAVE\x00\xff')
                protected={p:b.sha(p) for p in (network,save,user_model)}
                protected_profile=profile_user_bytes(profile.read_bytes());normalized_profile=None
                def intact():
                    for p,digest in protected.items():b.require(p.is_file() and b.sha(p)==digest,'User bytes changed: '+str(p))
                    b.require(profile_user_bytes(profile.read_bytes())==protected_profile,'Unrelated profile bytes changed')
                    parsed=ini.parse_ini(profile.read_bytes())
                    for section,values in USER_PROFILE.items():
                        for key,value in values.items():b.require(parsed[section][key]==value.split(';',1)[0].strip(),'User preference changed: '+section+'.'+key)
                    b.require(parsed['DanielMFG']['DataPath']==str(daniel),'Explicit data preference changed')
                    if normalized_profile:b.require(b.sha(profile)==normalized_profile,'Normalized profile changed after the first installation')
                    for relative,digest in current_models.items():b.require(b.sha(args.models/relative.removeprefix('dlssnr-amd/'))==digest,'External model input changed: '+relative)
                def inspect():
                    intact()
                    parsed=ini.parse_ini(profile.read_bytes())
                    for section,values in {'DlssNr':{'Enabled':'true','NrBackend':'mochizuki','PresentWithoutUpscaler':'true','MochiEnabled':'true','MochiPresentWithoutUpscaler':'true','H024ProfileVersion':'1'},
                        'FrameGen':{'Enabled':'false'},'Plugins':{'Path':'OptiScaler/plugins','LoadAsiPlugins':'true'},'Menu':{'Language':'tr'}}.items():
                        for key,value in values.items():b.require(parsed[section][key]==value,'Incorrect installer normalization: '+section+'.'+key)
                    b.require(b.sha(core)==b.sha(args.package/'opennr/OptiScaler.dll'),'Wrong installed core')
                    for relative,source in (('MochizukiNrRuntime.dll','MochizukiNrRuntime.dll'),
                                            ('dlssnr-amd/lemmylevni/MochizukiNative.dll','MochizukiNative.dll')):
                        b.require(b.sha(runtime/relative)==b.sha(args.package/'opennr'/source),'Wrong Mochi binary')
                    receipt=b.read(runtime/'OptiScaler/h024-assets.json')
                    b.require(receipt['product_version']=='1.1' and receipt['available']['mochizuki'] is True,'Selected model not ready')
                    b.require(receipt['mochi110']['missing_selected']==[],'Selected model requirements missing')
                    adapter,required=expected_selection(scenario)
                    b.require(receipt['mochi110']['adapter']==adapter and set(receipt['mochi110']['required_model_files'])==required,
                              'Installer chose a different source adapter or model family/quality')
                    for relative,digest in current_models.items():b.require(b.sha(runtime/relative)==digest,'Installed model bytes changed: '+relative)
                    if scenario=='fresh-native-small':
                        b.require(receipt['mochi110']['available']['CC_SILVER_AARDWOLD'] is False and
                                  all(not (runtime/relative).exists() for relative in pins if relative not in current_models),
                                  'Native Small unexpectedly required or prepared the Silver family')
                    for row in receipt['mochi110']['required_model_files']:
                        b.require(row in pins and b.sha(runtime/row)==pins[row],'Receipt used a different model')
                    (args.out/(scenario+'-installed-receipt.json')).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
                run(scenario+'-install',args.package,exe);inspect();normalized_profile=b.sha(profile)
                run(scenario+'-repeat',args.package,exe);inspect()
                if upgrade:
                    run(scenario+'-rollback',args.package,exe,action='rollback');intact()
                    b.require(b.sha(core)==b.sha(args.baseline/'opennr/OptiScaler.dll'),'Rollback did not restore exact rc2 core')
                    b.require(b.sha(runtime/'MochizukiNrRuntime.dll')==b.sha(args.baseline/'opennr/MochizukiNrRuntime.dll'),'Rollback did not restore exact rc2 Mochi runtime')
                    run(scenario+'-reupgrade',args.package,exe);inspect()
                (runtime/'dlssnr-amd/lemmylevni/MochizukiNative.dll').unlink()
                shader=runtime/'dlssnr-amd/shaders/runtime/runtime_blit.spv';shader.unlink()
                run(scenario+'-repair',args.package,exe);inspect()
                b.require(b.sha(shader)==b.sha(args.package/'mochi110/dlssnr-amd/shaders/runtime/runtime_blit.spv'),'Official shader not repaired')
                run(scenario+'-uninstall',args.package,exe,action='uninstall');intact()
                b.require(not core.exists() and not (runtime/'dlssnr-amd/lemmylevni/MochizukiNative.dll').exists(),'Managed binaries remained after uninstall')
                result['scenarios'].append(dict(name=scenario,passed=True,settings_preserved=True,
                    first_profile_normalization_verified=True,subsequent_profile_exact_bytes=True,
                    existing_user_model_sha256=protected[user_model],verified_input_models=current_models,
                    actual_model_bytes_preserved=True,repair_verified=True,rollback_verified=upgrade))
                shutil.rmtree(game)
            b.require(host_inputs.verified_host(host_path)==host,'Host fixture changed')
        b.require(b.verify_package(args.package)==before,'Package changed during lifecycle tests')
        result['passed']=True
    except Exception as error:
        result['error']=str(error);raise
    finally:
        (args.out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return 0

if __name__=='__main__':raise SystemExit(main())
