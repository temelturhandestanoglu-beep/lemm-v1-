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
import shutil
import subprocess
import tempfile
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SCENARIOS=('fresh-native-small','fresh-native-layers','upgrade-compatibility','upgrade-x86-compatibility')

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('package','baseline','models','pwsh','verified-host-fixture','out'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    for key,value in vars(args).items():setattr(args,key,value.resolve())
    b=load('lifecycle110_build',HERE/'build.py')
    before=b.verify_package(args.package);b.c.verify_baseline(args.baseline)
    host_inputs=load('lifecycle110_host',ROOT/'packaging/v238/integrated_fixtures.py')
    host=host_inputs.verified_host(args.verified_host_fixture)
    fx=load('lifecycle110_game',ROOT/'packaging/v11/tests/fixtures.py')
    ini=load('lifecycle110_ini',ROOT/'packaging/v236/test_nr_daniel_install.py')
    # Pins are parsed from the production helper; the preparation report and
    # installer independently verify the bytes using their expected hashes.
    import re
    pins=dict(re.findall(r"^  '(dlssnr-amd/[^']+)'='([a-f0-9]{64})'$",
                         (HERE/'mochi-assets.ps1').read_text(),re.M))
    b.require(len(pins)==11,'Incomplete production model inventory')
    for relative,digest in pins.items():
        source=args.models/relative.removeprefix('dlssnr-amd/')
        b.require(source.is_file() and not source.is_symlink() and b.sha(source)==digest,
                  'Real model fixture changed: '+relative)
    b.require(not args.out.exists(),'Choose a fresh lifecycle evidence directory')
    args.out.mkdir(parents=True)
    result=dict(schema=1,passed=False,package_identity=before,scenarios=[],commands=[],
                powershell_executed=False,windows_executed=False,physical_gpu_executed=False,
                model_tools_executed=False,game_executed=False,model_fixture_sha256=pins,
                scope='Actual installed bytes, active profiles, repeat/repair/rollback/uninstall; verified existing weights, nonexecuted game PE fixtures.')
    env=dict(os.environ,POWERSHELL_TELEMETRY_OPTOUT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',
             VSCMD_SKIP_SENDTELEMETRY='1',POWERSHELL_UPDATECHECK='Off',DOTNET_GCHeapHardLimit='0x20000000')
    def run(name,package,exe,action='install',mode='nr'):
        command=[str(args.pwsh),'-NoProfile','-NonInteractive','-File',str(package/'installer/h024/install.ps1'),
                 '-Target',str(exe),'-Action',action,'-Mode',mode]
        started=time.monotonic()
        done=subprocess.run(command,env=env,capture_output=True,text=True,timeout=600)
        log=name+'.log';(args.out/log).write_text(done.stdout+done.stderr)
        result['powershell_executed']=True
        result['commands'].append(dict(name=name,exit_code=done.returncode,log=log,
            log_sha256=b.sha(args.out/log),seconds=round(time.monotonic()-started,3)))
        b.require(done.returncode==0,'Installer failed: '+name+'; inspect '+log)
        print(name+': PASS',flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix='mochi110-active-',dir=args.out.parent) as temporary:
            work=Path(temporary);env['LOCALAPPDATA']=str(work/'local-app-data')
            host_path=Path(env['LOCALAPPDATA'])/host_inputs.HOST_RELATIVE
            host_path.parent.mkdir(parents=True);host_path.write_bytes(host)
            stage=work/'staging';stage.mkdir();env.update(TMPDIR=str(stage),TMP=str(stage),TEMP=str(stage))
            for scenario in SCENARIOS:
                game=work/scenario;game.mkdir();exe=game/'Game.exe'
                x86='x86' in scenario;upgrade=scenario.startswith('upgrade')
                exe.write_bytes(fx.pe_bytes(['d3d9.dll'] if x86 else ['vulkan-1.dll','version.dll'],0x14c if x86 else 0x8664))
                runtime=game/'OptiScaler64' if x86 else game
                core=runtime/'OptiScaler.dll' if x86 else game/'version.dll'
                if upgrade:run(scenario+'-baseline',args.baseline,exe,mode='mfg')
                runtime.mkdir(parents=True,exist_ok=True)
                profile=runtime/'OptiScaler.ini'
                ini_source=next(row['source'] for row in b.read(args.package/'installer/release-manifest.json')['runtime'] if row['destination']=='OptiScaler.ini')
                data=profile.read_bytes() if profile.exists() else (args.package/ini_source).read_bytes()
                for section,values in {
                    'DlssNr':{'NrBackend':'mochizuki','Enabled':'true','PresentWithoutUpscaler':'true',
                              'MochiEnabled':'true','MochiPresentWithoutUpscaler':'true','MochizukiOriginalModel':'false','MochizukiInt4':'false'},
                    'Mochi110User':{'Keep':'exact bytes; protected'},
                }.items():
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
                for relative in pins:
                    destination=runtime/relative;destination.parent.mkdir(parents=True,exist_ok=True)
                    source=args.models/relative.removeprefix('dlssnr-amd/')
                    # Read-only fixture input; the installer copies/stages it.
                    if destination.exists():destination.unlink()
                    os.link(source,destination)
                save=game/'save.dat';save.write_bytes(b'USER SAVE\x00\xff')
                protected={p:b.sha(p) for p in (profile,network,save)}
                def intact():
                    for p,digest in protected.items():b.require(p.is_file() and b.sha(p)==digest,'User bytes changed: '+str(p))
                    for relative,digest in pins.items():b.require(b.sha(runtime/relative)==digest,'Model bytes changed: '+relative)
                def inspect():
                    intact()
                    b.require(b.sha(core)==b.sha(args.package/'opennr/OptiScaler.dll'),'Wrong installed core')
                    for relative in ('MochizukiNrRuntime.dll','MochizukiNative.dll'):
                        b.require(b.sha(runtime/relative)==b.sha(args.package/'opennr'/relative),'Wrong Mochi binary')
                    receipt=b.read(runtime/'OptiScaler/h024-assets.json')
                    b.require(receipt['product_version']=='1.1' and receipt['available']['mochizuki'] is True,'Selected model not ready')
                    b.require(receipt['mochi110']['missing_selected']==[],'Selected model requirements missing')
                    for row in receipt['mochi110']['required_model_files']:
                        b.require(row in pins and b.sha(runtime/row)==pins[row],'Receipt used a different model')
                    (args.out/(scenario+'-installed-receipt.json')).write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
                run(scenario+'-install',args.package,exe);inspect()
                run(scenario+'-repeat',args.package,exe);inspect()
                if upgrade:
                    run(scenario+'-rollback',args.package,exe,action='rollback');intact()
                    b.require(b.sha(core)==b.sha(args.baseline/'opennr/OptiScaler.dll'),'Rollback did not restore exact rc2 core')
                    b.require(b.sha(runtime/'MochizukiNrRuntime.dll')==b.sha(args.baseline/'opennr/MochizukiNrRuntime.dll'),'Rollback did not restore exact rc2 Mochi runtime')
                    run(scenario+'-reupgrade',args.package,exe);inspect()
                (runtime/'MochizukiNative.dll').unlink()
                shader=runtime/'dlssnr-amd/shaders/runtime/runtime_blit.spv';shader.unlink()
                run(scenario+'-repair',args.package,exe);inspect()
                b.require(b.sha(shader)==b.sha(args.package/'mochi110/dlssnr-amd/shaders/runtime/runtime_blit.spv'),'Official shader not repaired')
                run(scenario+'-uninstall',args.package,exe,action='uninstall');intact()
                b.require(not core.exists() and not (runtime/'MochizukiNative.dll').exists(),'Managed binaries remained after uninstall')
                result['scenarios'].append(dict(name=scenario,passed=True,settings_preserved=True,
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
