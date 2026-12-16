"""Count UE SM6.6 stage declarations, never emit programs or proposed pairs.

Restricted to the four reviewed offline samples in MOTOR-ARSIV.md. Identical
interface declarations are neither necessary nor sufficient evidence that a
renderer uses a pair. No input layouts, bindings or fixed states are inferred.
"""
from pathlib import Path
from struct import unpack_from
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import cooked_lab
from dc_plan import chunks
from o_signature import _ELEMENT
import release_bind as rb
from ue_inputs import FORMATS, require


def layout(part):
    """Compare ordered declarations only, not read/write flags or interpolation."""
    require(len(part) >= 8, 'signature-header')
    count, first = unpack_from('<II', part)
    names = first + count * _ELEMENT.size
    require(count <= 128 and first == 8 and names <= len(part), 'signature-count')
    elements = []
    for i in range(count):
        stream, offset, index, system, dtype, reg, mask, rw, pad, precision = (
            _ELEMENT.unpack_from(part, first + i * _ELEMENT.size))
        end = part.find(b'\0', offset, offset + 129)
        require(names <= offset < end and not stream and not pad and
                0 < mask <= 15 and rw <= 15, 'signature-field')
        elements.append((part[offset:end].upper(), index, system, dtype, reg, mask, precision))
    return tuple(elements)


def audit(raw, meta, decode):
    ids, table = rb.index(raw, meta)
    require(len(ids) <= 4096, 'fixture-budget')
    stats = dict(records=len(ids), vs66=0, ps66=0, legacy=0, other=0, roots=0,
                 maps=len(table['maps']), mixed66_maps=0)
    signatures = {}
    # programs() checks each DXIL/SHEX/SHDR stage against the UE frequency,
    # container extents, program model, bitcode framing and PSV stage if present.
    selected = rb.select(raw, ids, table, ids, decode)
    for key, freq, blob in rb.programs(raw, selected, decode):
        if freq not in (0, 3):
            stats['other'] += 1
            continue
        parts = chunks(blob)
        stats['roots'] += int(b'RTS0' in parts)
        if b'DXIL' not in parts:
            stats['legacy'] += 1
            continue
        require(b'PSV0' in parts and unpack_from('<H', parts[b'DXIL'])[0] == 0x66,
                'expected-sm66-with-psv')
        tag = b'OSG1' if freq == 0 else b'ISG1'
        require(tag in parts, 'missing-interface')
        signatures[key] = layout(parts[tag])
        stats['vs66' if freq == 0 else 'ps66'] += 1

    # Pixel slot bitsets avoid materializing the Cartesian product. The same
    # pair appearing in several maps counts once per archive, never globally.
    keys = tuple(ids)
    co_map, same_layout = [0] * len(keys), [0] * len(keys)
    for start, count, _, _ in FORMATS[2].iter_unpack(table['spans']):
        vs, ps, by_layout = set(), 0, {}
        indices = table['indices'][4*start:4*(start+count)]
        for slot, in FORMATS[5].iter_unpack(indices):
            key = keys[slot]
            if key not in signatures:
                continue
            if ids[key] == 0:
                vs.add(slot)
            else:
                ps |= 1 << slot
                sig = signatures[key]
                if sig:
                    by_layout[sig] = by_layout.get(sig, 0) | (1 << slot)
        if vs and ps:
            stats['mixed66_maps'] += 1
            for slot in vs:
                co_map[slot] |= ps
                same_layout[slot] |= by_layout.get(signatures[keys[slot]], 0)
    stats['co_map'] = sum(x.bit_count() for x in co_map)
    stats['same_layout'] = sum(x.bit_count() for x in same_layout)
    return stats


def run(root):
    with TemporaryDirectory() as tmp:
        decode = cooked_lab.decoder(root, Path(tmp))
        for name in ('plunder', 'sm5', 'genome', 'genome5'):
            raw, meta = (cooked_lab.verified(root, cooked_lab.SAMPLES, name + '/' + file)
                         for file in ('archive.bin', 'meta.json'))
            stats = audit(raw, meta, decode)
            print('PGP_UE', name, *(f'{key}={n}' for key, n in stats.items()))
    print('PGP_UE PASS game_psos=0 driver_calls=0 shader_compiler_calls=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected directory of pinned cooked_lab fixtures')
    run(Path(sys.argv[1]).resolve())
