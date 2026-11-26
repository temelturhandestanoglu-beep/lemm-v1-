"""Replay the project's real Streamline-to-XeFG adapter with a recording DX12 boundary."""
import argparse
import subprocess
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--negative-control', action='store_true')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
runtime = (root / 'tests/xefg_streamline_input_140_runtime.h').read_text()
reset_sink = 'void SetReset(bool,int i){constantsIndex=i;}'
assert runtime.count(reset_sink) == 1
runtime = runtime.replace(reset_sink, 'bool cut=false; void SetReset(bool value,int i){cut=value;constantsIndex=i;}')
source = (root / 'OptiScaler/inputs/FG/Streamline_Inputs.cpp').read_text()
source = source[source.index('struct Sl_Inputs::ModernState'):]
if args.negative_control:
    term = 'data.mvecScale.x*record->resources[1].rect.width'
    assert source.count(term) == 1
    source = source.replace(term, 'data.mvecScale.x*1920')
fixture = r"""
int main() {
    XeFG_Dx12 fg;
    Swap chain;
    auto& state = State::Instance();
    state.currentFG = &fg;
    state.currentFGSwapchain = &chain;
    ID3D12Resource depth, motion;
    motion.desc.Format = DXGI_FORMAT_R16G16_FLOAT;
    sl::Resource depthResource{}, motionResource{};
    depthResource.native = &depth;
    motionResource.native = &motion;
    sl::ResourceTag depthTag{}, motionTag{};
    depthTag.type = sl::kBufferTypeDepth;
    motionTag.type = sl::kBufferTypeMotionVectors;
    depthTag.resource = &depthResource;
    motionTag.resource = &motionResource;
    depthTag.lifecycle = motionTag.lifecycle = sl::eValidUntilPresent;
    Sl_Inputs in;
    in.selectModernViewport(0,true);
    constexpr unsigned widths[] = {640,960,1280,1600,1920};
    constexpr unsigned heights[] = {360,540,720,900,1080};
    constexpr int fps[] = {5,10,15,20,24,30,60};
    constexpr float scales[][2] = {{1.f,-1.f},{-0.5f,0.25f},{0.f,1.f},{1.f,0.f}};
    unsigned accepted=0, denied=0, failures=0, cuts=0;
    uint32_t token=100;
    for(int rate: fps) for(int order=0;order<2;++order) for(int i=0;i<5;++i) for(auto& scale: scales) {
        ++token;
        auto c=sl::Constants{};
        c.depthInverted=c.motionVectorsJittered=c.motionVectorsDilated=c.orthographicProjection=sl::Boolean::eFalse;
        c.cameraNear=0.1f; c.cameraFar=1000.f; c.cameraFOV=1.f; c.cameraAspectRatio=16.f/9.f;
        c.mvecScale={scale[0],scale[1]};
        const bool cut=token%7==0;
        c.reset=cut?sl::Boolean::eTrue:sl::Boolean::eFalse;
        depthTag.extent=motionTag.extent={2,3,widths[i],heights[i]};
        state.lastFGFrameTime=1000.0/rate;
        bool ok=true;
        if(order==0) ok &= in.modernConstants(c,token,0);
        ok &= in.modernResource(depthTag,nullptr,token,0);
        ok &= in.modernResource(motionTag,nullptr,token,0);
        if(order==1) ok &= in.modernConstants(c,token,0);
        in.modernMarkPresent(token);
        fg.Mutex.lock(2);
        const bool presented=in.modernPresent(&fg);
        FinishNativePresent103(in,fg);fg.Mutex.unlockThis(2);
        ok &= presented && fg.bound && fg.bound->sdkId==token &&
              fg.scaleX==widths[i]*scale[0] && fg.scaleY==heights[i]*scale[1] &&
              fg.cut==cut && fg.constantsIndex==static_cast<int>(fg.serial%4);
        if(!ok) ++failures;
        if(presented) ++accepted;
        if(cut && presented && fg.cut) ++cuts;
        for(int kind=0;kind<2;++kind) {
            ++token;
            c.reset=sl::Boolean::eFalse;
            auto invalid=c;
            if(kind==1) invalid.mvecScale.x=std::bit_cast<float>(0x7f800000u);
            ok=in.modernConstants(invalid,token,0);
            ok &= in.modernResource(depthTag,nullptr,token,0);
            if(kind==1) ok &= in.modernResource(motionTag,nullptr,token,0);
            in.modernMarkPresent(token);
            fg.Mutex.lock(2);
            const bool badPresent=in.modernPresent(&fg);
            FinishNativePresent103(in,fg);fg.Mutex.unlockThis(2);
            if(!ok || badPresent) ++failures;
            if(!badPresent) ++denied;
        }
    }
    std::cout<<"valid="<<accepted<<" cuts="<<cuts<<" missing_or_infinite_rejected="<<denied
             <<" failures="<<failures<<" sdk_images=0"<<std::endl;
    return failures!=0;
}
"""
with tempfile.TemporaryDirectory() as temp:
    src = Path(temp) / 'guides.cpp'
    exe = Path(temp) / 'guides'
    src.write_text(runtime.replace('#pragma once','',1) + '\n' + source + '\n' + fixture)
    subprocess.run(['g++','-std=c++20','-O2','-ffast-math','-pthread','-fsanitize=undefined',
                    '-fno-sanitize-recover=all','-I',str(root/'tests/sl_native103_shims'),'-I',str(root/'OptiScaler'),'-I',str(root),str(src),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
