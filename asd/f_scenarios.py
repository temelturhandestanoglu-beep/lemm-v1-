"""Synthetic test designer and scoring. Never imported by f_select or f_recipe."""
from collections import defaultdict
from random import Random
from statistics import mean
from hashlib import sha1

from f_select import choose,require,protected

# S = supplied only, N = bounded neighbours. T = captured profile alone.
# U = union of the two sources, with optional extra candidates.
METHODS = {'S12':12,'N24':24,'N32':32,'N40':40,'N48':48,'N96':96,'T26':26,
           'P40':40,'P104':104,'U32':32,'U40':40,'U48':48,'U96':96,'U128':128}
ROUTES = ('near','far','free','swap')


def setup(seed):
    # Index i here is an opaque fixture handle and is NEVER passed to the planner.
    rng=Random(seed)
    order=rng.sample(range(8),8)
    pairing=rng.sample(range(8),8)
    known=set()
    training=set()
    for i in order[:6]:
        states=rng.sample(range(16),2)
        known.update((i,v) for v in states)
        training.add((i,rng.choice(states)))
        # Correlated training example: small changes to known states.
        training.update((i,v) for v in rng.sample(neighbours(states),2))
    for i in order[6:]:
        training.update((i,v) for v in rng.sample(range(16),4))
    require((len(known),len(training),len(known&training))==(12,26,6),'training sizes')
    return pairing,known,training


def neighbours(states):
    return [v for v in range(16) if min((v^u).bit_count() for u in states)==1]


def exam(known,seed):
    # No teacher or candidates passed in. Two probes with opposite synthetic
    # state distributions, an independent uniform probe and a pairing shift.
    rng=Random(seed)
    tests={tag:set(known) for tag in ROUTES}
    for i in range(8):
        seen=sorted(v for j,v in known if i==j)
        missing=sorted(set(range(16))-set(seen))
        if seen:
            close=neighbours(seen)
            distant=sorted(set(missing)-set(close))
            a,b,c=rng.sample(close,3),rng.sample(distant,3),rng.sample(missing,3)
        else:
            states=rng.sample(missing,8)
            a,b,c=states[:4],states[4:],rng.sample(missing,4)
        for tag,states in zip(ROUTES,(a,b,c,c)):
            tests[tag].update((i,v) for v in states)
    require(tests['near']&tests['far']==known,'near/far leakage')
    for tag,rows in tests.items():
        require(len(rows)==38,'exam size')
        tests[tag]=rng.sample(sorted(rows),38)
    return tests


def stage_indices(mapping,known,tag):
    out=list(mapping)
    if tag=='swap':
        a,b=sorted(set(range(8))-{i for i,_ in known})
        out[a],out[b]=out[b],out[a]
    return out


def index(schedule,vs,ps,mapping):
    return [(vs[i],ps[mapping[i]],v) for i,v in schedule]


def symbols(known,training):
    for tag,n in METHODS.items():
        if tag[0]=='P':
            yield tag,protected(known,training,n-8,n)
            continue
        yield tag,choose(set() if tag[0]=='T' else known,training if tag[0] in 'TU' else set(),n)


def simulation(repeats=1024):
    """Paired robustness test, discrete states only. No compilation or hit rates."""
    table=defaultdict(list)
    diff=defaultdict(list)
    vs=[sha1(f'synthetic-v{i}'.encode()).digest() for i in range(8)]
    ps=[sha1(f'synthetic-p{i}'.encode()).digest() for i in range(8)]
    for k in range(repeats):
        mapping,known,teacher=setup(70000+k)
        base=set(index(known,vs,ps,mapping))
        extra=set(index(teacher,vs,ps,mapping))
        proposals=dict(symbols(base,extra))
        require(all(len(p)==METHODS[t] for t,p in proposals.items()),'budget')
        require(proposals['N32']<proposals['P40']<proposals['P104'] and
                proposals['N96']<proposals['P104'] and proposals['P104']==proposals['N96']|extra,
                'protected baseline')
        require(protected(base,extra,32,39)==proposals['N32'],'no partial novel group')
        require(base|extra==proposals['U32'],'exact merge')
        require(proposals['N24']<proposals['N32']<proposals['N48']<proposals['N96'],'monotonic N')
        require(proposals['U32']<proposals['U48']<proposals['U96']<proposals['U128'],'monotonic U')
        for route,schedule in exam(known,900000+k).items():
            target=set(index(schedule,vs,ps,stage_indices(mapping,known,route)))
            require(len(target & proposals['N96'])==30,'upper bound for six pairs')
            require(len(target & proposals['U128'])==(30 if route=='swap' else 38),'known-pair universe')
            for tag,offer in proposals.items():
                table[route,tag].append(len(target&offer))
            for a,b in [('P40','N32'),('P40','N40'),('P104','N96')]:
                diff[route,a+'-'+b].append(len(target&proposals[a])-len(target&proposals[b]))
            for n in (32,40,48,96):
                diff[route,n].append(len(target&proposals['U'+str(n)])-len(target&proposals['N'+str(n)]))
    for key,samples in table.items():
        samples.sort()
        print('F SIM',*key,f'n={repeats} mean={mean(samples):.3f} '
              f'p05={samples[(repeats-1)*5//100]} p95={samples[(repeats-1)*95//100]} '
              f'min={samples[0]} max={samples[-1]}')
    for key,samples in diff.items():
        print('F PAIRED',*key,f'mean={mean(samples):.3f} win={sum(x>0 for x in samples)} '
              f'equal={samples.count(0)} loss={sum(x<0 for x in samples)}')
    print('F SIM PASS / discrete synthetic cases only')


if __name__=='__main__':
    simulation()
