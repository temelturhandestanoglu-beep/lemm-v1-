"""D3D12 opt-in counters and offline creation/gap matching. No renderer or ETW needed."""
from pathlib import Path
import argparse
import importlib.util
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
root = parser.parse_args().root.resolve()
hook = (root / 'OptiScaler/hooks/D3D12_Hooks.cpp').read_text(encoding='utf-8')
assert '#include <dlssnr/Creation217.h>' in hook, 'RED: no creation measurements at resource calls'
for method, kind in [('Committed', 'Committed'), ('Placed', 'Placed')]:
    call = hook.index('o_Create' + method + 'Resource(device,')
    begin = hook.rindex('Creation217::Begin()', 0, call)
    end = hook.index('Creation217::End(', call)
    assert begin < call < end < hook.index('ExposureScan::NoteResource', call)
    assert 'Api::' + kind in hook[end:end + 145] and '_ReturnAddress()' in hook[end:end + 145]
assert 'DetourAttach(&(PVOID&) o_CreateGraphicsPipelineState' not in hook
assert 'if (wantSpoof || wantScan)' in hook
assert 'LEMMY_217_TRACE' in hook
assert 'LEMMY_217_TRACE' not in hook[hook.index('auto detourResult = DetourTransactionCommit();',hook.index('if (wantSpoof || wantScan)')):]
cpp = r"""
#include <dlssnr/Creation217.h>
#include <cassert>
#include <thread>
#include <vector>
using namespace DlssNr::Creation217;
int main() {
    assert(!enabled && Begin()==0);
    Meter m;
    m.frequency=10000000;
    m.exe={100,50}; m.mod={200,10};
    assert(m.Classify(100)==0 && m.Classify(149)==0 && m.Classify(150)==2);
    assert(m.Classify(199)==2 && m.Classify(200)==1 && m.Classify(210)==2);
    m.Add(Api::Committed, 100, 1, 20001, true);
    m.Add(Api::Committed, 110, 20001, 40002, false);
    m.Add(Api::Placed, 205, 1000, 2000, false);
    m.Add(Api::Placed, 299, 1, 1, false);
    m.Add(Api::Placed, 299, 100, 1, false);
    m.busy.test_and_set();
    m.Add(Api::Placed, 299, 2, 3, false);
    m.busy.clear();
    Snapshot s{};
    assert(m.Take(50000001, s));
    const auto& e=s[0];
    assert(e.calls==2 && e.failed==1 && e.over==1 && e.total==40001);
    assert(e.start==20001 && e.end==40002);
    assert(s[4].calls==1 && s[4].total==1000 && s[5].calls==1 && !s[5].total && m.drops==2);
    assert(!m.Take(50000002, s));
    std::atomic_bool done{false};
    unsigned long long observed=0;
    std::thread reader([&](){
        Tick now=100000002;
        while(!done.load()) {
            if(m.Take(now,s)) observed+=s[3].calls;
            now+=50000001;
        }
    });
    std::vector<std::thread> threads;
    for(int i=0;i<8;++i)threads.emplace_back([&](){
        for(int j=0;j<125000;++j) m.Add(Api::Placed,100,1,2,false);
    });
    for(auto& t:threads)t.join();
    done=true; reader.join();
    assert(m.Take(Tick{1}<<62,s));
    observed+=s[3].calls;
    assert(observed+(m.drops.load()-2)==1000000);
}
"""
with tempfile.TemporaryDirectory() as d:
    binpath = Path(d) / 'creation'
    subprocess.run(['g++','-std=c++20','-pthread','-O2','-Wall','-Wextra','-Werror','-no-pie',
                    '-fno-sanitize-recover=all','-fsanitize=address,undefined','-I'+str(root/'OptiScaler'),
                    '-x','c++','-','-o',str(binpath)],input=cpp.encode(),check=True)
    subprocess.run([str(binpath)],check=True)
spec = importlib.util.spec_from_file_location('analyze217', root / 'tools/creation217.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
analyze = module.analyze
hitch = 'INFO LemmyHitch217 series=XeFG-input epoch=7 prev_id=1 id=2 start_us=100000 end_us=160000 gap_us=60000 sync_us=200000 sync_qpc=3000000 qpc_freq=10000000 sync_error_us=3'
create = 'INFO LemmyCreate217 pid=66 api=committed origin=exe n=20 failed=1 over2ms=2 ticks=90000 peak_start=2030000 peak_end=2070000 qpc_freq=10000000 dropped_total=2'
mod = create.replace('origin=exe', 'origin=mod').replace('peak_start=203','peak_start=183').replace('peak_end=207','peak_end=187')
other = create.replace('committed', 'placed').replace('origin=exe','origin=other')
trace = ['D3D12Trace217 pid=66 qpc_freq=10000000 lost=0',
         '155 65 2030000 0','156 65 2110000 0',
         '157 70 2030000 1','158 70 2060000 1',
         '72 70 2040000 0','91 70 2060000 0',
         '159 71 2499990 0','160 71 2500000 0',
         '155 66 3000000 0','156 66 3100000 0',
         'D3D12End217 count=10']
r=analyze([hitch,create,mod,other],trace)
assert (r['resource_calls'],r['resource_over_2ms'],r['resource_drops'])==(60,6,2)
assert (r['pso_pairs'],r['pso_over_2ms'],r['etw_lost'],r['etw_unmatched'])==(2,2,0,0)
assert r['etw_heap_events']==r['etw_resource_events']==1
assert r['correlated_hitches']==1
w=r['overlap'][0]
assert w['exe_peaks']==1 and w['other_peaks']==1 and w['mod_peaks']==0
assert w['pso']==1 and w['state']==1 and w['add_state']==1 and w['heap']==1 and w['resource']==1
assert r['resources']['committed/exe']['max_us']==4000
assert r['resources']['committed/exe']['avg_us']==450
assert r['etw_intervals']['pso']['max_us']==10000
assert not analyze([hitch,mod])['correlated_hitches']
for bad in [hitch.replace('sync_error_us=3','sync_error_us=3000'),hitch.replace('freq=10000000','freq=100'),
            hitch.replace('qpc_freq=10000000','qpc_freq=0'),hitch.replace('gap_us=60000 ','gap_us=70000 '), hitch.replace('sync_qpc=3000000','sync_qpc=x')]:
    assert analyze([bad,create],trace)['correlated_hitches']==0
for broken in [trace[:-1],trace[:-2]+[trace[-1]],[trace[0].replace('66','42')]+trace[1:],
               [trace[0].replace('lost=0','lost=1')]+trace[1:]]:
    assert not analyze([hitch,mod],broken)['pso_pairs']
for invalid in (['155 65 2030000 0','156 65 2080000 1'],
                ['155 65 2030000 0','156 66 2080000 0'],
                ['155 65 2030000 0','156 65 2000000 0']):
    x=analyze([hitch,create],[trace[0],*invalid,'D3D12End217 count=2'])
    assert not x['pso_pairs'] and x['etw_unmatched']==2
assert not analyze([hitch,create.replace('peak_start=2030000 peak_end=2070000','peak_start=2600000 peak_end=2640000')])['correlated_hitches']
assert analyze([hitch,create.replace('peak_start=2030000 peak_end=2070000','peak_start=1800000 peak_end=2000001').replace('ticks=90000','ticks=300000')])['correlated_hitches']==0
r=analyze([],[])
assert r['resource_calls']==r['pso_pairs']==r['correlated_hitches']==0
print('PASS Creation217 disabled path, six aggregate buckets, one million concurrent samples, QPC uncertainty, ETW pairing, loss and scope')
