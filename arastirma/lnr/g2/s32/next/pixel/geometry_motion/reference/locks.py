"""One-use gates for independent targets. Metadata only until a durable receipt exists."""
from silver import r1pair as r

LEDGER=r.WORK/'geometry_motion'/'spent'
DOMAINS=('physical','geometry','game','silver')
PINS=('weights','model_format','shader','precision','runtime','configuration',
      'generator','measurement','source','geometry_contract','package','dependencies')
FAMILY=('family','scene','recipe','input','target','geometry','material','route','lamp')
UNIQUE=('family','scene','recipe','input','target','geometry')


def plan(kind,binding,families,exclude,groups):
    r.need(kind in DOMAINS and set(binding)==set(PINS) and all(map(r.checksum,binding.values())),
           'incomplete candidate identity')
    r.need(len(families)>=8 and exclude and groups and all(map(r.text,groups))
           and len(groups)==len(set(groups)),'insufficient support or exclusions')
    seen=set()
    for row in [*exclude,*families]:
        r.need(set(row)==set(FAMILY) and all(map(r.checksum,row.values())),'family lineage')
    for row in exclude:
        seen.update((k,row[k]) for k in UNIQUE)
    for row in families:
        current={(k,row[k]) for k in UNIQUE}
        r.need(not seen.intersection(current),'repeated family or source')
        seen.update(current)
    return dict(format='LNR-GM-EXAM-1',kind=kind,pins=binding,families=families,exclude=exclude,
                groups=groups,signals=['fp32','srgb8'],draws=4000,seed=2027,min_pixels=64)


def freeze(path,kind,binding,families,exclude,groups):
    data=plan(kind,binding,families,exclude,groups)
    path=r.private(path)
    r.need(path.is_relative_to(r.WORK/'geometry_motion'),'private geometry_motion only')
    r.write_once(path,data)
    return r.digest(data)


def consume(path,seal,kind,binding,eligible,measure):
    path=r.private(path)
    r.need(eligible is True and path.is_relative_to(r.WORK/'geometry_motion'),'open veto')
    doc=r.read(path)
    now=plan(kind,binding,doc['families'],doc['exclude'],doc['groups'])
    r.need(doc==now and r.digest(now)==seal,'mismatched exam')
    # A duplicate lock path cannot reopen the same family under a changed model.
    # Keep this ledger across all independent attempts. Tests replace LEDGER
    # with their own temporary directory, never a production family.
    ledger=LEDGER
    ledger.mkdir(mode=0o700,exist_ok=True)
    for family in doc['families']:
        for key in UNIQUE:
            name=r.digest([kind,key,family[key]])
            r.write_once(ledger/(name+'.spent'),dict(domain=kind,seal=seal))
    r.write_once(path.with_name(path.name+'.spent'),dict(seal=seal))
    result=measure(doc)
    r.need(r.digest(doc)==seal and doc==r.read(path) and result['seal']==seal and
           result['binding']==binding and result['families']==now['families'],'detached evidence')
    return result
