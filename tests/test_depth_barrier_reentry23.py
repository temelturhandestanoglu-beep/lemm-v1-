#!/usr/bin/env python3
"""Execute the actual ResourceBarrier callback against explicit reentry traces.

The callback is byte-exact. The raw D3D12 continuation and tracker are observation
boundaries; this CPU test does not submit D3D12 or prove arbitrary wrapper types.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

SOURCE = 'OptiScaler/hooks/D3D12_Hooks.cpp'
TEMPLATE = r'''
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>
#include <vector>
#define STDMETHODCALLTYPE
using UINT=unsigned;
struct ID3D12GraphicsCommandList {unsigned id;};
struct D3D12_RESOURCE_BARRIER {unsigned tag;};
struct Observation {const char* kind;unsigned object,count,payload;};
static std::vector<Observation> observations;
static ID3D12GraphicsCommandList outer{1},inner{2};
static D3D12_RESOURCE_BARRIER first[]={{10},{11}},second[]={{20},{21}};
static std::string mode;
static unsigned rawDepth=0;
static void STDMETHODCALLTYPE hkResourceBarrier(ID3D12GraphicsCommandList*,UINT,const D3D12_RESOURCE_BARRIER*);
static void Raw(ID3D12GraphicsCommandList* list,UINT count,const D3D12_RESOURCE_BARRIER* barriers){
    observations.push_back({"raw",list->id,count,barriers[0].tag});
    struct Depth {Depth(){++rawDepth;}~Depth(){--rawDepth;}} depth;
    if(rawDepth==1){
        if(mode=="same")hkResourceBarrier(&inner,count,barriers);
        else if(mode=="different")hkResourceBarrier(&inner,count,second);
        else if(mode=="different-count")hkResourceBarrier(&inner,2,barriers);
        else if(mode=="throw")throw std::runtime_error("controlled raw exception");
    }
}
static auto o_ResourceBarrier=Raw;
namespace Dx12SceneDepth {
struct Tracker {
    static Tracker& Instance(){static Tracker tracker;return tracker;}
    void OnBarrier(ID3D12GraphicsCommandList* list,UINT count,const D3D12_RESOURCE_BARRIER* barriers,decltype(o_ResourceBarrier)){
        observations.push_back({"observe",list->id,count,barriers[0].tag});
    }
};
}
@HOOK@
int main(int argc,char** argv){
    if(argc!=2)return 2;
    const std::string name=argv[1];bool caught=false;
    if(name=="direct")mode="direct";
    else if(name=="same-payload")mode="same";
    else if(name=="different-array")mode="different";
    else if(name=="different-count")mode="different-count";
    else if(name=="later-reuse")mode="direct";
    else if(name=="exception-reuse")mode="throw";
    else return 2;
    try{hkResourceBarrier(&outer,1,first);}catch(const std::runtime_error&){caught=true;}
    if(name=="later-reuse"||name=="exception-reuse"){
        mode="direct";hkResourceBarrier(&outer,1,first);
    }
    std::cout<<"{\"case\":"<<std::quoted(name)<<",\"caught\":"<<(caught?"true":"false")<<",\"raw_depth\":"<<rawDepth<<",\"events\":[";
    bool comma=false;for(const auto& event:observations){if(comma)std::cout<<',';comma=true;
        std::cout<<'['<<std::quoted(event.kind)<<','<<event.object<<','<<event.count<<','<<event.payload<<']';}
    std::cout<<"]}\n";
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--revision', help='Read an historical Git blob without changing the working tree')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    data = (subprocess.check_output(['git', '-C', str(repo), 'show', f'{args.revision}:{SOURCE}'])
            if args.revision else (repo / SOURCE).read_bytes())
    marker = b'static void STDMETHODCALLTYPE hkResourceBarrier('
    end_marker = b'\nstatic ULONG WINAPI hkListRelease('
    if data.count(marker) != 1 or data.count(end_marker) != 1:
        raise ValueError('callback extraction is missing or ambiguous')
    start, end = data.index(marker), data.index(end_marker)
    body = data[start:end]
    cpp = TEMPLATE.encode().replace(b'@HOOK@', body)
    if cpp.count(body) != 1:
        raise ValueError('callback was altered or duplicated')
    digest = lambda value: hashlib.sha256(value).hexdigest()
    manifest = dict(schema=1, source=SOURCE, revision=args.revision or 'working-tree', source_sha256=digest(data),
                    byte_start=start, byte_end=end, first_line=data[:start].count(b'\n') + 1,
                    last_line=data[:end].count(b'\n') + 1, extraction_sha256=digest(body), generated_sha256=digest(cpp),
                    proof_scope='Actual hook callback control flow with controlled raw continuation and tracker observer; CPU only')
    (out / 'input-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    source, exe = out / 'barrier_reentry.cpp', out / 'barrier_reentry'
    source.write_bytes(cpp)
    command = [os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(exe)]
    (out / 'compile.json').write_text(json.dumps(command, indent=2) + '\n')
    compile_result = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
    if compile_result.returncode:
        print(compile_result.stdout + compile_result.stderr)
        return 2
    raw = ['raw', 1, 1, 10]
    observe = ['observe', 1, 1, 10]
    expected = {
        'direct': [raw, observe],
        'same-payload': [raw, ['raw', 2, 1, 10], observe],
        'different-array': [raw, ['raw', 2, 1, 20], ['observe', 2, 1, 20], observe],
        'different-count': [raw, ['raw', 2, 2, 10], ['observe', 2, 2, 10], observe],
        'later-reuse': [raw, observe, raw, observe],
        'exception-reuse': [raw, raw, observe],
    }
    results = []
    for name, wanted in expected.items():
        run = subprocess.run([str(exe), name], capture_output=True, text=True, timeout=10)
        errors = []
        try: value = json.loads(run.stdout)
        except ValueError: value = {}; errors.append('missing JSON receipt')
        if run.returncode: errors.append(f'exit {run.returncode}')
        for key, want in dict(case=name, caught=name == 'exception-reuse', raw_depth=0, events=wanted).items():
            if value.get(key) != want:
                errors.append(f'{key}: expected {want!r}, got {value.get(key)!r}')
        results.append(dict(case=name, passed=not errors, expected=wanted, observed=value, errors=errors,
                            stdout=run.stdout, stderr=run.stderr, exit=run.returncode))
        print(('PASS ' if not errors else 'FAIL ') + name)
        for error in errors: print('  ' + error)
    result = dict(schema=1, passed=sum(row['passed'] for row in results), total=len(results),
                  extraction_sha256=digest(body), executable_sha256=digest(exe.read_bytes()), cases=results)
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f"{result['passed']}/{result['total']} reentry cases passed")
    return 0 if result['passed'] == result['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
