"""Regenerate the reviewable Actions inventory after an intentional workflow edit (PyYAML)."""
from pathlib import Path
import hashlib
import json
import re
import yaml

root = Path(__file__).resolve().parents[1]


def applicable(test, value):
    if not test.startswith('matrix.'):
        return True
    clauses = []
    for cond in test.split(' || '):
        match = re.fullmatch(r"matrix\.\w+ (==|!=) '?([\w-]+)'?",cond)
        if not match:
            raise ValueError(cond)
        clauses.append((value == match[2]) == (match[1]=='=='))
    return any(clauses)


def catalog():
    for key in ('lemmylevni-2','deney222'):
        path='.github/workflows/'+key+'.yml'
        raw=(root/path).read_bytes()
        spec=yaml.load(raw,Loader=yaml.BaseLoader)
        for name, job in spec['jobs'].items():
            axis=job.get('strategy',{}).get('matrix',{})
            if len(axis)>1:
                raise ValueError('review new matrix axes')
            for variant in next(iter(axis.values()),[None]):
                title=name+' ('+variant+')' if variant else job.get('name',name)
                for index,step in enumerate(job['steps'],2):
                    action=step.get('uses')
                    run=step.get('run','')
                    label=step.get('name') or ('Run '+action if action else 'Run '+run.splitlines()[0])
                    tests=sorted(set(re.findall(r'(?:tests|tools)/[a-zA-Z0-9._/-]+\.(?:py|ps1|sh|cpp|bat|cmd)\b',
                                                run.replace(chr(92),'/'))))
                    yield dict(workflow=path,digest=hashlib.sha256(raw).hexdigest(),job=title,step=index,
                               name=label,platform=job['runs-on'],required=applicable(step.get('if',''),variant),
                               tests=tests,commands_sha256=hashlib.sha256(run.encode()).hexdigest())


if __name__=='__main__':
    dest=root/'tests/denetim.jsonl'
    dest.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in catalog()),encoding='utf8')
