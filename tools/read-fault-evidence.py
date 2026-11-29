#!/usr/bin/env python3
"""Decode a local version-1 LMVD capture using only the standard library."""
import argparse
import json
import os
import re
import struct
import tempfile
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("fault-evidence-schema-v1.json")
MAGIC = 0x44564D4C
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def require(test, message):
    if not test:
        raise ValueError(message)


def words(data, offset, count):
    return struct.unpack_from(f"<{count}I", data, offset)


def number(w, offset):
    return w[offset] | w[offset+1] << 32


def checksum(w, salt=0):
    result = 2166136261 ^ salt
    for value in w:
        result = ((result ^ value) * 16777619) & 0xffffffff
    return result


def string(w, start, count):
    data = struct.pack(f"<{count}I", *w[start:start+count])
    value, nul, padding = data.partition(b'\0')
    require(nul and not any(padding) and value and all(32 <= b <= 126 for b in value), "Geçersiz yapı kimliği")
    return value.decode("ascii")


def identity(w):
    require(w[:5] == (MAGIC, 1, 1, 148048, 0x01020304), "Bilinmeyen biçim, sözlük, boyut veya bayt sırası")
    require(checksum(w[:60]) == w[60], "Başlık sağlama toplamı uyuşmuyor")
    h = dict(architecture=w[5], pid=w[6], birth=number(w,7), capture=number(w,9),
             frequency=number(w,11), qpc=number(w,13), utc=number(w,15),
             product=string(w,17,8), build=string(w,25,24), revision=string(w,49,11))
    require(h['architecture'] in (32,64) and all(h[k] for k in ('pid','birth','capture','frequency','qpc','utc')), "Eksik süreç veya saat kimliği")
    require(h['product']=='Lemmylevni', 'Bilinmeyen ürün')
    rev=h['revision']
    require(rev=='unknown' or re.fullmatch(r'[0-9a-f]{40}',rev), "Geçersiz kaynak revizyonu")
    short=re.findall(r'\(([0-9a-f]{12})\)',h['build'])
    require(rev=='unknown' or all(rev.startswith(s) for s in short), "Yapı ve kaynak revizyonu uyuşmuyor")
    return h


def fields(w, offset, names):
    mask=w[offset]
    require(mask < 1 << len(names), "unknown_flags")
    result={}
    for i, name in enumerate(names):
        v=number(w, offset+1+2*i)
        if mask & 1 << i:
            result[name]=v
        else:
            require(v==0, "undeclared_field")
    return result


def record(w, published, pool, incomplete):
    require(w[0] and w[0]==published>>1 and w[2], "invalid_ticket_or_thread")
    site=SCHEMA['sites'].get(str(w[3]))
    require(site is not None, f"unknown_site_{w[3]}")
    r=dict(invocation=w[0], parent=w[1], thread=w[2], site_id=w[3], site=site[0], component=site[1],
           source=site[2], operation=site[3], entered=number(w,8), returned=number(w,10), raw=number(w,12),
           correlation=fields(w,14,SCHEMA['correlation']), details=fields(w,37,SCHEMA['details']),
           incomplete_update=incomplete)
    for pos,key in enumerate(('evidence','outcome','domain','kind'),4):
        require(w[pos]<len(SCHEMA[key]),f"unknown_{key}")
        r[key]=SCHEMA[key][w[pos]]
    require(r['entered']>0 and (not r['parent'] or r['parent']<r['invocation']), "invalid_entry")
    if r['outcome']=='Running':
        require(pool=='live' and r['returned']==0 and r['domain']=='None' and not r['raw'], "invalid_running")
    else:
        require(r['returned']>=r['entered'], "invalid_return")
    require(pool!='live' or r['kind']=='Scope', "invalid_scope")
    require(pool!='failures' or r['outcome']=='Failed', "invalid_failure")
    require(pool!='history' or r['kind']!='Scope', "invalid_event")
    require(r['domain']!='None' or not r['raw'], "invalid_result_domain")
    return r


