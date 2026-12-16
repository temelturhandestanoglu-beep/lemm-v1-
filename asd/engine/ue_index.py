"""Read-only TOC and descriptor tags for self-contained PIPECACH v28 data.

Wire references: FabianFG/CUE4Parse cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f,
CUE4Parse/UE4/Shaders/PSOPipelineCache/{FPipelineCacheFile,
FPipelineCacheFileFormatTOC,FPipelineCacheFileFormatPSO}.cs.
No descriptor decoding, shader access, claim of compatibility or cache use.
"""
from hashlib import sha256
from struct import Struct

MAX_BYTES = 64 << 20
MAX_ROWS = 131072
_HEADER = Struct('<QIIB16sQQ')
_PREFIX = Struct('<QB')
_GUID = Struct('<16s')
_ORDER = Struct('<Ii')
# Key, location, per-entry GUID, packed stats, shader reference count.
_META = Struct('<IQQ16sqqQqIi')
_POST = Struct('<QHq')
_END = Struct('<Q')
_TYPE = Struct('<I')
_KINDS = ('compute', 'graphics', 'ray_tracing')
_ZERO = bytes(16)


class UnsupportedLayout(ValueError):
    """Outside this reader's version, layout or resource limits."""


def _need(condition, reason):
    if not condition:
        raise ValueError(reason)


def _summary():
    return dict(created_psos=0, creates=0, bound_psos=0, binds=0, unknown_bind_psos=0,
                repeat_psos=0, repeat_binds=0, used_on_distinct_frames=0,
                first_frame_psos=0, first_frame_min=None, first_frame_max=None,
                first_frame_at_most={'60':0, '300':0, '1800':0})


def _has_first(first, last, binds):
    # Ignore -1 sentinels and indistinguishable zero-filled metadata.
    return first > 0 or (first == 0 and (last > 0 or binds > 0))


def _add(summary, first, last, creates, binds):
    summary['created_psos'] += creates > 0
    summary['creates'] += creates
    summary['unknown_bind_psos'] += binds == -1
    summary['bound_psos'] += binds > 0
    summary['binds'] += max(0, binds)
    # Extra binds can occur within a single frame. They are not PSO creations.
    summary['repeat_psos'] += binds > 1
    summary['repeat_binds'] += max(0, binds-1)
    summary['used_on_distinct_frames'] += 0 <= first < last
    if not _has_first(first, last, binds):
        return
    summary['first_frame_psos'] += 1
    lo, hi = summary['first_frame_min'], summary['first_frame_max']
    summary['first_frame_min'] = first if lo is None else min(lo, first)
    summary['first_frame_max'] = first if hi is None else max(hi, first)
    for threshold in summary['first_frame_at_most']:
        summary['first_frame_at_most'][threshold] += first <= int(threshold)


def _overlap(counter, archive, data, start, count, stages, early):
    # These are unordered TOC references. Even a full match proves neither
    # that the body agrees nor that the raw bytecode is available or usable.
    ids = {data[k:k+20] for k in range(start,start+20*count,20)}
    if not ids or bytes(20) in ids or len(ids)!=count:
        counter['invalid_refs'] += 1
    elif any(k not in archive for k in ids):
        counter['missing'] += 1
    elif any(archive[k] is None for k in ids):
        counter['ambiguous'] += 1
    elif sorted(archive[k] for k in ids) != stages:
        counter['other_stages'] += 1
    else:
        counter['stage_set'] += 1
        counter['first_300'] += int(early)


