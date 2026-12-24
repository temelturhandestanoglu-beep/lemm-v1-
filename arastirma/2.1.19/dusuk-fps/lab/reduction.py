"""Optional lab-only portability control for runtimes with fewer than 32 wave lanes."""
from pathlib import Path
import shutil


def shared(text):
    # The SDK reduces the 64 threads as two wave32s or one wave64. A smaller
    # wave only covers part of a block. These two reductions use the same uint
    # add/min operations and all 64 threads, irrespective of the actual wave.
    start = text.index('#define MaxWaves 2')
    end = text.index('FfxUInt32 BlockSad64(', start)
    text = text[:start]+'FFX_GROUPSHARED FfxUInt32 studyTree[64];\n\n'+text[end:]
    for name,op in [('blockSadSum','+'),('min0123','min')]:
        start = text.index('    '+name+' = ffxWave')
        end = text.index('    return '+name+';',start)
        formula = 'a+b' if op=='+' else 'ffxMin(a,b)'
        replacement = '''
    studyTree[iLocalIndex] = INPUT;
    FFX_GROUP_MEMORY_BARRIER;
    [unroll] for (FfxInt32 stride=32;stride>0;stride>>=1)
    {
        if (iLocalIndex<stride)
        {
            FfxUInt32 a = studyTree[iLocalIndex];
            FfxUInt32 b = studyTree[iLocalIndex+stride];
            studyTree[iLocalIndex] = COMBINE;
        }
        FFX_GROUP_MEMORY_BARRIER;
    }
    INPUT = studyTree[0];
    FFX_GROUP_MEMORY_BARRIER;
'''.replace('INPUT',name).replace('COMBINE',formula)
        text=text[:start]+replacement+text[end:]
    assert 'ffxWave' not in text and text.count('studyTree[0]')==2
    return text


def temporary_sdk(sdk,tmp):
    dest=tmp/'study-sdk'
    root=Path('Kits/FidelityFX')
    for sub in ['api/internal/gpu','framegeneration/fsr3/include/gpu','framegeneration/fsr3/internal/shaders']:
        shutil.copytree(sdk/root/sub,dest/root/sub)
    file=dest/root/'framegeneration/fsr3/include/gpu/opticalflow/ffx_opticalflow_compute_optical_flow_v5.h'
    file.write_text(shared(file.read_text(encoding='utf8')),encoding='utf8')
    return dest
