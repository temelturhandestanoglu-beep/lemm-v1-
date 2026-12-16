"""Z. Reconstruct the Microsoft MIT sample profile, never run the upstream application."""
from hashlib import sha1, sha256
from pathlib import Path
from struct import pack, unpack_from
import os
import re
import shutil

from compare import ids, rows
from experiment import config, TARGETS
from f_select import require
from o_select import packet
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import capture, measure, stage
from phase15 import fingerprint
import z_select
import z_source


def record(vs, ps, layout, root, fmt):
    """Explicit fixed-function profile, independently encoded from PSOLibrary.cpp/h."""
    require(layout in (0, 1) and fmt in (28, 10), 'Z domain')
    body, wire = bytearray(), bytearray()
    for blob in (root, vs, ps):
        tag = sha1(blob).digest()
        wire += pack('<cI', b'B', len(blob)+20)+tag+blob
        body += tag
    body += bytes(60+8)  # DS/HS/GS, no alpha-to-coverage or independent blend.
    body += pack('<9IB3x', 0, 0, 2, 1, 1, 2, 1, 1, 4, 15)*8
    body += pack('<I', 0xffffffff)
    body += pack('<IIIiffIIIII', 3, 3, 0, 0, 0, 0, 1, 0, 0, 0, 0)
    body += bytes(52)  # Microsoft's sample zeros both depth and stencil.
    require(len(body) == 548, 'Z state size')
    body += pack('<I', 2)
    secondary = (b'TEXCOORD', 16) if layout else (b'COLOR', 6)
    for semantic, typ, offset in ((b'POSITION', 2, 0), (*secondary, 0xffffffff)):
        body += pack('<I', len(semantic))+semantic+pack('<6I', 0, typ, 0, offset, 0, 0)
    body += pack('<16I', 0, 3, 1, fmt, *([0]*7), 0, 1, 0, 0, 0)
    return bytes(wire + pack('<cI', b'G', len(body)) + body), bytes(body)


def propose(blobs, root):
    links = z_select.choose(blobs)
    tests = z_select.controls(blobs)
    require(len(links) == 11 and tests == 13, 'Z links or controls')
    print(f'Z SELECT programs={len(blobs)} feasible_pairs=22 linked={len(links)} '
          f'negative={tests} order=ok fixed_state=external root=external')
    result = {}
    for tag, fmt in [('profile', 28), ('fp16', 10)]:
        packets, bodies = zip(*(record(v, p, layout, root, fmt) for v, p, layout in links))
        require(len(set(bodies)) == len(links), 'Z duplicate')
        result[tag] = packet(packets), frozenset(bodies)
    require(not result['profile'][1] & result['fp16'][1], 'Z ineffective control')
    return links, result


def source_reference(folder):
    # Read data from the pinned header after the candidates were built and sealed.
    header = (folder/'PSOLibrary.h').read_text(encoding='ascii')
    table = header.split('g_cEffectShaderData[EffectPipelineTypeCount] =', 1)[1].split('};', 1)[0]
    pattern = (r'(g_cForwardRenderInputLayout|g_cQuadInputLayout),\s*'
               r'CD3DX12_SHADER_BYTECODE\(g_(\w+VertexShader), sizeof\(g_\2\)\),\s*'
               r'CD3DX12_SHADER_BYTECODE\(g_(\w+PixelShader), sizeof\(g_\3\)\),')
    items = re.findall(pattern, table)
    require(len(items) == 11 and table.count('CD3DX12_SHADER_BYTECODE') == 22, 'Z header')
    return [((folder/(v+'.bin')).read_bytes(), (folder/(p+'.bin')).read_bytes(),
             int(layout == 'g_cQuadInputLayout')) for layout, v, p in items]


def observe(exe, reference):
    path = Path('z-reference.sodb').resolve()
    require(not path.exists() and not Path('z-reference.raw').exists(), 'Z stale reference')
    with recording(path):
        out = checked(exe, 'reference')
    require(out.count('Z WARP effect=') == 11, 'Z failed WARP creation')
    data = Path('z-reference.raw').read_bytes()
    pos, bodies = 0, set()
    for vs, ps, layout in reference:
        n, = unpack_from('<I', data, pos)
        pos += 4
        body = data[pos:pos+n]
        require(n == (688 if layout else 685) and len(body) == n and
                body[20:60] == sha1(vs).digest()+sha1(ps).digest(), 'Z native pair or size')
        bodies.add(body)
        pos += n
    require(pos == len(data) and len(bodies) == 11, 'Z witness')
    compile_db('z-reference', 13, True)
    return bodies, measure('z-reference', True)


def states(name):
    # No depth-stencil table join: depth and stencil are both disabled.
    base = ids('f-empty')
    data = rows(name+'.sodb', '''
        SELECT p.Key,p.ByteCode_VS,p.ByteCode_PS,p.InputLayout,f.RTFormat0,
               p.SampleDesc_Count,p.SampleDesc_Quality,p.PrimitiveTopology,p.SampleMask
          FROM pipeline_states p JOIN render_target_formats f ON f.Key=p.RenderTargetFormats
         WHERE f.NumRenderTargets=1 AND p.ByteCode_VS IS NOT NULL AND p.ByteCode_PS IS NOT NULL''')
    result = {r[1:] for r in data if r[0] not in base}
    require(len(result) == 11, 'Z stored count')
    return result


def main():
    require(os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
            os.environ.get('GITHUB_ACTIONS') == 'true' and
            Path.cwd() == Path(os.environ['RUNNER_TEMP'])/'asd', 'Z CI only')
    folder = z_source.prepare()
    exe = Path('z-tools/lab.exe').resolve()
    (exe.parent/'D3D12').mkdir()
    shutil.copy2('D3D12/D3D12Core.dll', exe.parent/'D3D12')
    require('device=0' in checked(exe, 'root'), 'Z root')
    root = Path('z.rs').read_bytes()
    print('Z root SHA256', sha256(root).hexdigest())
    blobs = tuple(sorted((p.read_bytes() for p in folder.glob('*.bin')), key=lambda b: sha256(b).digest()))
    require(len(blobs) == 13, 'Z input')
    links, plans = propose(blobs, root)
    capture('f-empty', [], None, pixels=[])
    compiled = {k: stage('Z-'+k, batch, len(offer)) for k, (batch, offer) in plans.items()}
    sealed = fingerprint(plans, 'Z')
    print('Z SEALED', sealed)
    ref = source_reference(folder)
    require(len(set(ref)) == len(links) and set(ref) == set(links), 'Z sample pair mismatch')
    print('Z HEADER matches=11 startup=2 optional=9 no_sample_executable=1')
    requested, actual = observe(exe, ref)
    stored = states('z-reference')
    for tag, (_, proposed) in plans.items():
        n = len(proposed & requested)
        count = len(stored & states('f-Z-'+tag))
        require(n == count == (11 if tag == 'profile' else 0), 'Z mismatch')
        for t in TARGETS:
            keys, vals = compiled[tag][t]
            wanted, payload = actual[t]
            common = keys & wanted
            print(f'Z COMPARE {tag} {t} raw={n}/11 stored={count}/11 '
                  f'keys={len(common)}/11 values={len(vals & payload)}/22')
            if tag == 'profile':
                require((keys, vals) == (wanted, payload), 'Z compiled content')
    require(sealed == fingerprint(plans, 'Z') and '<no apps>' in checked(config, 'apps'),
            'Z seal or cleanup')
    print('Z PASS Microsoft MIT sample profile, independent native WARP calls, no game or timing')


if __name__ == '__main__':
    main()
