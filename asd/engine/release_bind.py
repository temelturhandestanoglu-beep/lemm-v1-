"""Bind a trusted lab release to immutable bytes before selective unpacking.

Release is supplied out of band by the approved producer. Calculating its
digests from discovery results would defeat the checks. There is no game
profile discovery, DX12 execution, native decoder or filesystem access here.
"""
from dataclasses import dataclass
from io import BytesIO

import cooked
import ue_index
import ue28
from ue_inputs import Budget, Reader, FORMATS, MAX_RAW, MAX_BYTES, MAX_CACHE, _library, require
from u_fixture import table
from u_library import Profile, LIMIT, digest, program


@dataclass(frozen=True)
class Release:
    profile: Profile    # fixed build, v28 capture hash, program pins, DSV policy
    root: bytes         # SHA-256 of externally supplied root signature
    archive: bytes      # SHA-256 of the entire cooked v2 archive
    metadata: bytes     # SHA-256 of the matching asset map


def _valid(value, size=32):
    return type(value) is bytes and len(value) == size and any(value)


def _approved(release, build, depth, cache, wrapped, info, root):
    require(type(release) is Release and type(release.profile) is Profile, 'missing-release')
    profile = release.profile
    require(_valid(build) and _valid(profile.build) and profile.build == build, 'build-revision')
    require(type(depth) is int and type(profile.depth) is int and
            depth == profile.depth and depth in (24,32), 'depth-policy')
    for data, pin, limit, reason in (
            (cache,profile.cache,MAX_CACHE,'cache-revision'),
            (wrapped,release.archive,MAX_BYTES,'archive-revision'),
            (info,release.metadata,2 << 20,'metadata-revision'),
            (root,release.root,MAX_RAW,'root-revision')):
        require(type(data) is bytes and 0 < len(data) <= limit and
                _valid(pin) and digest(data) == pin, reason)
    pins = {}
    require(type(profile.inventory) is tuple and 0 < len(profile.inventory) <= 96, 'inventory')
    for item in profile.inventory:
        require(type(item) is tuple and len(item) == 3, 'program-pin')
        key, stage, tag = item
        require(_valid(key,20) and type(stage) is int and stage in (0,3) and
                _valid(tag) and key not in pins, 'program-pin')
        pins[key] = stage,tag
    require(len({tag for _,tag in pins.values()}) == len(pins), 'repeated-program')
    return pins


def _requests(cache, pins):
    # The index alone cannot verify which slot uses which ID or fixed state.
    require(len(cache) <= 74+527*128, 'graphics-budget')
    index = ue_index.inspect_index(cache)
    require(index['rows'] == index['descriptors']['graphics'], 'graphics-only')
    rows = ue28.parse(cache)
    require(len({(r.vs,r.ps,r.perm) for r in rows}) == len(rows), 'duplicate-state')
    needed = {}
    for row in rows:
        for key,stage in ((row.vs,0),(row.ps,3)):
            require(key in pins and pins[key][0] == stage, 'unapproved-reference')
            needed[key] = stage
    return rows,needed


def index(wrapped, info):
    require(type(wrapped) is bytes and len(wrapped)<=MAX_BYTES,'archive-size')
    layout = {}
    ids = _library(Reader(BytesIO(wrapped),len(wrapped),Budget()),{},details=layout)
    cooked._maps(info,layout['maps'])
    return ids,layout


def select(wrapped, ids, layout, needed, decode):
    # Validate all selected extents before the first decode.
    require(all(ids.get(k) == stage for k,stage in needed.items()), 'missing-or-wrong-stage')
    selected = {}
    for i,(offset,size,raw,stage) in enumerate(FORMATS[3].iter_unpack(layout['code'])):
        key = layout['ids'][20*i:20*i+20]
        if key not in needed:
            continue
        start = layout['start']+offset
        require(64 <= raw <= MAX_RAW, 'shader-size')
        if size < raw:
            require(callable(decode) and size >= 2 and wrapped[start:start+2] == b'\x8c\x0a',
                    'unsupported-codec')
        selected[key] = start,size,raw,stage
    return selected


def programs(wrapped, selected, decode):
    require(sum(raw for _,_,raw,_ in selected.values())<=cooked.MAX_TOTAL,'decode-budget')
    for key,(start,size,raw,stage) in selected.items():
        data = wrapped[start:start+size]
        if size < raw:
            data = decode(data,raw)
        require(type(data) is bytes and len(data) == raw, 'decoder-length')
        code,_,_ = cooked._program(data,stage)
        yield key,stage,code


def bind(release, build, depth, cache, wrapped, info, root, decode=None):
    """Return a compact raw v2 archive for the pinned VS+PS lab consumer only.

    Missing inputs or unknown PSOs reject the batch. A supplied decoder must be
    trusted by the caller for this exact archive. Unreferenced payloads are not
    decompressed and their shader programs are not approved for execution.
    """
    pins = _approved(release,build,depth,cache,wrapped,info,root)
    rows,needed = _requests(cache,pins)
    selected = select(wrapped,*index(wrapped,info),needed,decode)
    # Bound allocation of both the compact v2 table and the later B/B/B/G batch.
    # Wrapped byte counts conservatively include the UE resource table and tail.
    require(28+sum(93+raw for _,_,raw,_ in selected.values()) <= LIMIT, 'library-budget')
    require(4+sum(848+len(root)+selected[r.vs][2]+selected[r.ps][2] for r in rows)
            <= LIMIT, 'batch-budget')
    entries = []
    for key,stage,code in programs(wrapped,selected,decode):
        require(digest(code) == pins[key][1], 'program-digest')
        program(code,stage)  # lab consumer requires SM6.0, PSV and external root
        entries.append((key,stage,code))
    return table(entries)