def decode(path):
    with path.open('rb') as f:
        data=f.read(148049)
    require(len(data)==148048, "Dosya eksik veya biçim boyutunu aşıyor")
    require(words(data,0,1)[0]==MAGIC,"Başlık yayımlanmamış")
    h=words(data,4,61)
    header=identity(h)
    seq,loss,dropped,overwritten,gate=words(data,248,5)
    coverage=dict(loss_flags=loss,dropped=dropped,history_overwritten=overwritten,
                  sequence=seq,failure_publication_in_progress=bool(gate),incomplete=[],unreadable=[])
    report=dict(format=1,dictionary=1,header=header,coverage=coverage,open=[],completed=[],first_errors=[],history=[],retained_returns=[],observed_errors=[])
    ordinal=0
    for pool,(base,count) in SCHEMA['pools'].items():
        for i in range(count):
            ordinal+=1
            off=base+436*i
            writer,pub,salt=words(data,off,3)
            if writer:
                coverage['incomplete'].append([pool,i])
            try:
                require(salt==h[-1]^ordinal,"slot_identity")
                if not pub:
                    continue
                w=words(data,off+12+212*(pub&1),53)
                require(checksum(w[:52],salt)==w[52],"checksum")
                r=record(w,pub,pool,bool(writer))
            except ValueError as exc:
                coverage['unreadable'].append([pool,i,str(exc)])
                continue
            r['pool']=pool
            r['slot']=i
            if r['outcome']=='Failed':
                report['observed_errors'].append(r)
            if pool=='live' and r['outcome']!='Running':
                report['retained_returns'].append(r)
            if pool=='history':
                report['history'].append(r)
            if pool=='failures':
                report['first_errors'].append(r)
            if pool=='live' and r['outcome']=='Running':
                report['open'].append(r)
            if r['outcome']=='Returned' and (pool=='live' or r['kind'] in ('Prepared','Submitted','Completed')):
                report['completed'].append(r)
    report['completed'].sort(key=lambda r:(r['returned'],r['invocation']),reverse=True)
    report['history'].sort(key=lambda r:r['invocation'])
    report['first_errors'].sort(key=lambda r:r['invocation'])
    report['snapshot_consistency']='raw_file_not_global_atomic'
    report['first_error_basis']='first_retained_for_exact_known_fields_only'
    report['source_revision_known']=header['revision']!='unknown'
    report['early_coverage']='unknown'
    report['sdk_internal_cause']='unknown'
    return report


def bridge(path, report):
    result=dict(verified=False, observations=[], partial_lines=0, contradictory=False, truncated=False)
    if not path:
        return result
    h=report['header']
    keys=set()
    for group in ('open','retained_returns','first_errors','history'):
        for r in report[group]:
            c=r['correlation']
            if all(c.get(k) for k in ('session','generation','frame')):
                keys.add((c['session'],c['generation'],c['frame']))
    # Existing split HF2 logs lack same-record host birth/PID. Never inherit an adjacent line's identity.
    limit=8*1024*1024
    by_key={}
    with path.open('rb') as f:
        for line_no in range(1,65537):
            data=f.readline(8193)
            if not data:
                break
            limit-=len(data)
            if limit<0 or len(data)>8192:
                result['truncated']=True
                break
            line=data.decode('utf-8','replace').strip()
            if not re.search(r'(?:^|\s)HF2-IPC\s',line):
                continue
            pairs=re.findall(r'(?:^|\s)([a-zA-Z]+)=([^\s]+)',line)
            fields=dict(pairs)
            if len(fields)!=len(pairs):
                result['contradictory']=True
                continue
            try:
                key=tuple(int(fields[n]) for n in ('session','generation','frame'))
            except (ValueError,KeyError):
                continue
            if key not in keys:
                continue
            if fields.get('hostPid')!=str(h['pid']) or fields.get('hostBirth')!=str(h['birth']):
                result['partial_lines']+=1
                continue
            if 'sourceRevision' in fields and fields['sourceRevision']!=h['revision']:
                result['contradictory']=True
                continue
            facts=[]
            if fields.get('boundary')=='fault' and fields.get('writeAttempted')=='1' and fields.get('localHardExpired')=='1':
                facts.append('local_hard_deadline_observed')
            if fields.get('terminateAttempted')=='1' and fields.get('terminateSucceeded')=='1':
                facts.append('termination_request_accepted')
            if fields.get('peerObserved')=='1' and fields.get('peerWait')=='0' and fields.get('peerExitKnown')=='1':
                facts.append('peer_exit_observed')
            if facts:
                by_key.setdefault(key,set()).update(facts)
                if len(result['observations'])>=256:
                    result['truncated']=True
                    break
                result['observations'].append(dict(line=line_no,session=key[0],generation=key[1],frame=key[2],facts=facts))
        else:
            result['truncated']=bool(f.read(1))
    result['verified']=bool(by_key) and not result['contradictory']
    return result


