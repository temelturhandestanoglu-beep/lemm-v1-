"""Run the unmodified record paths against a counting D3D12 command list. No timing claims."""
from pathlib import Path
import re
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
amd = Path('OptiScaler/dlssnr/amd')
baseline = 'd0cff7863364c86dece00a3cd44921d6da5492aa'


def source(name, old):
    path = amd / (name + '.h')
    if old:
        return subprocess.check_output(['git', 'show', baseline + ':' + path.as_posix()], cwd=root).decode('utf8')
    return (root / path).read_text(encoding='utf8')


def probe(old):
    # Replace only the OS object constructors. Validation, descriptor binding, recording,
    # the submission fence, retirement, toggles and all scheduling are the real C++ functions.
    frame = source('AmdPreSr', old)
    frame = frame[frame.index('struct Frame'):frame.index('struct LookSettings')] + frame[
        frame.index('inline DXGI_FORMAT DepthReadFormat'):frame.index('} // namespace AmdPreSr')]
    ghost = source('Ghost503', old)
    ghost = ghost[ghost.index('class Ghost503'):ghost.index('} // namespace AmdPreSr')]
    ghost = ghost[:ghost.index('        D3D12_DESCRIPTOR_RANGE')] + '        (void)slots;\n' + ghost[
        ghost.index('        D3D12_DESCRIPTOR_HEAP_DESC hd'):]
    boil = source('BoilFilter', old)
    boil = boil[boil.index('class BoilFilter'):boil.index('} // namespace AmdPreSr')]
    boil = boil[:boil.index('        D3D12_HEAP_PROPERTIES hp')] + '''
        return device->Make(w,h,format);
    }
    void Build() {
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.NumDescriptors = kSets*kViews;
        Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&heap)));
    }
''' + boil[boil.index('  public:'):]
    harness = (here/'ghost_cost.cpp').read_text(encoding='utf8')
    defines = sorted(set(re.findall(r'\bDXGI_FORMAT_[A-Z0-9_]+', frame + ghost + boil + harness)))
    return harness.replace('@FORMATS@', ','.join(defines)).replace('@OLD@', str(int(old))).replace(
        '@CODE@', frame + ghost + boil)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as td:
        for old in (True, False):
            exe = Path(td)/'probe'
            subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                            '-fno-sanitize-recover=all','-no-pie','-x','c++','-','-o',exe],
                           input=probe(old), text=True, check=True)
            subprocess.run([exe], cwd=td, check=True)
