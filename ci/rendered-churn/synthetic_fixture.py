"""Unit-test inputs only. Never use these synthetic records as native evidence."""
from pathlib import Path

# Explicit multipliers for A, B, resized A, resized B, plus A's destruction flag.
SCHEDULE = (
    (2, 4, 0, 0, False), (3, 5, 5, 0, False), (4, 6, 0, 6, False),
    (5, 2, 2, 0, True), (6, 3, 0, 0, False), (2, 4, 4, 4, False),
    (3, 5, 0, 0, False), (4, 6, 6, 0, True), (5, 2, 0, 2, False),
    (6, 3, 3, 0, False), (2, 4, 0, 0, False), (3, 5, 5, 5, True),
)


def write_ppm(path: Path, image):
    width, height = image['w'], image['h']
    def rgb(word):
        return f'{word & 255} {(word >> 8) & 255} {(word >> 16) & 255} '.encode()
    background = rgb(image['outside'])
    source_x = 8 + (image['frame'] * 17) % (width - 32)
    with path.open('wb') as out:
        out.write(f'P3\n{width} {height}\n255\n'.encode())
        for y in range(height):
            row = [background] * width
            if 1 <= y <= 4:
                row[1:5] = [rgb(image['anchor'])] * 4
            if 20 <= y <= 29:
                row[source_x:source_x+14] = [rgb(image['sourceShape'])] * 14
            if image['y'] <= y < image['y']+10:
                x = image['x']
                row[x:x+14] = [rgb(image['moving'])] * 14
            out.write(b''.join(row) + b'\n')


