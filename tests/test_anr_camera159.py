"""Replay SL1/SL2 camera declarations through the shared D3D12/Vulkan SetConstants SDK boundary."""
from pathlib import Path
import argparse
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
root = parser.parse_args().repo.resolve()
common = root / 'OptiScaler/framegen/dlssg'
header = (common / 'DLSSG_Common.h').read_text()
setter = header[header.index('    template<'):header.index('    // IFGFeature')]
implementation = (common / 'DLSSG_Common.cpp').read_text()
methods = implementation[implementation.index('void DLSSG_Common::ClearTemporalCamera'):]

def input_call(name):
    code = (root / 'OptiScaler/inputs/FG' / name).read_text()
    start = code.index('dlssg->SetTemporalCamera(')
    return code[start:code.index(';', start) + 1]

for name in ['DLSSG_Dx12.cpp', 'DLSSG_Vk.cpp']:
    assert 'SetConstants(fIndex, willDispatchFrame,' in (common / name).read_text()

source = Path(__file__).with_name('anr_camera159.cpp.in').read_text()
positions = [i for signature in ['void ResolveTemporalCamera(', 'bool ResolveTemporalCamera(']
             if (i := header.find(signature)) != -1]
members = header[header.index('    std::mutex _temporalMutex;'):min(positions)]
resolver = header[min(positions):header.index(';', min(positions)) + 1]
source = source.replace('/* MEMBERS */', members + resolver)
source = source.replace('/* SETTER */', setter).replace('/* METHODS */', methods)
if 'sl::FrameToken*& frameToken)' in header:
    source = source.replace('bool SetConstants(int,uint64_t,uint32_t,uint32_t);',
        'bool SetConstants(int,uint64_t,uint32_t,uint32_t,sl::FrameToken*&);'
        'bool SetConstants(int i,uint64_t f,uint32_t w,uint32_t h){sl::FrameToken* token=nullptr;return SetConstants(i,f,w,h,token);}')
source = source.replace('/* SL2_CAPTURE */', input_call('Streamline_Inputs.cpp'))
source = source.replace('/* SL1_CAPTURE */', input_call('Streamline_Inputs_Sl1_Dx12.cpp'))
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / 'camera.cpp'
    exe = cpp.with_suffix('')
    cpp.write_text(source)
    subprocess.run(['g++', '-std=c++20', '-O2', '-ffast-math', '-I', str(root),
                    '-I', str(root / 'OptiScaler'), str(cpp), '-o', str(exe)], check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