def summary(report):
    h=report['header']; c=report['coverage']
    lines=[f"{h['build']} | kaynak {h['revision']} | PID {h['pid']} | süreç doğumu {h['birth']}",
           "Dosya okuması işlem genelinde atomik değildir. Başlangıçtan önceki işlemlerin kapsamı bilinmiyor.",
           f"Açık kaydedilmiş çağrı: {len(report['open'])}. Atlanan: {c['dropped']}. Üzerine yazılan geçmiş: {c['history_overwritten']}.",
           f"Eksik güncelleme: {len(c['incomplete'])}. Okunamayan yuva: {len(c['unreadable'])}. Kayıp bayrakları: {c['loss_flags']}.",
           "QPC süreleri çağıran CPU iş parçacığına aittir. İlk fırsat istisnası tek başına süreç çökmesini kanıtlamaz. SDK iç nedeni bilinmiyor."]
    for key,label in [('open','Dönüşü gözlenmedi'),('first_errors','Bu kimlik için saklanan ilk hata'),('completed','Son gözlenen başarılı dönüş veya kilometre taşı')]:
        for r in report[key][:1 if key=='completed' else 64]:
            lines.append(f"{label}: {r['site']} / {r['operation']} | çağrı {r['invocation']} | TID {r['thread']} | "
                         f"{r['domain']} {r['raw']} | kimlik {json.dumps(r['correlation'],ensure_ascii=False)}")
    b=report['bridge']
    lines.append(f"Köprüde tam kimlikle doğrulanan gözlem: {len(b['observations']) if b['verified'] else 0}. Kısmi kimlikli satır: {b['partial_lines']}.")
    if 'unavailable' in b:
        lines.append('Köprü günlüğü okunamadı.')
    for entry in b['observations'] if b['verified'] else []:
        lines.append(f"Köprü satırı {entry['line']}: {', '.join(entry['facts'])}")
    return '\n'.join(lines)+'\n'


def site_rows():
    path=SCHEMA_PATH.parent.parent/'OptiScaler/diagnostics/FaultEvidenceSites.def'
    rows={}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith('//'):
            continue
        m=re.fullmatch(r'\s*FE_SITE\(\s*(0x[0-9a-fA-F]+|[0-9]+)\s*,\s*(\w+)\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\)\s*',line)
        require(m is not None,'Geçersiz site satırı')
        key=str(int(m[1],0))
        require(key not in rows and int(key)>0,'Yinelenen site kimliği')
        rows[key]=list(m.groups()[1:])
    return rows


def write(path,text):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode='w',encoding='utf-8') as f:
        f.write(text)
    os.replace(f.name,path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path,nargs='?')
    parser.add_argument('--bridge-log',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--sync-sites',action='store_true')
    args=parser.parse_args()
    if args.sync_sites:
        new=site_rows()
        require(all(new.get(k)==v for k,v in SCHEMA['sites'].items()),'Yayımlanmış site kimliği değiştirilemez')
        SCHEMA['sites']=new
        write(SCHEMA_PATH,json.dumps(SCHEMA,ensure_ascii=False,indent=2)+'\n')
        return 0
    if not args.capture or not args.out:
        parser.error('CAPTURE ve --out gerekli')
    args.out.mkdir(parents=True,exist_ok=True)
    try:
        report=decode(args.capture)
        try:
            report['bridge']=bridge(args.bridge_log,report)
        except OSError as exc:
            report['bridge']=bridge(None,report)
            report['bridge']['unavailable']=str(exc)
        text=summary(report)
        code=0
    except (OSError,ValueError) as exc:
        text=f'Kanıt okunamadı: {exc}\n'
        report=dict(rejected=True,reason=str(exc),sdk_internal_cause='unknown')
        code=2
    write(args.out/'Rapor.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    write(args.out/'SONUC.txt',text)
    return code


if __name__=='__main__':
    raise SystemExit(main())
