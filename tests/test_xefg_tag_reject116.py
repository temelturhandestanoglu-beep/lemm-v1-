#!/usr/bin/env python3
"""1.1.6 G1: XeFG_Dx12::SetResourceInternal records why it declined a tag.

Diagnostics only. (1) The reason recorder itself, (2) every rejecting branch of the
production function records a declared reason and no bare `return false` remains,
(3) the production admission prefix, executed through the existing CPU admission
fixture, records the expected reason while returning exactly what it returned before.
The full return-value behaviour of the function stays covered by the existing admission
tests (xefg_frame_admission_140, test_xefg_bridge_admission_r5hf1, test_xefg_recovery_liveness,
test_mochi110_xefg_admission_status, test_xefg_present_safety22).
"""
import argparse
import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = 'OptiScaler/framegen/xefg/XeFGTagReject.h'
PROVIDER = 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'


def compile_and_run(source, name, out):
    out.mkdir(parents=True, exist_ok=True)
    cpp, exe = out / (name + '.cpp'), out / name
    cpp.write_text(source)
    subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', '-I', str(ROOT), str(cpp), '-o', str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=30)
    print('PASS', name, flush=True)


def enum_values():
    text = (ROOT / HEADER).read_text()
    body = text[text.index('enum class TagReject'):]
    body = body[body.index('{') + 1:body.index('};')]
    return [v.strip() for v in body.split(',') if v.strip()]


def function(src, signature):
    a = src.index(signature)
    b = src.index('{', a)
    depth, e = 1, b + 1
    while depth:
        depth += (src[e] == '{') - (src[e] == '}')
        e += 1
    return src[a:e]


def recorder_test(out):
    values = [v for v in enum_values() if v != 'Count']
    checks = '\n'.join(f'    names.insert(std::string(xefg::TagRejectName(xefg::TagReject::{v})));' for v in values)
    compile_and_run(r'''#include "OptiScaler/framegen/xefg/XeFGTagReject.h"
#include <cassert>
#include <set>
#include <string>
int main(){
    xefg::TagRejectLog log;
    assert(log.Last()==xefg::TagReject::None);
    assert(log.Note(xefg::TagReject::SlotClosed)==false);
    assert(log.Note(xefg::TagReject::SlotClosed)==false);
    assert(log.Note(xefg::TagReject::RegionMismatch)==false);
    assert(log.Last()==xefg::TagReject::RegionMismatch);
    assert(log.Count(xefg::TagReject::SlotClosed)==2 && log.Count(xefg::TagReject::RegionMismatch)==1);
    assert(log.Count(xefg::TagReject::None)==0 && log.Count(xefg::TagReject::Count)==0);
    assert(log.Note(xefg::TagReject::Count)==false && log.Last()==xefg::TagReject::RegionMismatch);
    std::set<std::string> names;
''' + checks + f'''
    assert(names.size()=={len(values)} && !names.contains("Unknown"));
}}
''', 'recorder', out)


def source_test():
    src = (ROOT / PROVIDER).read_text()
    body = function(src, 'bool XeFG_Dx12::SetResourceInternal(')
    assert 'return false' not in body, 'bare return false left in SetResourceInternal'
    declared = set(enum_values()) - {'Count'}
    used = re.findall(r'_tagRejects\.Note\(xefg::TagReject::(\w+)\)', body)
    assert used and set(used) <= declared, sorted(set(used) - declared)
    missing = declared - {'None'} - set(used)
    assert not missing, 'declared reasons never recorded: ' + ', '.join(sorted(missing))
    # SetResource still marks every false result as a rejection, as before.
    wrapper = function(src, 'bool XeFG_Dx12::SetResource(Dx12Resource* inputResource)')
    assert 'if (!result) _admissionRejected = true;' in wrapper
    print('PASS source: %d recorded branches, %d reasons' % (len(used), len(set(used))), flush=True)


def admission_test(out):
    existing = ROOT / 'tests/xefg_frame_admission_140.py'
    tree = ast.parse(existing.read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    namespace = {'__file__': str(existing), 'ROOT': ROOT}
    exec(compile(tree, str(existing), 'exec'), namespace)
    captured = []
    namespace['run'] = lambda source, name: captured.append(source)
    namespace['admission_state_fixture']()
    source = captured[0]
    source = source[:source.rfind('int main(){')]
    old = 'bool CheckTimelineOwner(){return true;}'
    assert source.count(old) == 1
    source = source.replace(old, 'bool timelineOwner=true;bool CheckTimelineOwner(){return timelineOwner;}')
    source += r'''
#define EXPECT(call, reason) do { const auto before=_tagRejects.Count(xefg::TagReject::reason); \
    assert(!(call)); assert(_tagRejects.Last()==xefg::TagReject::reason); \
    assert(_tagRejects.Count(xefg::TagReject::reason)==before+1); } while(0)
int main(){
 XeFG_Dx12 f;Resource resource;Dx12Resource r;r.resource=&resource;
 auto key=f.BindSourceFrame(1,7);assert(key);
 EXPECT(f.SetResource(nullptr), NullInput);
 r.frameIndex=4; EXPECT(f.SetResource(&r), BadIndex); r.frameIndex=-1;
 r.type=static_cast<FG_ResourceType>(99); EXPECT(f.SetResource(&r), BadType); r.type=FG_ResourceType::Depth;
 r.resource=nullptr; EXPECT(f.SetResource(&r), NullResource); r.resource=&resource;
 r.validity=FG_ResourceValidity::ValidNow; EXPECT(f.SetResource(&r), InvalidInput);
 r.validity=FG_ResourceValidity::UntilPresent;
 LegacyLatency::timelineOwner=false; EXPECT(f.SetResource(&r), TimelineOwner); LegacyLatency::timelineOwner=true;
 assert(f.SetResource(&r)); // an accepted tag records nothing new
 assert(f.SuppressAdmission()); f._frameCount=2;
 EXPECT(f.SetResource(&r), SuppressedProbe);
}
'''
    compile_and_run(source, 'admission-reasons', out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        out = (args.out or Path(temp)).resolve()
        recorder_test(out)
        source_test()
        admission_test(out)
    print('PASS test_xefg_tag_reject116')


if __name__ == '__main__':
    sys.exit(main())
