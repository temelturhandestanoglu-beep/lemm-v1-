"""Assemble the paired first-touch lab. Never ship a compiled PSDB or any SDK file."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess

from compare import keys, rows
from experiment import TARGETS, lab
from extended import VARYINGS, header
from kit_build import SOURCE, ROOTS, digest, require
from packages import kits
from phase4 import compile_db
from shaders import chunks, compile_shader

OUT = Path('out4')
DATA = OUT/'Veri'
BANK = DATA/'b0'
PROGRAMS = [f'shaders/{stage}6_ext{i}.bin' for stage in ('vs','ps') for i in range(64)]
FILES = ['lab.exe','manager.exe','b0/128.sodb',*(f'b0/{p}' for p in [*ROOTS,*PROGRAMS])]


def code(index, k):
    # Each arm has identical work and bindings. Distinct nontrivial literals
    # make the two programs different even after shader debug data is removed.
    start = header(index,False)+VARYINGS+'\n[RootSignature(LAB_ROOT)]\n'
    return {
        'vs': start+f"""
Varyings main(float3 p : POSITION, float2 uv : TEXCOORD1,
              float4 tint : COLOR0, float2 translation : TEXCOORD3) {{
    Varyings o;
    o.pos = float4(p.xy * {0.4375+k:.9f} + translation, p.z, 1);
    o.col = tint * factors + float4(uv, uv.yx) * {0.3125-k:.9f};
    o.uv = uv;
    return o;
}}
""",
        'ps': start+f"""
