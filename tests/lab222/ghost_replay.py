"""Isolated Windows D3D12 replay. No changes to the headers used by the product."""
from pathlib import Path
import os
import hashlib
import platform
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


def literal(name, file, version=False):
    return re.search('char ' + name + r'\[\] = R"\((.*?)\)";', source(file, version), re.S)[1]


def fuse(control=False):
    # Reuse Filter and its edit exactly. The new tail follows the FP16 write and precedes
    # the old #503 output. No extra table or descriptor is requested by the retail build.
    boil = literal('BoilFilterShader', 'BoilFilter', task if control else False)
    # The age calculation is independent of the post-Boiling colour. Compute
    # it alongside Prepare, then read the very same packed bits in Filter.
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
Texture2D<uint2> PreparedGuide:register(t9);
RWTexture2D<uint2> NextGuide:register(u4);
''' + helpers)
    begin=apply.index('            [branch] if (age>0)')
    end=apply.index('        }\n        NextGuide[p]',begin)
    blend=apply[begin:end]
    guide=apply[:begin]+apply[end:]
    boil=once(boil,' nextChange[id.xy]=d;', ' nextChange[id.xy]=d;\n int2 p=int2(id.xy);\n'+guide)
    # Both passes return before accessing any guide outside the active extent.
    apply=' uint age=PreparedGuide.Load(int3(p,0)).x & 7u;\n'+blend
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
    if old == review or (control and old is False):
        # Before compiles its own old shader into ReferenceDxbc. Never run the
        # candidate's tiled bytecode on the old review or the 780a7420 control.
        version = review if old == review else task
        if literal('BoilFilterShader', 'BoilFilter', version) != literal('BoilFilterShader', 'BoilFilter', True):
            raise ValueError('reference Boiling shader mismatch: '+version)
        if literal('GhostShader503','Ghost503',version) != literal('GhostShader503','Ghost503'):
            raise ValueError('reference #503 shader mismatch: '+version)
        if boil.count('LemmyGuardDxbc::Boil') != 4:
            raise ValueError('unexpected Boiling bytecode bindings')
        boil = boil.replace('LemmyGuardDxbc::Boil', 'ReferenceDxbc::Boil')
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
        for prepare, entry, dims in [
                ('true', 'prepare', '(w + 7) / 8, (h + 7) / 8'),
                ('false', 'filter', '(static_cast<UINT>(size.Width) + 7) / 8, (size.Height + 7) / 8')]:
            original = f'''        c->SetPipelineState({entry}.Get());
        c->Dispatch({dims}, 1);'''
            boil = once(boil, original, '''        if (joined)
            RecordJoint(c, f, result, k, '''+prepare+''');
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
    for version, digest in [(True, 'f81b511958faed80ae5bf598f98122a67e18ea4684fd04d6705eb2cb37974d60'),
                            (False, 'f8dbed5cdda016c1ce0712dbf8e7af0daa6707dbbd4ec4fb1c1137849e819806')]:
        program = literal('BoilFilterShader', 'BoilFilter', version)
        if hashlib.sha256(program.encode()).hexdigest() != digest:
            raise ValueError('unexpected reference or candidate Boiling shader')
    # warp214 predates R32G32_UINT. The shader's packed guide is two uints, 8 bytes per texel.
    warp = (root/'tests/warp214.h').read_text(encoding='utf8')
    warp = once(warp, '    case DXGI_FORMAT_R16G16B16A16_FLOAT:\n        return 8;',
                '    case DXGI_FORMAT_R32G32_UINT:\n    case DXGI_FORMAT_R16G16B16A16_FLOAT:\n        return 8;')
    (tmp/'warp_history.h').write_text(warp, encoding='utf8')
    for name, old, exp in [('before',True,False), ('reviewed',review,False),
                           ('current',False,False), ('joined',False,True)]:
        (tmp/(name+'.hpp')).write_text(header(old,exp,control), encoding='utf8')
    shader = fuse(control)
    if re.findall(r'register\(u(\d+)\)', shader)!=['0','1','2','3','4']:
        raise ValueError('unexpected joint outputs')
    first, second = shader.split('void Filter(')
    if 'NextGuide[p]=packedGuide;' not in first or 'age503(' in second or 'PreparedGuide.Load' not in second:
        raise ValueError('unexpected joint output layout')
    if len(shader.encode()) > 16380:
        raise ValueError('MSVC literal size')
    (tmp/'joint_source.h').write_text('inline constexpr char JointShader[] = R"('+shader+')";\n', encoding='utf8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    dxbc = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    assert (dxbc/'LemmyGuardDxbc.h').is_file() and (out/'D3D12').is_dir()
    case = sys.argv[3] if len(sys.argv)>3 else 'current'
    if case not in ('--asan-control','control','current','asan-current','asan-control','routes'):
        raise ValueError('unexpected arguments')
    control = case.endswith('control')
    asan = 'asan' in case
    compare = case in ('control','asan-control','current','asan-current') and len(sys.argv)>3
    paired = compare or case=='routes'
    signed = Path(os.environ['GHOST_WARP']).resolve(strict=True)
    if digest(signed)!='8b8b327d7c8afad4b0af38a0720b218194947e861d3bf2853bfb79c45d40377d':
        raise ValueError('W3 reference runtime mismatch')
    print('W3',case,'filters',task if control else 'candidate',platform.platform(),flush=True)
    failures=[]
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        generate(tmp,control)
        for file in [here/'ghost_replay.cpp',here/'joint503.inc',dxbc/'LemmyGuardDxbc.h',
                     out/'D3D12/D3D12Core.dll',out/'D3D12/d3d12SDKLayers.dll',*sorted(tmp.glob('*.h*'))]:
            print('W3 sha256',file.name,digest(file))
        for embedded in [False, True]:
            exe = out/('ghost-replay-dxbc.exe' if embedded else 'ghost-replay.exe')
            args=['cl','/nologo','/std:c++20','/O2','/EHsc','/MT','/utf-8','/DNOMINMAX','/bigobj',
                  *(['/fsanitize=address','/Zi'] if asan else []),
                  *(['/DLEMMY_REPLAY_CONTROL'] if control else []),
                  *(['/DLEMMY_GUARD_DXBC'] if embedded else []),
                  *['/I'+str(p) for p in [tmp, dxbc, root/amd, here]],
                  str(here/'ghost_replay.cpp'), '/Fe:'+str(exe)]
            print('W3 build',*args,flush=True)
            subprocess.run(args,cwd=tmp,check=True)
            if not embedded:
                # Independent reference generation also works if the first device fails.
                subprocess.run([exe,'--programs'],cwd=tmp,check=True)
                print('W3 sha256 reference_dxbc.h',digest(tmp/'reference_dxbc.h'))
            # Ten independent boots per HLSL/DXBC in each of the original
            # Windows and ASan regression jobs. Preserve the full paired matrix.
            boots=10 if len(sys.argv)==3 or case=='--asan-control' else 3
            trials=[([],n) for n in range(1,boots+1)]
            if case=='routes':
                trials=[([route,'direct'],1) for route in ('0123','0','1','2','3','01','23','3210')]
                trials += [(['2','direct'],n) for n in range(2,11)]
            # Windows 2022 retains the system driver for the three product
            # paths and runs the complete 0..5 stress test on pinned 1.0.23.
            # The paired Windows matrix runs the entire replay on both drivers.
            batches=[('system',trials),('signed',trials)] if paired else [
                ('system',[(['013','direct'],n) for n in range(1,boots+1)]),('signed',trials)]
            for runtime,samples in batches:
                env=dict(os.environ)
                env.pop('W3_SIGNED_WARP',None)
                if runtime=='signed':
                    env['W3_SIGNED_WARP']=str(signed)
                for paths,trial in samples:
                    key=f"{case} {runtime} {exe.name} cold start {trial} {' '.join(paths) or '0123 sequence'}"
                    print('W3 START',key,flush=True)
                    try:
                        proc=subprocess.run([exe,*paths],cwd=tmp,env=env,stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT,timeout=480)
                        status=proc.returncode
                        raw=proc.stdout
                    except subprocess.TimeoutExpired as error:
                        status='timeout'
                        raw=error.stdout or b''
                    log=raw.decode('utf8','replace')
                    marker='PASS W3 route probe' if paths else 'PASS WARP independent chain and fallback.'
                    ok=(status==0 and marker in log and 'DX11 503 packed guide' in log and
                        'validation=debug layer + GPU-based validation' in log and
                        log.count('W3 guarded GBV mode=')==(1 if paths else 6) and
                        (bool(paths) or log.count('d0cff78/61846f32/current bit exact')==6))
                    for line in log.splitlines():
                        if line.startswith(('W3 pid=', 'mode=', 'DIFF ', 'PASS ', 'DX11 503', 'WARP diagnostic')) and (
                            'stage=' not in line or 'frame=0 ' in line and 'mode=3 ' in line):
                            print(line)
                    if not ok:
                        failures.append(key)
                        print(log[-3200:])
                    print('W3 END',key,'rc',status,'ok',ok,'log',hashlib.sha256(raw).hexdigest(),flush=True)
    if failures:
        raise SystemExit('W3 failed cells: '+repr(failures))


if __name__ == '__main__':
    main()