class Synthetic:
    def __init__(self, directory, mode, group_us=None, gap_us=0):
        self.directory = directory
        self.mode = mode
        self.group_us = group_us or (9_000_000 if mode == 'soak' else 12_000)
        self.gap_us = gap_us
        self.us = 3_000
        self.calls = 0
        self.rows = []
        self.frames = dict(A=0, B=0)
        self.epochs = dict(A=0, B=0)
        self.chains = {}

    def emit(self, event, **fields):
        self.rows.append(dict(event=event, t=self.us//1000, **fields))
        self.us += 10

    def probes(self, label):
        chain = self.chains[label]
        common = dict(chain=label, gen=chain['gen'], local=0, ready=False, wrapperUs=3)
        self.emit('present', **common, purpose='probe', flags=1, hr=0, delta=1, one=False,
                  buffer=0, postBuffer=0, nativeUs=2)
        self.emit('present', **common, purpose='busy', flags=8, hr=0x887a000a, delta=0,
                  one=True, buffer=-1, postBuffer=-1, nativeUs=0)

    def open(self, label):
        self.epochs[label] += 1
        # Deliberately reuse all of A's retired addresses.
        base = 1000 if label == 'A' else 2000
        self.emit('incarnation', chain=label, epoch=self.epochs[label], lastFrame=self.frames[label])
        self.emit('open', chain=label, gen=1, w=320, h=180, visible=True, factoryHr=0,
                  queueHr=0, queue=base, resolved=base, list=base+1)
        self.emit('feature', chain=label, gen=1, capacity=5, handle=base+2)
        self.chains[label] = dict(base=base, gen=1, w=320, h=180, index=0, fence=0)
        self.probes(label)

    def resize(self, label, w, h):
        c = self.chains[label]
        c.update(gen=c['gen']+1, w=w, h=h, index=0)
        self.emit('resize', chain=label, gen=c['gen'], w=w, h=h, hr=0, ready=False)
        self.probes(label)

    def group(self, label, mult, capture=False):
        begin = self.us
        self.frames[label] += 1
        frame = self.frames[label]
        c = self.chains[label]
        base, gen, width, height = (c[k] for k in ('base', 'gen', 'w', 'h'))
        source = base+10+gen
        for n in range(mult):
            self.us = begin + (2*n+1)*self.group_us//(2*mult+1)
            slot, index = n-1, c['index']
            target = base+100+gen*2+index
            common = dict(chain=label, gen=gen, frame=frame, slot=slot)
            if n:
                self.emit('attempt', **common, count=mult-1, result=1, before=self.calls,
                          after=self.calls+1, pf=frame, pi=slot, pc=mult-1, pg=gen, w=width,
                          h=height, queue=base, list=base+1, handle=base+2, source=source, target=target)
                self.calls += 1
            c['fence'] += 1
            red = frame % 256
            src = 0xff328e00 + red
            image = dict(**common, mult=mult, w=width, h=height, buffer=index, source=source,
                         target=target, fence=c['fence'], completed=c['fence'],
                         x=8+(17*frame+7*n)%(width-32),
                         y=20 if n == 0 else 55+(7*frame+3*slot)%(height-95),
                         anchor=0xff000000+(gen%256)*65536+(0x1100 if label=='A' else 0x2200)+red,
                         outside=0xff20160c, sourceShape=src,
                         moving=src if n==0 else 0xff229500+slot*0x10100+red)
            self.emit('image', **image)
            if capture and n < 2:
                name = f'capture-{label}-g{gen}-f{frame}-s{slot}.ppm'
                self.emit('capture', **common, mult=mult, buffer=index, fence=c['fence'], file=name)
                write_ppm(self.directory / name, image)
            if n == mult - 1:
                self.us = begin + self.group_us - 20
            self.emit('present', chain=label, gen=gen, purpose='image', flags=0, hr=0,
                      delta=1, local=1, one=n>0, ready=True, buffer=index, postBuffer=1-index,
                      wrapperUs=9, nativeUs=8)
            c['index'] = 1-index
        self.us = begin+self.group_us
        self.emit('group', chain=label, gen=gen, frame=frame, mult=mult,
                  beginUs=begin, endUs=self.us, workUs=self.group_us)

    def destroy(self, label):
        self.emit('retire', chain=label, gen=self.chains.pop(label)['gen'])
        self.emit('destroyed', chain=label, epoch=self.epochs[label], lastFrame=self.frames[label])

    def build(self):
        smoke = self.mode == 'smoke'
        scope = dict(privateHost=False, physicalGpu=False)
        self.emit('start', case='r7-'+self.mode, pid=4567, displayObserved=False)
        self.emit('device', warp=True, vendor=0x1414, debug=0, info=0, dxgiDebug=0)
        self.emit('diagnostic_setup', d3d12Debug=True, d3d12Info=True, d3d12Callback=True,
                  d3d12FilterApplied=True)
        self.emit('r7_begin', schema=1, mode=self.mode, **scope)
        self.open('A')
        self.open('B')
        for cycle, (a, b, resized_a, resized_b, reopen) in enumerate(SCHEDULE, 1):
            begin = self.us
            self.emit('cycle_begin', cycle=cycle)
            self.group('A', a, smoke and cycle==1)
            self.group('B', b, smoke and cycle==1)
            if resized_a:
                self.resize('A', *( (640,360) if cycle in (2,6,10) else (320,180) ))
                self.group('A', resized_a, smoke and cycle==2)
            if resized_b:
                self.resize('B', *( (384,216) if cycle in (3,9) else (320,180) ))
                self.group('B', resized_b, smoke and cycle==3)
            if reopen:
                self.destroy('A')
                self.group('B', 4)
                self.emit('survivor', chain='B', epoch=1, queue=2000, frame=self.frames['B'])
                self.open('A')
                self.group('A', 3, smoke and cycle==4)
            self.emit('cycle_end', cycle=cycle, beginUs=begin, endUs=self.us, workUs=self.us-begin)
            self.us += self.gap_us
        self.destroy('A')
        self.destroy('B')
        audit = dict(stored=0, retrieved=0, allowed=0, denied=12, discarded=0)
        self.emit('d3d12_audit', filterApplied=True, callback=True, liveSerious=0, **audit)
        self.emit('debug', d3dMessages=0, errors=0, dxgiFilterApplied=True, dxgiMessages=0,
                  dxgiStored=0, dxgiAllowed=0, dxgiDenied=13, dxgiDiscarded=0, dxgiErrors=0,
                  dxgiNonSeriousStored=0)
        self.emit('post_destroy_dxgi', errors=0, **dict(audit, denied=14))
        self.emit('r7_end', cycles=12, epochsA=4, groupsA=21, groupsB=19,
                  groupWorkUs=40*self.group_us, **scope)
        self.emit('end')
        return self.rows
