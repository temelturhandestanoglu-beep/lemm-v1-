"""Read-only audit of three additional public UE projects, six recordings.

Each tuple pins the recording and both SHKs at one revision. Matching hashes
in these files do not provide shader programs, root signatures or permission
to construct pipelines. No changes to the runtime, scheduler or UE parser.
"""
from hashlib import sha256
from pathlib import Path
import sys
from urllib.request import build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_audit
from rogue_pair import Row, checked
import ue_index as ue

# Directory, expected cache version / engine CL / platform, capture, game
# SHK, global SHK. Atelier entries follow commit order, not measured dates.
PINS = {
    'atelier_first': (
        'SamLGameDev/Ateliers-Key/71c173631d05bbcda7d826b0b2777be6999f73c3/Game/GAM390Game/PSOCollection/',
        (29, 44394996, 49),
        (142378, '63249732de7fc6203c129f185da1b9da04b79e85f763ddf62db7fd7bf4708ba9',
         '++UE5+Release-5.6-CL-44394996-GAM390Game_PCD3D_SM6_FED717CA48BF99EA5FC3988F508680A6.rec.upipelinecache'),
        (230937, '6664698425809b964a30cdb7af2ac4f41817301d0c0a669399613e607036178c',
         'ShaderStableInfo-GAM390Game-PCD3D_SM6.shk'),
        (370933, '66f5ab69fe33bea15e1153ade216fd46ec6824e06759393dc4377966693794e4',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
    'atelier_old': (
        'SamLGameDev/Ateliers-Key/4f44753d6a19996294dfad55e2ecd46b459564da/Game/GAM390Game/PSOCollection/',
        (29, 44394996, 49),
        (143643, 'ea2e63329af90c736f8ec33cc13aa4a897b7d0d7f53bca19727b5940d863bdf2',
         '++UE5+Release-5.6-CL-44394996-GAM390Game_PCD3D_SM6_DB30F2B24193EE5493F2CF970A38B7C7.rec.upipelinecache'),
        (251767, '5127b8d4e201964405eb0fbcc4d46fe31ec5a24b8239c6f05dab80cde194e635',
         'ShaderStableInfo-GAM390Game-PCD3D_SM6.shk'),
        (370933, '66f5ab69fe33bea15e1153ade216fd46ec6824e06759393dc4377966693794e4',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
    'atelier_mid': (
        'SamLGameDev/Ateliers-Key/7012a3f2697c06f016766c361d24b6fbbd6f6412/Game/GAM390Game/PSOCollection/',
        (29, 44394996, 49),
        (177598, 'ebeedc51dbdb1dd19bb5c3bb5b8d7b9204f226b9975a81c07da589fcbd91b5b5',
         '++UE5+Release-5.6-CL-44394996-GAM390Game_PCD3D_SM6_820D765F490701169DBF92A30529F241.rec.upipelinecache'),
        (536481, 'fb51e30b817380eda2e0a912e80d587699263ff93aabf717c38c9207a08b31e2',
         'ShaderStableInfo-GAM390Game-PCD3D_SM6.shk'),
        (370933, '66f5ab69fe33bea15e1153ade216fd46ec6824e06759393dc4377966693794e4',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
    'atelier_new': (
        'SamLGameDev/Ateliers-Key/63a4dd7c9be07f5832714b38d6bb3a1f3ecea0c3/Game/GAM390Game/PSOCollection/',
        (29, 44394996, 49),
        (184078, 'dd6999a7ea5c2d886b7b696bc56c0c87e0235a78176309b2a891e2066c4c9ffb',
         '++UE5+Release-5.6-CL-44394996-GAM390Game_PCD3D_SM6_2B7BCFD64BB6E65CFDA7A490AF8C51EE.rec.upipelinecache'),
        (586514, '83ee59a783044769ea7ecc4be496fedf5c635553bcb11a73a28d81a546b24dc1',
         'ShaderStableInfo-GAM390Game-PCD3D_SM6.shk'),
        (370933, '66f5ab69fe33bea15e1153ade216fd46ec6824e06759393dc4377966693794e4',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
    'sun_new': (
        'UltiRed8/Sun-s-Arrival-2/bcd0588b8a1b5fc83603fe591ddefa41ac1f3cc8/PSOCollection/',
        (29, 44394996, 49),
        (175397, 'd43fc9dc6c5b09d8007760340215833146ad4276b6afd35e977907c0d428b00f',
         '++UE5+Release-5.6-CL-44394996-Sun_s_Arrival_PCD3D_SM6_FB6707E249AC92F6B7CC96AF2E556247.rec.upipelinecache'),
        (157261, '71c49efc692aa2c2e2575d042fb20b0e1b1e8fc2a0b83c4cc1e23437f6cc7438',
         'ShaderStableInfo-Sun_s_Arrival-PCD3D_SM6.shk'),
        (318947, 'a3c1ebdc9cffc352c83bb4e3a3abb60b010bc49cf4a63575baf800da7081b470',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
    'practice_new': (
        'pxmaschine/prj011-ue-practice/58b4409bc38e55facf08eecadfe880deca34e0cf/CollectedPSOs/',
        (28, 40574608, 49),
        (34641, '311a41a1fa29faf898545b7290f0fdfd886f7e547b41c6574a2b9a97cf24337f',
         '++UE5+Release-5.5-CL-40574608-UEPractice_PCD3D_SM6_D7A073BD41491E005D4F27B1D381578D.rec.upipelinecache'),
        (63088, '429ab812c75d85358c43222dd8a1e653b7fad4cdc90ca11e8ec9e122c3f50769',
         'ShaderStableInfo-UEPractice-PCD3D_SM6.shk'),
        (250418, '069fa57241b5966e2753953a32cb64331ba7b3e2f3b01ab36c5c4acabb7419ae',
         'ShaderStableInfo-Global-PCD3D_SM6.shk'),
    ),
}


def parse(data, metadata, header):
    """Read already validated TOC extents, in the original directory order."""
    audit = []
    ue._parse(data, audit=audit)
    fields = ue._HEADER.unpack_from(data)
    if fields[1:4] != header or header not in ((29,44394996,49),(28,40574608,49)):
        raise ValueError('unexpected recording version, build or platform')
    toc = fields[5]
    _, shared = ue._PREFIX.unpack_from(data, toc)
    pos = toc + ue._PREFIX.size + shared*ue._GUID.size + ue._ORDER.size
    rows = []
    for first, binds, ids in audit:
        if first is None or binds <= 0 or not ids <= metadata:
            raise ValueError('unknown usage or missing same-revision SHK reference')
        key, start, length, *_, refs = ue._META.unpack_from(data, pos)
        pos += ue._META.size + 20*refs + ue._POST.size
        kind = ue._KINDS[ue._TYPE.unpack_from(data, start)[0]]
        digest = sha256(data[start:start+length]).digest()
        rows.append(Row(kind, key, digest, first, binds, frozenset(ids)))
    return tuple(rows)


def _read(root, name, prefix, pin):
    if root == '--pinned-public':
        url = 'https://raw.githubusercontent.com/' + prefix + pin[2]
        source = build_opener(cache_audit.NoRedirect()).open(url, timeout=30)
    else:
        path = Path(root)/(name+'.bin')
        if path.is_symlink() or not path.is_file():
            raise ValueError('expected a regular file for '+name)
        source = path.open('rb')
    with source:
        return checked(pin, source.read(pin[0]+1))


def load(root):
    """Return recording name -> immutable TOC rows. Reject incomplete groups."""
    captures = {}
    seen = set()
    for name, (prefix, header, rec, game, common) in PINS.items():
        data = _read(root, name, prefix, rec)
        metadata = cache_audit.stable_ids(_read(root, name+'_game', prefix, game))
        metadata.update(cache_audit.stable_ids(_read(root, name+'_global', prefix, common)))
        captures[name] = parse(data, metadata, header)
        guid = ue._HEADER.unpack_from(data)[4]
        if guid in seen or guid == bytes(16):
            raise ValueError('duplicate or zero recording GUID')
        seen.add(guid)
    return captures


def run(root):
    for name, rows in load(root).items():
        prefix, header, *files = PINS[name]
        print(f'THIRD recording={name} path={prefix} header={header}')
        for suffix, (size, digest, _) in zip(('', '_game', '_global'), files):
            print(f'THIRD source={name+suffix} bytes={size} sha256={digest}')
        refs = {key for r in rows for key in r.ids}
        print(f'THIRD name={name} rows={len(rows)} distinct_refs={len(refs)} missing_shk_refs=0')
        for kind in ('graphics','compute'):
            first = [r.first for r in rows if r.kind == kind]
            print(f'THIRD kind={kind} rows={len(first)} frame0={first.count(0)} '
                  f'frame1_300={sum(1<=f<=300 for f in first)} '
                  f'frame1_1800={sum(1<=f<=1800 for f in first)}')
    print('THIRD PASS projects=3 captures=6 metadata=12 driver_calls=0 game_runs=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Provide an offline sample directory or --pinned-public')
    run(sys.argv[1])