def _parse(data, candidates=None, archive=None, *, audit=None):
    _need(type(data) is bytes, 'bytes-required')
    if len(data) > MAX_BYTES:
        raise UnsupportedLayout('index-byte-budget')
    end = len(data)-_END.size
    _need(end >= _HEADER.size+_PREFIX.size+_ORDER.size, 'short-cache')
    magic, version, _, _, file_guid, toc, _ = _HEADER.unpack_from(data)
    _need(magic == 0x5049504543414348, 'cache-magic')
    # Two additional observed table layouts are allowed only for retrospective
    # analysis. Neither runtime ranking nor the ordinary inventory accepts them.
    if audit is not None:
        _need(candidates is None and archive is None,'audit-only')
    if version != 28 and not (audit is not None and version in (25,29)):
        raise UnsupportedLayout('cache-version')
    _need(_HEADER.size <= toc <= end-_PREFIX.size, 'toc-offset')
    _need(_END.unpack_from(data, end)[0] == 0x454F462D4D41524B, 'cache-eof')
    pos = toc

    def take(fmt):
        nonlocal pos
        _need(pos+fmt.size <= end, 'truncated-index')
        fields = fmt.unpack_from(data, pos)
        pos += fmt.size
        return fields

    marker, shared = take(_PREFIX)
    _need(marker == 0x544F435354415232, 'toc-marker')
    _need(shared in (0, 1), 'guid-flag')
    if shared:
        common, = take(_GUID)
        _need(common == file_guid and common != _ZERO, 'shared-guid-conflict')
    order, count = take(_ORDER)
    if order not in (0, 1, 2):
        raise UnsupportedLayout('cache-order')
    _need(count > 0 and count <= (end-pos)//(_META.size+_POST.size), 'entry-count')
    if count > MAX_ROWS:
        raise UnsupportedLayout('index-row-budget')

    seen, spans = set(), []
    counts = dict.fromkeys(_KINDS, 0)
    stages = {'compute':[5], 'graphics':[0,3]}
    overlap = {k:dict(stage_set=0,first_300=0,missing=0,ambiguous=0,invalid_refs=0,other_stages=0)
               for k in stages}
    usage = {kind:_summary() for kind in ('all', *_KINDS)}
    for _ in range(count):
        key, at, length, entry_guid, first, last, creates, binds, stats_key, refs = take(_META)
        _need(key not in seen, 'duplicate-key')
        seen.add(key)
        # v28 still serializes the per-entry GUID in shared mode. A zero
        # placeholder or matching GUID is permitted, never a foreign source.
        _need(entry_guid == file_guid or (shared and entry_guid == _ZERO), 'entry-guid-conflict')
        _need(_HEADER.size <= at and _TYPE.size <= length <= toc-at, 'descriptor-extent')
        _need(min(first, last, binds) >= -1 and (last == -1 or last >= first), 'usage-counters')
        _need(0 <= refs <= (end-pos-_POST.size)//20, 'reference-extent')
        if refs > 32:
            raise UnsupportedLayout('reference-count')
        start_references = pos
        pos += refs*20
        take(_POST)  # UsageMask, EngineFlags, LastUsedUnixTime
        kind_id, = _TYPE.unpack_from(data, at)
        if kind_id >= len(_KINDS):
            raise UnsupportedLayout('descriptor-type')
        kind = _KINDS[kind_id]
        if audit is not None:
            _need(kind in stages and stats_key in (0,key),'unsupported-audit-row')
            _need((length==24 if kind_id==0 else length>=104) and 1<=refs<=5,
                  'unsupported-audit-prefix')
            # 20-byte compute ID or the five graphic slots in these samples.
            # The remaining state is opaque. Do not treat it as a valid recipe.
            prefix = {data[i:i+20] for i in range(at+4,at+(24 if kind_id==0 else 104),20)}
            prefix.discard(bytes(20))
            ids = {data[i:i+20] for i in range(start_references,start_references+20*refs,20)}
            _need(len(ids)==refs and prefix==ids, 'descriptor-index-disagreement')
            audit.append((first if _has_first(first,last,binds) else None,binds,ids))
        if archive is not None and kind in stages:
            early = stats_key in (0,key) and _has_first(first,last,binds) and first<=300
            _overlap(overlap[kind],archive,data,start_references,refs,stages[kind],early)
        spans.append((at, at+length))
        if (candidates is not None and kind != 'ray_tracing' and
                stats_key in (0, key) and _has_first(first, last, binds)):
            candidates.append((first, -binds, key, at, at+length))
        counts[kind] += 1
        _add(usage[kind], first, last, creates, binds)
        _add(usage['all'], first, last, creates, binds)
    _need(pos == end, 'trailing-index-data')
    previous = _HEADER.size
    for start, stop in sorted(spans):
        _need(start >= previous, 'overlapping-descriptors')
        previous = stop
    result = dict(version=version, rows=count, shared_guid=bool(shared), sort_order=order,
                  descriptors=counts, usage=usage)
    if archive is not None:
        result['id_overlap'] = overlap
    return result


def inspect_index(data: bytes, *, archive=None) -> dict:
    """Return aggregate metadata only. Reject a bad row instead of partial results."""
    return _parse(data,archive=archive)


def rank(data: bytes, eligible: dict[int, bytes], limit: int) -> list[int]:
    """Prioritize independently vetted descriptors in the same trusted capture.

    The caller validates the source, build, shaders and root signatures. Each pin
    covers the full serialized body including its descriptor tag. Usage metadata
    is a scheduling hint and cannot authorize a new descriptor. Return only keys.
    """
    _need(type(limit) is int and 0 <= limit <= MAX_ROWS, 'invalid-limit')
    _need(type(eligible) is dict and len(eligible) <= MAX_ROWS, 'invalid-manifest')
    approved = eligible.copy()
    for key, pin in approved.items():
        _need(type(key) is int and 0 <= key <= 0xffffffff, 'invalid-key')
        _need(type(pin) is bytes and len(pin) == 32, 'invalid-digest')

    # Reject malformed and overlapping spans before hashing. Even a zero budget
    # checks the complete index, including rows the caller did not approve.
    candidates = []
    _parse(data, candidates if limit and approved else None)
    view = memoryview(data)
    selected, seen = [], set()
    for _, _, key, start, stop in sorted(candidates):
        pin = approved.get(key)
        if pin is None or pin in seen or sha256(view[start:stop]).digest() != pin:
            continue
        selected.append(key)
        seen.add(pin)
        if len(selected) == limit:
            break
    return selected
