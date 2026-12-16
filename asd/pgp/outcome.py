"""Admission rules for the two fixed probes produced with SDK 621, never for arbitrary games."""


def unsupported(output, names, refs, blobs):
    """Recognize only the observed Tier 0 rejection. This never accepts its output."""
    return (not names and not refs and not blobs and
            'Partial graphics programs are not supported on this device.' in output and
            'PartialGraphicsProgramsTier needs to be D3D12_PARTIAL_GRAPHICS_PROGRAMS_TIER_1_0' in output
            and 'Create State Object: 0 (13 failed)' in output)


def complete(output, names, refs, blobs, *, split):
    # An exit status of zero and a valid SQLite file can still mean every
    # object failed. Do not accept missing, duplicated or unreferenced groups.
    expected={(b'variant'+str(i).encode(),1) for i in range(7)}
    if split:
        expected.remove((b'variant6',1))
        expected.add((b'shared',1))
    rows=[s.strip() for s in output.splitlines() if s.strip().startswith('Create State Object:')]
    if (rows != [f'Create State Object: {len(expected)} (0 failed)'] or
            len(names)!=len(expected) or set(names)!=expected or
            len(refs)!=len(expected) or {(n,v) for n,v,key in refs}!=expected):
        return False
    keys={key for n,v,key in refs}
    return (all(keys) and len(blobs)==2*len(keys) and
            all(value for key,kind,value in blobs) and
            {key for key,kind,value in blobs}==keys and
            all(len({t for k,t,v in blobs if key==k})==2 for key in keys))
