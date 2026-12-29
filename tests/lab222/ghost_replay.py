"""Isolated Windows D3D12 replay. No changes to the headers used by the product."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghost_cost import amd, here, root, source, review, task


def once(text, marker, new):
    if text.count(marker) != 1:
        raise ValueError('Unexpected layout: ' + marker)
    return text.replace(marker, new)


def literal(name, file):
    return re.search('char ' + name + r'\[\] = R"\((.*?)\)";', source(file, False), re.S)[1]


def fuse():
    # Reuse Filter and its edit exactly. The new tail follows the FP16 write and precedes
    # the old #503 output. No extra table or descriptor is requested by the retail build.
    boil = literal('BoilFilterShader', 'BoilFilter')
    ghost = literal('GhostShader503', 'Ghost503')
    helpers = ghost[ghost.index('bool inside503'):ghost.index('[numthreads')]
    apply = ghost[ghost.index('    if (inside503(p))'):ghost.index('    Output[p]=value;')]
    for symbol, replacement in [('Flow','motion'), ('Original','colour'), ('mvSize','uint2(mvW,mvH)'),
                                ('size','uint2(w,h)'), ('jitter','jitterStep'), ('history','ghostFlags')]:
        helpers = re.sub(r'\b' + symbol + r'\b', replacement, helpers)
        apply = re.sub(r'\b' + symbol + r'\b', replacement, apply)
    boil = once(boil, 'uint history,pad;}', '''uint history,pad;uint2 depthSize;uint ghostFlags,inverted;}
Texture2D<float> Depth:register(t7);
Texture2D<uint2> Previous:register(t8);
RWTexture2D<uint2> NextGuide:register(u4);
''' + helpers)
    # The intermediate typed FP16 store is observable even when age=0. Keep the early
    # out for the allocation padding (a single identical conversion of the source).
    return once(boil, ''' output[id.xy]=keep>0?float4(Einv(e+r),o.a):o;
 nextEdit[id.xy]=float4(r,1);''', ''' float4 before=keep>0?float4(Einv(e+r),o.a):o;
 nextEdit[id.xy]=float4(r,1);
 float4 value=f16tof32(f32tof16(before));
''' + apply + ''' output[id.xy]=value;''')


def header(old, experiment=False, control=False):
    # Expose histories only in this translation unit. All three copies share the actual Frame.
    def contents(file):
        s = source(file, task if control and old is False else old)
        return s.split('namespace AmdPreSr\n{', 1)[1].split('} // namespace AmdPreSr')[0].replace(
            'class '+file+'\n{', 'struct '+file+'\n{').replace('  private:', '  public:')
    ghost, boil = contents('Ghost503'), contents('BoilFilter')
    namespace = 'Before' if old is True else 'Reviewed' if old == review else 'Joined' if experiment else 'Current'
    if old == review:
        # The review and candidate may share packaged bytecode only for identical programs.
        for name, file in [('BoilFilterShader','BoilFilter'), ('GhostShader503','Ghost503')]:
            prior = source(file, review).split(name + '[] = R"(', 1)[1].split(')";', 1)[0]
            if prior != literal(name, file):
                raise ValueError('61846f32 shader changed: '+name)
    if old is True:
        ghost = ghost.replace('LemmyGuardDxbc::', 'ReferenceDxbc::')
        boil = boil.replace('LemmyGuardDxbc::', 'ReferenceDxbc::')
    if experiment:
        boil = once(boil, '    Ghost503 ghost;', '''    Ghost503 ghost;
#include "joint503.inc"''')
        marker = '        usedGhost = runGhost;'
        boil = once(boil, marker, '''        joined = boil && runGhost && !forceSeparate && PrepareJoint();
        jointHistory = ghostHistory;
''' + marker)
        boil = once(boil, '        if (runGhost)\n        {', '''        if (joined)
        {
            // This list consumed both sets, including the ghost guide pair.
            lastGhostUse = submitted + 1;
            std::swap(ghost.last, ghost.next);
            ghost.direction = 3 - ghost.direction;
        }
        else if (runGhost)
        {''')
        original = '''        c->SetPipelineState(filter.Get());
        c->Dispatch((static_cast<UINT>(size.Width) + 7) / 8, (size.Height + 7) / 8, 1);'''
        boil = once(boil, original, '''        if (joined)
            RecordJoint(c, f, result, k);
        else
        {
''' + '\n'.join('    '+s for s in original.splitlines()) + '''
        }''')
    # Count actual Dispatch calls without adding any instrumentation to the product.
    body = (ghost + boil).replace('cmd->Dispatch(', '++dispatches; cmd->Dispatch(').replace(
        'c->Dispatch(', '++dispatches; c->Dispatch(')
    return 'namespace '+namespace+' { using namespace AmdPreSr; inline UINT dispatches=0;\n' + body + '\n}\n'


def generate(tmp, control=False):
    if control:
        (tmp/'AmdPreSr.h').write_text(source('AmdPreSr',task),encoding='utf8')
        for name, file in [('BoilFilterShader','BoilFilter'), ('GhostShader503','Ghost503')]:
            if source(file,task).split(name + '[] = R"(',1)[1].split(')";',1)[0]!=literal(name,file):
                raise ValueError('780a7420 shader changed: '+name)
    # warp214 predates R32G32_UINT. The shader's packed guide is two uints, 8 bytes per texel.
    warp = (root/'tests/warp214.h').read_text(encoding='utf8')
    warp = once(warp, '    case DXGI_FORMAT_R16G16B16A16_FLOAT:\n        return 8;',
                '    case DXGI_FORMAT_R32G32_UINT:\n    case DXGI_FORMAT_R16G16B16A16_FLOAT:\n        return 8;')
    (tmp/'warp_history.h').write_text(warp, encoding='utf8')
    for name, old, exp in [('before',True,False), ('reviewed',review,False),
                           ('current',False,False), ('joined',False,True)]:
        (tmp/(name+'.hpp')).write_text(header(old,exp,control), encoding='utf8')
    shader = fuse()
    if len(shader.encode()) > 16380:
        raise ValueError('MSVC literal size')
    (tmp/'joint_source.h').write_text('inline constexpr char JointShader[] = R"('+shader+')";\n', encoding='utf8')


def main():
    dxbc = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    assert (dxbc/'LemmyGuardDxbc.h').is_file() and (out/'D3D12').is_dir()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        control=sys.argv[3:]==['--asan-control']
        if not control and sys.argv[3:]:
            raise ValueError('unexpected arguments')
        print('WARP replay under MSVC ASan '+task if control else 'WARP replay candidate',flush=True)
        generate(tmp, control)
        for embedded in [False, True]:
            exe = out/('ghost-replay-dxbc.exe' if embedded else 'ghost-replay.exe')
            subprocess.run(['cl','/nologo','/std:c++20','/O2','/EHsc','/MT','/utf-8','/DNOMINMAX','/bigobj',
                            *(['/fsanitize=address','/Zi'] if control else []),
                            *(['/DLEMMY_GUARD_DXBC'] if embedded else []),
                            *['/I'+str(p) for p in [tmp, dxbc, root/amd, here]],
                            str(here/'ghost_replay.cpp'), '/Fe:'+str(exe)], cwd=tmp, check=True)
            # Three fresh devices/processes per path. Never retry or mask a failure.
            for trial in range(1,4):
                print(exe.name, 'cold start', trial, flush=True)
                subprocess.run([str(exe)], cwd=tmp, check=True, timeout=300)


if __name__ == '__main__':
    main()