float4 main(Varyings v) : SV_Target0 {{
    float w = dot(v.uv,float2({0.625+k:.9f}, {0.375-k:.9f}));
    return v.col * (0.35 + saturate(w)) + factors * v.uv.x;
}}
"""}


def build_inputs(revision):
    dxc,_ = kits()
    (BANK/'shaders').mkdir(parents=True)
    for root in ROOTS:
        shutil.copyfile(root,BANK/root)
    old = {chunks(Path(p))[b'DXIL'] for p in PROGRAMS}
    values, bodies = set(),set()
    for i in range(64):
        # A new kit build gets new values. Running one ZIP twice does not.
        raw = sha256(f'ASD-pair-v1-{revision}-{i}'.encode('ascii')).digest()
        # Unique low bits preclude a collision within this set.
        k = (1+i+64*int.from_bytes(raw[:2],'little')) / (1<<25)
        require(k not in values,'K4 duplicate coefficient')
        values.add(k)
        for stage,source in code(i,k).items():
            src = compile_shader(dxc,6,stage,f'pair{i}',source)
            item = BANK/f'shaders/{stage}6_ext{i}.bin'
            shutil.copyfile(src,item)
            parts = chunks(item)
            require(parts.get(b'DXIL') and parts[b'DXIL'] not in old|bodies, 'K4 stale or repeated DXIL')
            require(parts[b'RTS0']==chunks(BANK/ROOTS[i%4])[b'RTS0'], 'K4 signature')
            bodies.add(parts[b'DXIL'])
    require(len(bodies)==128 and len(old)==128,'K4 program count')
    print('K4 INPUT distinct_dxil=128 roots=4 overlap_with_previous=0')


def verify(name,arm):
    # Independent content and permutation check. For both arms all four
    # state tuples in pair_state.h must occur exactly once per shader pair.
    statement = """
    SELECT vs.Bytecode,ps.Bytecode,r.value,fmt.RTFormat0,p.SampleDesc_Count,
           COALESCE(rt.BlendEnable,0),p.DSVFormat,ds.DepthEnable,ds.DepthWriteMask
    FROM pipeline_states p
    JOIN shader_bytecode vs ON vs.Key=p.ByteCode_VS AND vs.Type='VS'
    JOIN shader_bytecode ps ON ps.Key=p.ByteCode_PS AND ps.Type='PS'
    JOIN root_signatures r ON r.Key=p.RootSignature
    JOIN render_target_formats fmt ON fmt.Key=p.RenderTargetFormats
    JOIN depth_stencil_descs ds ON ds.Key=p.DepthStencilDesc
    LEFT JOIN blend_descs b ON b.Key=p.BlendDesc
    LEFT JOIN render_target_blend_descs rt ON rt.Key=b.RenderTarget0
    WHERE p.ByteCode_CS IS NULL AND fmt.NumRenderTargets=1 AND p.SampleDesc_Quality=0
      AND ds.StencilEnable=0
    """
    db = name+'.sodb'
    wanted = Counter()
    for i in range(32*arm,32*arm+32):
        vs,ps = [(BANK/f'shaders/{stage}6_ext{i}.bin').read_bytes() for stage in ('vs','ps')]
        root = (BANK/ROOTS[i%4]).read_bytes()
        for v in ((28,1,0,0,0,0),(10,1,1,0,0,0),(28,4,0,40,1,1),(10,4,1,40,1,1)):
            wanted[vs,ps,root,*v]+=1
    require(len(wanted)==128 and Counter(rows(db,statement))==wanted,'K4 projection')
    require(rows(db,'SELECT count(*) FROM shader_bytecode')==[(64,)] and
            rows(db,'SELECT count(*) FROM root_signatures')==[(4,)] and
            rows(db,'PRAGMA quick_check')==[('ok',)] and not rows(db,'PRAGMA foreign_key_check'),
            'K4 SODB inventory')
    print(f'K4 ORACLE arm={arm} states=128 pairs=32 variants=4 sha256={digest(Path(db))}')


def prepare():
    for arm,mode in enumerate(('pair-in','pair-out')):
        name = 'paired-'+str(arm)
        dst = Path(name+'.sodb').resolve()
        require(not dst.exists(),'K4 stale SODB')
        subprocess.run([str(lab),mode,str(dst)],cwd=BANK,check=True,timeout=120)
        compile_db(name,128)
        verify(name,arm)
    for target in TARGETS:
        left,right = [keys(f'paired-{i}',target) for i in range(2)]
        require(len(left)==len(right)==128 and left.isdisjoint(right),'K4 arm key alias')
        print(f'K4 ARMS {target} included=128 control=128 overlap=0')
    shutil.copyfile('paired-0.sodb',BANK/'128.sodb')
    require(digest(BANK/'128.sodb')==digest(Path('paired-0.sodb')),'K4 SODB copy')


def package(revision):
    shutil.copyfile('pair-reader.exe',DATA/'lab.exe')
    shutil.copyfile('auto-manager.exe',DATA/'manager.exe')
    hashes = [digest(DATA/name) for name in FILES]
    def literals(items):
        return ','.join('"'+s+'"' for s in items)
    manifest = Path('PairManifest.cs')
    manifest.write_text(
        'internal static class KitManifest {\n'
        f'    public const string Revision = "{revision}";\n'
        '    public static readonly string[] Files = {'+literals(FILES)+'};\n'
        '    public static readonly string[] Digests = {'+literals(hashes)+'};\n'
        '}\n',encoding='ascii')
    csc = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    launcher = OUT/'TEST-BASLAT.exe'
    subprocess.run([str(csc),'/nologo','/platform:x64','/optimize+','/define:LAB_PAIR','/codepage:65001',
                    '/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll',
                    '/out:'+str(launcher),str(manifest),str(SOURCE/'auto_launcher.cs'),
                    str(SOURCE/'auto_flow.cs')],check=True)
    info = (SOURCE/'pair_readme.txt').read_text(encoding='utf-8-sig')
    (OUT/'OKU.txt').write_bytes(info.replace('\n','\r\n').encode('utf-8-sig'))
    contents = {p for p in OUT.rglob('*') if p.is_file()}
    require(len(FILES)==len(set(FILES))==135 and len(contents)==137 and
            contents=={DATA/name for name in FILES}|{launcher,OUT/'OKU.txt'} and
            hashes==[digest(DATA/name) for name in FILES],'K4 payload')
    for exe in (launcher,DATA/'lab.exe',DATA/'manager.exe'):
        image = exe.read_bytes()
        offset = int.from_bytes(image[60:64],'little')
        require(image[:2]==b'MZ' and image[offset:offset+6]==b'PE\x00\x00\x64\x86','K4 not x64')
        print(f'K4 EXE {exe.name} sha256={digest(exe)}')
    print(f'K4 BUILT revision={revision} files=137 manifest_sha256={digest(manifest)}')


if __name__=='__main__':
    revision = os.environ['GITHUB_SHA']
    require(re.fullmatch('[0-9a-f]{40}', revision) and os.environ.get('GITHUB_ACTIONS')=='true'
            and os.environ.get('GITHUB_REF')=='refs/heads/arastirma/asd' and
            Path.cwd()==Path(os.environ['RUNNER_TEMP'])/'asd','K4 research job only')
    print('K4 START')
    build_inputs(revision)
    prepare()
    package(revision)
