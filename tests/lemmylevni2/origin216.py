"""Prove the exported source serial with the production Frame Reuse scheduler, on a Vulkan recording stub."""
import os
from pathlib import Path
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
stub = here / 'frame_reuse_anchor'
core = root / 'third_party/mochizuki/windows/src/core'
api = root / 'OptiScaler/dlssnr/backend/mochizuki_runtime'
runtime = (api / 'MochizukiNrRuntime.cpp').read_text(encoding='utf-8')
fixture = (stub / 'anchor_test.cpp').read_text(encoding='utf-8')


def cut(start, end, src=runtime):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


# Keep the test in sync with the host's actual result, not a prediction made from mode or next_late.
assert 'next.origin.current_id = info->frame_id;' in runtime
assert 'runtime->reuseOrigins.Record(job.origin, sf.reset, rs.frame_reuse_mode, result, calls);' in runtime
assert 'pendingJobInfo.inputId = frameId;' in (api.parent / 'MochizukiBackend.cpp').read_text()
cpp = r"""
#include "MochizukiNrApi.h"
#include "MochizukiNrControls.h"
#include <cassert>
#include <mutex>
#include <atomic>
@helpers@
} // namespace

@origins@
@job_handle@
struct ID3D12CommandQueue {};
struct Job {
    bool enqueued=false;
    uint32_t state=MZ_NR_JOB_CONSUMER_COMPLETE;
    MochizukiNrFrameOrigin origin{};
    struct { bool enabled=true,apply_model=true; } controls;
};
struct Session {
    Job job;
    uint64_t jobGen=0, submittedGen=0, retiredGen=0, orphanGen=0;
    bool seedRestoredOutput=false,resetPending=false,orphaned=false,untrackedProducer=false,missingProducer=false;
    std::mutex jobMutex;
    ID3D12CommandQueue *queue=nullptr;
    void NoteError(const char*) {}
    ReuseOrigins reuseOrigins;
    Stage* reuse=nullptr;
    uint32_t mode=0;
    bool reset=false,fallback=false;
    Stage::Result result{};
    std::atomic<uint32_t> dispatches{0};
    bool Enqueue(ID3D12CommandQueue*,std::string&){
        auto* runtime=this;
        if(reuse) reuseOrigins.Record(job.origin,reset,mode,result,dispatches.load());
        @direct@
        // The recording has decided on an origin, but the submission is still unconfirmed.
        MochizukiNrFrameOrigin early{sizeof(early)};
        assert(MochizukiNrGetFrameOrigin(this,JobHandle(jobGen),&early)==MZ_NR_INVALID_ARGUMENT);
        if(fallback){
            @fallback@
            return false;
        }
        return true;
    }
    void prepare(uint64_t id) {
        ++jobGen;
        job={};
        job.origin.current_id=id;
    }
};
template <class F> int32_t Guard(Session*,F f){ return f(); }
int32_t Fail(int32_t status,const char*){return status;}
void SetError(const char*){}
@enqueue@
@retire@
extern "C" @export@
static_assert(sizeof(MochizukiNrFrameOrigin)==24 && MZ_NR_ABI_VERSION==1);
MochizukiNrFrameOrigin submit(Session& s){
    void* job=JobHandle(s.jobGen);
    MochizukiNrFrameOrigin out{sizeof(out)};
    assert(MochizukiNrGetFrameOrigin(&s,job,&out)==MZ_NR_INVALID_ARGUMENT);
    assert(EnqueueNetwork(&s,job,nullptr)==MZ_NR_OK);
    assert(MochizukiNrGetFrameOrigin(&s,JobHandle(s.jobGen-1),&out)==MZ_NR_INVALID_ARGUMENT);
    assert(MochizukiNrGetFrameOrigin(nullptr,job,&out)==MZ_NR_INVALID_ARGUMENT);
    assert(MochizukiNrGetFrameOrigin(&s,job,nullptr)==MZ_NR_INVALID_ARGUMENT);
    --out.struct_size;
    assert(MochizukiNrGetFrameOrigin(&s,job,&out)==MZ_NR_INVALID_ARGUMENT);
    ++out.struct_size;
    assert(MochizukiNrGetFrameOrigin(&s,job,&out)==MZ_NR_OK && out.struct_size==sizeof(out));
    assert(Retire(&s,job)==MZ_NR_OK);
    assert(MochizukiNrGetFrameOrigin(&s,job,&out)==MZ_NR_INVALID_ARGUMENT);
    return out;
}

void verify(const nr::HostDevice& host,const std::string& shaders,const Mode& m){
    @config@
    Session s;
    s.mode=m.mode;
    s.reuse=&stage;
    uint32_t age=uni ? 0 : whole ? 1 : 2;
    uint64_t id=(1ull<<33)+121;
    int rebuilt=0;
    for(unsigned f=0,since=0;f<65;++f,++id){
        if(f==26) ++id;
        s.reset=(f==0 || f==9 || f==26 || f==41 || f==51);
        if(s.reset) since=0;
        s.prepare(id);
        StageFrame sf;
        sf.colour=sf.output=colour;
        sf.motion=motion;
        sf.depth=depth;
        sf.motion_scale_x=sf.motion_scale_y=1.f;
        sf.after_upscale=false;
        sf.reset=s.reset;
        s.result=stage.record(new_list(),sf,[f](VkCommandBuffer,const StageFrame&){
            return f==50 ? nr::frame_pair::failed_calls : 1u;
        },{});
        s.dispatches=s.result.network_calls*12;
        s.fallback=f==40;
        auto out=submit(s);
        if(s.fallback || !s.result.ok){
            assert(!out.current_id && !out.source_id);
        }else{
            assert(out.current_id==id);
            if(since<age) assert(!out.source_id && !out.age);
            else {
                assert(out.source_id==id-age && out.age==age);
                if(!s.dispatches.load()) ++rebuilt;
            }
        }
        ++since;
    }
    assert(rebuilt>0);
}

int main(){
    @host@
    for(const auto& m:modes) verify(host,shaders.string(),m);
    // The input ring is evidence, not just current_id - age. Reject missing inputs and model bypass.
    ReuseOrigins history;
    Stage::Result r;
    r.completed=true;
    for(uint64_t id:{100,101,104,105,106,107,108}){
        r.shown_late=2;
        MochizukiNrFrameOrigin out{sizeof(out),0,id,0};
        history.Record(out,id==100,0,r,id==107 ? 0 : 16);
        assert(out.source_id==(id==106 ? 104u : 0u));
    }
    // No reuse: a disabled model, zero dispatches or an OK-with-passthrough is not a real answer.
    Session s;
    for(unsigned f=1;f<=6;++f){
        s.prepare(f);
        s.job.controls.enabled=f!=2;
        s.job.controls.apply_model=f!=3;
        s.dispatches=f==4?0:12;
        s.fallback=f==5;
        auto out=submit(s);
        assert(out.source_id==((f==1 || f==6)?f:0u) && !out.age);
    }
    std::puts("PASS origin216: four real Frame Reuse schedules, warm-up, resets, gaps, partial failure, bypass, retired/stale jobs");
}
"""
cpp = (cpp.replace('@helpers@', cut('#include "nr_frame_pair.hpp"', 'Outcome run(', fixture))
       .replace('@host@', cut('// Dummy SPIR-V', '// Reachable:', fixture))
       .replace('@config@', cut('using namespace nr::frame_reuse;', '    long long history', fixture))
       .replace('@origins@', cut('struct ReuseOrigins', '// A network and, with the RenoDX stage'))
       .replace('@job_handle@', cut('void* JobHandle(uint64_t gen)', '\n'))
       .replace('@direct@', cut('if (!runtime->reuse && job.controls.enabled', 'const nr::Preprocess& prep'))
       .replace('@fallback@', cut('job.origin = {};', 'Passthrough(producer, sub);'))
       .replace('@enqueue@', cut('int32_t EnqueueNetwork(', 'int32_t RecordOutputs('))
       .replace('@retire@', cut('int32_t Retire(', 'int32_t ResetHistory('))
       .replace('@export@', cut('int32_t MochizukiNrGetFrameOrigin(', 'extern "C" __declspec(dllexport)')))
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path / 'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-std=c++20', '-pthread', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-misleading-indentation',
                    '-Wno-missing-field-initializers', '-Wno-sign-compare', '-Wno-unused-function', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'],
                    '-I', str(api), '-I', str(core), '-I', str(stub), 'test.cpp', str(core / 'nr_frame_reuse.cpp'),
                    str(stub / 'vk_stub.cpp'), '-o', 'test'], check=True, cwd=tmp)
    subprocess.run([str(path / 'test')], cwd=tmp, env=dict(os.environ, TMPDIR=tmp), check=True)
