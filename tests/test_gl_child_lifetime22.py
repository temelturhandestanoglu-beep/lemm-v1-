#!/usr/bin/env python3
"""Production GL child and parent lifecycle bodies with deterministic CPU-only dependencies."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

import sys
sys.dont_write_bytecode = True
from child_presenter_fixture import method, render

ROOT = Path(__file__).resolve().parents[1]

def block(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    depth = 1
    for i in range(opening + 1, len(text)):
        depth += (text[i] == '{') - (text[i] == '}')
        if not depth:
            return text[start:i + 1]
    raise ValueError(signature)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    directory = ROOT / 'OptiScaler/dlssnr/amd'
    paths = {k: directory / v for k,v in {
        'SETTINGS':'ChildFgSettings.h','GL':'FgChildPresenter.h',
        'VK':'VulkanPresentExperimental.cpp','PARENT':'GLPresentExperimental.cpp','PRODUCER':'PresentExperimental.h','LEASE':'GuideReadLease.h'}.items()}
    paths['XELL'] = ROOT/'OptiScaler/low_latency/input/input_xell.cpp'
    sources = {key: path.read_text() for key,path in paths.items()}
    unit = render(ROOT, sources).split('struct VulkanPresenter:')[0]
    unit = unit.replace('struct Config{', 'struct Config{Value<bool> DlssNrEnabled{true}, DlssNrPresent{true};Value<int> AmdNrScale{}, GlFgInputWaitMs{};')
    parent = sources['PARENT']
    producer = sources['PRODUCER']
    fields = parent[parent.index('    std::mutex access;'):parent.index('    void EndGuideRead(')]
    # The mock presenter inherits SDK/Windows fields from a test base class.
    fields = fields.replace('fg { "OpenGL" }', 'fg')
    body = (ROOT/'tests/gl_child_lifetime_fixture.cpp.in').read_text()
    for key, value in {
        'ROUTE_FIELDS': fields, 'END_GUIDE_READ':method(parent,'void EndGuideRead'), 'STOP': method(parent,'void Stop'), 'BUILD':method(parent,'bool Build'),
        'FOLLOW':block(producer,'inline bool Follow('),
        'RENDER_RESOURCE':producer[producer.index('inline bool RenderResource('):producer.index('// The D3D11 colour crossing')],
        'PRODUCER_RESIZE':method(producer,'void BeforeResize'),
        'DELETER': block(parent,'struct RouteDeleter')+';', 'PROCESS':block(parent,'void Process('),
        'WANTED':block(parent,'bool Wanted('), 'PRESENT_GENERATED':block(parent,'void PresentGenerated(')}.items():
        body = body.replace('@'+key+'@',value)
    cpp = out/'gl-child.cpp'
    binary = out/'gl-child'
    cpp.write_text(unit+'\n'+body)
    commands = [['c++', '-include', str(ROOT/'tests/host_progress_boundary_stub.h'),'-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all',
                 '-I'+str(ROOT/'OptiScaler'),str(cpp),'-o',str(binary)], [str(binary)]]
    records = []
    for label, command in zip(['compile','run'],commands):
        result = subprocess.run(command, capture_output=True, text=True)
        log = result.stdout + result.stderr
        (out/(label+'.log')).write_text(log)
        record = {'stage':label,'command':command,'exit':result.returncode}
        match = re.search(r'PASS (\d+) production child/parent scenarios; (\d+) assertions',log)
        if match:
            record.update(scenarios=int(match[1]), assertions=int(match[2]))
        records.append(record)
        print(label,result.returncode,log[-4000:])
        if result.returncode:
            break
    report = {'commands':records,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                                  for p in paths.values()}, 'gpu_executed':False,'sdk_executed':False}
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return records[-1]['exit']

if __name__ == '__main__':
    raise SystemExit(main())
