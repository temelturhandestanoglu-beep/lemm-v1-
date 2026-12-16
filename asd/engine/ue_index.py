"""Read-only TOC and descriptor tags for self-contained PIPECACH v28 data.

Wire references: FabianFG/CUE4Parse cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f,
CUE4Parse/UE4/Shaders/PSOPipelineCache/{FPipelineCacheFile,
FPipelineCacheFileFormatTOC,FPipelineCacheFileFormatPSO}.cs.
No descriptor decoding, shader access, claim of compatibility or cache use.
"""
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
    # Ignore -1 sentinels and indistinguishable zero-filled metadata.
    if first < 0 or (first == 0 and last <= 0 and binds <= 0):
        return
    summary['first_frame_psos'] += 1
    lo, hi = summary['first_frame_min'], summary['first_frame_max']
    summary['first_frame_min'] = first if lo is None else min(lo, first)
    summary['first_frame_max'] = first if hi is None else max(hi, first)
    for threshold in summary['first_frame_at_most']:
        summary['first_frame_at_most'][threshold] += first <= int(threshold)


def inspect_index(data: bytes) -> dict:
    """Return aggregate metadata only. Reject a bad row instead of partial results."""
    _need(type(data) is bytes, 'bytes-required')
    if len(data) > MAX_BYTES:
        raise UnsupportedLayout('index-byte-budget')
    end = len(data)-_END.size
    _need(end >= _HEADER.size+_PREFIX.size+_ORDER.size, 'short-cache')
    magic, version, _, _, file_guid, toc, _ = _HEADER.unpack_from(data)
    _need(magic == 0x5049504543414348, 'cache-magic')
    if version != 28:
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
    usage = {kind:_summary() for kind in ('all', *_KINDS)}
    for _ in range(count):
        key, at, length, entry_guid, first, last, creates, binds, _, refs = take(_META)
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
        pos += refs*20
        take(_POST)  # UsageMask, EngineFlags, LastUsedUnixTime
        kind_id, = _TYPE.unpack_from(data, at)
        if kind_id >= len(_KINDS):
            raise UnsupportedLayout('descriptor-type')
        kind = _KINDS[kind_id]
        spans.append((at, at+length))
        counts[kind] += 1
        _add(usage[kind], first, last, creates, binds)
        _add(usage['all'], first, last, creates, binds)
    _need(pos == end, 'trailing-index-data')
    previous = _HEADER.size
    for start, stop in sorted(spans):
        _need(start >= previous, 'overlapping-descriptors')
        previous = stop
    return dict(version=version, rows=count, shared_guid=bool(shared), sort_order=order,
                descriptors=counts, usage=usage)
