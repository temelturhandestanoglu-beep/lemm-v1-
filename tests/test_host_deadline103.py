#!/usr/bin/env python3
"""Exercise production Bridge control flow and isolated wire worker with CPU OS fixtures."""
import argparse
import os
import json
import subprocess
from pathlib import Path
import test_host_deadline102 as previous

ROOT = previous.ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    bridge = (ROOT / 'tools/dx9-x86/bridge.h').read_text()
    probe = previous.ACK.replace("// @IPC_HELPERS@",previous.bridge_helpers(bridge))
    for tag, method in [('IPC_DEADLINE','uint64_t IpcDeadline()'), ('DOWN','void Down()'),
                        ('FAULT','void Fault('), ('ANSWER','bool Answer()'), ('DROP','void Drop()'),
                        ('ENSURE','bool Ensure(')]:
        probe = probe.replace('// @'+tag+'@', previous.definition(bridge,'    '+method))
    fixtures = ROOT/'tests/host_deadline103'
    proxy = (ROOT/'tools/dx9-x86/proxy.cpp').read_text()
    tail = (fixtures/'native.cpp.in').read_text().replace('// @PRESENT@',
             previous.definition(proxy, 'HRESULT STDMETHODCALLTYPE HookPresent('))
    probe = probe[:probe.index('int main(')] + tail
    cpp = output/'bridge103.cpp'
    cpp.write_text(probe)
    binary = output/'bridge103'
    subprocess.run(['c++','-std=c++20',str(cpp),'-o',str(binary)],check=True)
    records = []
    def run_case(binary, name):
        cp = subprocess.run([str(binary),name],capture_output=True,text=True,timeout=10,
                            env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        (output/(name+'.log')).write_text(cp.stdout+cp.stderr)
        print(name,cp.returncode,cp.stderr)
        records.append({'case':name,'exit_code':cp.returncode})

    for name in ('bridge-soft-real-then-retire','bridge-resize-while-pending','bridge-hard-stall','bridge-core-rejected'):
        run_case(binary, name)
    host = (ROOT/'tools/dx9-x86/host.cpp').read_text()
    case = host[host.index('            case Kind::LifecycleFrame:'):host.index('            case Kind::IdentifiedFrame:')]
    cpp = output/'host103.cpp'
    cpp.write_text((fixtures/'host.cpp.in').read_text().replace('// @CASE@',case).replace(
        '@HOST_PROGRESS_HEADER@', str(ROOT/'OptiScaler/diagnostics/HostProgress.h')))
    binary = output/'host103'
    subprocess.run(['c++','-std=c++20','-fshort-wchar','-pthread','-I'+str(fixtures),
                    '-I'+str(ROOT/'tools/dx9-x86'),str(cpp),'-o',str(binary)],check=True)
    for name in ('host-valid','host-old-session','host-unbuilt','host-stale-render','host-stale-present',
                 'host-stale-viewport','host-stale-stage','host-stale-frame','host-session','host-no-deadline'):
        run_case(binary, name)
    binary = output/'exchange103'
    subprocess.run(['c++','-std=c++20','-fshort-wchar','-pthread','-fsanitize=address,undefined',
                    '-fno-pie','-no-pie','-I'+str(fixtures),'-I'+str(ROOT/'tools/dx9-x86'),
                    str(fixtures/'exchange.cpp'),'-o',str(binary)],check=True)
    for name in ('exact','partial-write','partial-read','hang','death','session','generation',
                 'viewport','present','render','duplicate','early','future','74','76','199','201',
                 'late-transport','startup-slow'):
        run_case(binary,name)
    (output/'results.json').write_text(json.dumps({'cases':records,'windows_executed':False,
                              'gpu_executed':False},indent=2)+'\n')
    return int(any(case['exit_code'] for case in records))


if __name__ == '__main__':
    raise SystemExit(main())
