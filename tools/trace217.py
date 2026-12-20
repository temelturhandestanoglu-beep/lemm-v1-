"""Join DX9 CPU clocks by exact game/stage/frame identity. No inferred display or input times."""
from collections import defaultdict
from pathlib import Path
import argparse
import re

FRAME = re.compile(r'^DX9Frame217 (proxy|host) game=(\d+) gen=(\d+) id=(\d+) hz=(\d+) '
                   r'qpc=(\d+)/(\d+)/(\d+)/(\d+)$')


def frames(lines):
    entries, ambiguous = {}, set()
    for line in lines:
        m = FRAME.fullmatch(line.rstrip())
        if not m:
            continue
        key = tuple(map(int, m.groups()[1:4]))
        role = m[1]
        record = entries.setdefault(key, {})
        if role in record:
            # PID reuse across sessions, repeated file or repeated frame: never guess.
            ambiguous.add(key)
        record[role] = tuple(map(int, m.groups()[4:]))
    paired = {}
    for key, record in entries.items():
        if key in ambiguous or len(record) < 2:
            continue
        hz, start, post, stamp, ack = record['proxy']
        freq, upload, present, returned, done = record['host']
        if hz != freq or not hz or not all(key) or stamp != post:
            continue
        if not (0 < start <= post <= upload <= present <= returned <= done <= ack):
            continue
        paired[key] = tuple((end-begin)*1e6/hz for begin, end in (
            (start, post), (post, upload), (upload, present), (present, returned),
            (returned, done), (done, ack), (start, done), (start, ack)))
    return paired, len(entries)-len(paired)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    args = parser.parse_args()
    with args.log.open(encoding='utf-8', errors='replace') as inp:
        paired, skipped = frames(inp)
    print(f'joined={len(paired)} skipped_or_ambiguous={skipped}')
    by_stage = defaultdict(list)
    for (game, generation, _), row in paired.items():
        by_stage[game, generation].append(row)
    for (game, generation), samples in sorted(by_stage.items()):
        print(f'game={game} gen={generation} n={len(samples)} observed CPU times, microseconds')
        names = ('capture_to_post', 'post_to_upload', 'upload_to_present', 'present_call',
                 'present_return_to_copy_observed', 'copy_observed_to_ack',
                 'capture_to_copy_observed', 'capture_to_ack')
        for name, field in zip(names, zip(*samples)):
            values = sorted(field)
            stats = [values[(len(values)*p+99)//100-1] for p in (50, 95, 99, 100)]
            print(name, 'p50/p95/p99/max', '/'.join(f'{v:.1f}' for v in stats))


if __name__ == '__main__':
    main()
