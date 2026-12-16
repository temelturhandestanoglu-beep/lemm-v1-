"""AA. Exact MIT sample input profile, without file, network or device access.

Pins agree in kanit/49740065738-Z.txt and kanit/49740742186-Z.txt. A match
identifies the lab inputs, not a runtime format or an installed application.
"""
from hashlib import sha256

import z_source


_REV = 'f07dd946f12850a735847a3eff51e1245a2327aa'
_MANIFEST = '6786e44d68f4347a8417d5cbd64b4938b55baca1cf739955d771344535420687'
_ROOT = '955bf1c3bc27f03062b58bec5b404fe7c15f3e135538cb3c072896a06fdea051'
# Byte sizes and SHA-256 of complete DXC containers, independent of filenames.
_PROGRAMS = frozenset({
    (2960, '1171843283ce0de4124e8247e2157db08cb40fb1e659950e03deb0de52e8ad1c'),
    (3112, '23f74bf028d700080c5647458c31d360b3e23e3e712877d27ce785568bee1e75'),
    (3828, 'a2b48eae3044695296d5fbb04032f16e8a6e0c45e4558da91c813984b4dcb1da'),
    (3868, 'ac0cb4babc7c1279d12c14d9ec38acecbe67a86dbd6f91b6b1bcc952d44ffced'),
    (3884, '2df624c615148c84c91c9e62f44db0a6b5efdd21d53e5e641ec58fd1854f99b5'),
    (3944, 'f243d37612efcd71f3619a28302ac377ec5cf90cd15dc836ec682156af8712e8'),
    (3992, 'c9631ddad48906f8e7b30dc183dd1c049b9c4970bb8a4701ec0370d6372277a2'),
    (4024, 'cd6b9314ed40526746d41d790477e6828877e02d1ce77627832298e2cdeddc67'),
    (4032, 'fabf6cac5797bdd6b4ede8b5c7e4bbb0e822c17fc68ec6ad21bf347709e88f6d'),
    (4036, 'bc3bcd023634ac92e3d27ab13591dfb4f6e6e8ee0fb4b595f1d2d75d1e27dada'),
    (4660, 'b3034893a4f9b7d279cbabbef1e4a78fe989ab6afb5a6efde1b0b24728f317c5'),
    (4676, 'dd98d452d6cbe919fc984cce6937693afe061dadc8e2ec2e1f527efac8217450'),
    (6748, 'af0e3f19e897cd44c0addb3e0c05e3761103a3b3df144cf810155e9fc93b1889'),
})


def verify(blobs, root, sources) -> tuple[bytes, ...]:
    """Require all three pinned input sets and return programs in digest order."""
    if type(sources) is not dict or len(sources) != 19 or any(type(k) is not str for k in sources):
        raise ValueError('AA source inventory')
    pins = z_source.FILES
    manifest = ''.join(f'{k}\t{n}\t{h}\n' for k, (n, h) in sorted(pins.items()))
    if z_source.COMMIT != _REV or sha256(manifest.encode()).hexdigest() != _MANIFEST:
        raise ValueError('AA unapproved source revision')
    if sources.keys() != pins.keys():
        raise ValueError('AA source names')
    for name, (size, expected) in pins.items():
        raw = sources[name]
        if type(raw) is not bytes or len(raw) != size or sha256(raw).hexdigest() != expected:
            raise ValueError('AA source mismatch '+name)
    if type(root) is not bytes or len(root) != 212 or sha256(root).hexdigest() != _ROOT:
        raise ValueError('AA root mismatch')
    if type(blobs) not in (list, tuple) or len(blobs) != 13:
        raise ValueError('AA shader inventory')
    by_hash = {}
    for blob in blobs:
        if type(blob) is not bytes or not 2960 <= len(blob) <= 6748:
            raise ValueError('AA shader size or type')
        h = sha256(blob).hexdigest()
        if (len(blob), h) not in _PROGRAMS or h in by_hash:
            raise ValueError('AA changed or repeated shader')
        by_hash[h] = blob
    return tuple(by_hash[h] for h in sorted(by_hash))


def controls(blobs, root, sources) -> int:
    ordered = verify(blobs, root, sources)
    if ordered != verify(ordered[::-1], root, dict(reversed(sources.items()))):
        raise AssertionError('AA input order dependence')

    def changed(raw):
        return raw[:-1] + bytes([raw[-1] ^ 1])

    invalid = [
        (ordered[:-1], root, sources),
        (ordered + ordered[:1], root, sources),
        (ordered[1:] + ordered[1:2], root, sources),
        ((bytearray(ordered[0]),) + ordered[1:], root, sources),
        (ordered, changed(root), sources),
        (ordered, root[:-1], sources),
        (ordered, bytearray(root), sources),
        (ordered, root, {k: v for k, v in sources.items() if k != 'PSOLibrary.h'}),
        (ordered, root, sources | {'unknown': b''}),
        (ordered, root, {k.lower(): v for k, v in sources.items()}),
    ]
    for i, blob in enumerate(ordered):
        invalid.append((ordered[:i]+(changed(blob),)+ordered[i+1:], root, sources))
    for name, raw in sources.items():
        invalid.append((ordered, root, sources | {name: changed(raw)}))
    for case in invalid:
        try:
            verify(*case)
        except ValueError:
            continue
        raise AssertionError('AA malformed input accepted')
    return len(invalid)
