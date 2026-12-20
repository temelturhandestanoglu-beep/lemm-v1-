"""Fast 2 allocation retention at the 64-recording boundary. Real stage, mock Vulkan, no game pixels."""
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
core = root / "third_party/mochizuki/windows/src/core"
stage = core / "nr_renodx.cpp"
# Reuse the audited image and pipeline ownership hooks and the 2128x1200 RGBA8/RG16F setup.
fixture = (here / "fast_warm217.py").read_text().split('cpp = r"""', 1)[1].split('    auto draw=', 1)[0]
assert 'int main()' in fixture and 'cfg.nr_width=2128' in fixture and 'cfg.nr_height=1200' in fixture
cpp = fixture.replace('#include "vk_stub.cpp"', r"""
#define vkGetImageMemoryRequirements stubRequirements
#include "vk_stub.cpp"
#undef vkGetImageMemoryRequirements
static constexpr uint64_t MiB=1ull<<20;
static uint64_t imageBytes=MiB;
extern "C" void vkGetImageMemoryRequirements(VkDevice dev,VkImage im,VkMemoryRequirements* req) {
    stubRequirements(dev,im,req);
    req->size=imageBytes;
}
""") + r"""
    cfg.settings=options;
    assert(!sf.fast_headroom_bytes && options.fast_strength==2.f);
    sf.depth_gain_only=true;
    const auto draw=[&](Stage& st,bool motion,unsigned expected) {
        sf.fast_motion_available=motion;
        unsigned count=0;
        const auto image=st.record_for_readback(fresh<VkCommandBuffer>(),sf,
            [&](unsigned slot,auto&,auto&,bool reset) {
                if (motion && expected==2) assert(reset && slot==count);
                if (motion && expected==1) assert(!reset);
                ++count;
            });
        assert(image && count==expected && st.pass_path()==(motion?2u:3u));
        assert(st.facts().interleaved==motion && !st.depth_path());
    };
    const auto start=[&](Stage& st) {
        assert(st.prepare_fast(stop,false));
        assert(st.prepare_fast_images(stop,1024*MiB));
        draw(st,true,2);
        draw(st,true,1);
    };
    unsigned boundaries=0;
    auto gap=[&](unsigned n,uint64_t room,bool retained,uint64_t padded=MiB) {
        imageBytes=padded;
        sf.fast_headroom_bytes=room;
        Stage st(host,cfg); start(st);
        const auto warm=images, large=nontrivial;
        for(unsigned i=0;i<n;i++) draw(st,false,1);
        assert(images==warm+7 && nontrivial==large); // First fallback creates seven tiny placeholders.
        draw(st,true,2);
        assert(images==warm+7+(retained?0u:25u));
        assert(nontrivial==large+(retained?0u:24u));
        draw(st,true,1);
        ++boundaries;
    };
    gap(63,0,true);
    gap(64,0,false);
    gap(64,128*MiB-1,false);
    gap(64,128*MiB,true);
    gap(100,200*MiB-1,false,8*MiB); // actual allocated bytes exceed the nominal floor
    gap(100,200*MiB,true,8*MiB);
    gap(191,128*MiB,true);
    gap(192,512*MiB-1,false);
    gap(192,512*MiB,true);
    gap(320,600*MiB-1,false,12*MiB);
    gap(320,600*MiB,true,12*MiB);
    gap(511,1024*MiB,true);
    gap(512,1024*MiB,false);
    imageBytes=MiB;
    auto idle=[&](unsigned n,uint64_t room,bool retained) {
        sf.fast_headroom_bytes=room;
        Stage st(host,cfg); start(st);
        draw(st,false,1);
        const auto warm=images;
        for(unsigned i=0;i<n;i++) draw(st,true,i?1:2);
        draw(st,false,1);
        assert(images==warm+(retained?0u:7u));
        ++boundaries;
    };
    idle(63,0,true);
    idle(64,0,false);
    idle(64,64*MiB-1,false);
    idle(128,64*MiB,true);
    idle(1023,1024*MiB,true);
    idle(1024,1024*MiB,false);
    // A large budget must never extend the old pair's lifetime in other methods.
    // Populate the pair once. Stop requesting it, then check that returning has
    // to recreate exactly the ordinary 25 images, with both slots reset.
    for(unsigned test=0;test<6;test++){
        sf.fast_headroom_bytes=1024*MiB;
        Stage st(host,cfg); start(st);
        auto other=options;
        if(test<2) {
            other.passes_mode=0;
            other.passes=test+1;
        } else {
            other.fast_method=test-1; // extrapolation / feedback / hybrid / edit
            other.fast_edit_strength=2.f;
        }
        st.set(other);
        for(unsigned i=0;i<100;i++){
            unsigned calls=0;
            st.record(fresh<VkCommandBuffer>(),sf,[&](auto,auto&,auto&,auto){++calls;});
            assert(calls==(test==1?2u:1u) && st.pass_path()==1);
        }
        const auto before=images;
        st.set(options);
        draw(st,true,2);
        assert(images==before+25);
    }
    {
        sf.fast_headroom_bytes=1024*MiB;
        Stage st(host,cfg); start(st);
        draw(st,false,1);
        const auto warm=images;
        for(unsigned z=0;z<16;z++){
            for(unsigned i=0;i<100;i++) draw(st,false,1);
            draw(st,true,2);
            for(unsigned i=1;i<128;i++) draw(st,true,1);
        }
        assert(images==warm);
    }
    for(bool mode_change:{false,true}) {
        sf.fast_headroom_bytes=1024*MiB;
        Stage st(host,cfg); start(st);
        draw(st,false,1);
        bool done=false;
        {
            auto pending=std::make_shared<nr::gpu::Recording>();
            nr::gpu::Scope inFlight(pending);
            draw(st,true,2);
            pending->submitted([&]{return done;},true);
            pending->seal();
        }
        const auto active=allocated.size(), warm=static_cast<size_t>(images);
        for(unsigned i=0;i<100;i++) draw(st,false,1);
        assert(allocated.size()==active);
        if (mode_change) {
            auto disabled=options;
            disabled.nr_enabled=false;
            st.set(disabled);
            st.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){assert(false);});
            st.set(options);
        } else {
            sf.fast_headroom_bytes=0;
            draw(st,false,1);
        }
        assert(allocated.size()==active); // pending GPU submission keeps every retired image alive
        done=true;
        draw(st,false,1);
        assert(allocated.size()+25==active);
        draw(st,true,2);
        assert(images==warm+25);
    }
    assert(live.empty() && allocated.empty());
    std::printf("PASS lifetime217: %u headroom and age boundaries, 16 x (100 missing + 128 valid), "
                "6 excluded methods, fresh pairs, pressure, disable and late fence\n",boundaries);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for shader in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', stage.read_text()):
        (work / f'renodx_{shader}.spv').write_bytes(struct.pack("<5I", 0x07230203, 0, 0, 0, 0))
    (work / 'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-O0', '-std=c++20', '-fno-sanitize-recover=all', '-fsanitize=address,undefined',
                    '-no-pie', '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'], '-I', str(core),
                    '-I', str(here / 'frame_reuse_anchor'), str(stage), 'test.cpp', '-o', 'test'],
                   check=True, cwd=work)
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NR_', 'LEMMY_'))}
    subprocess.run(['./test'], cwd=work, check=True, env=env)
