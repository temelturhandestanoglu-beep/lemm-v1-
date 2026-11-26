#!/usr/bin/env python3
"""Validate one PresentMon capture and summarize each swapchain separately.

Schema intentionally uses PresentMon --v1_metrics --qpc_time for an absolute
Present timestamp. CSV evidence does not prove image quality or generated FPS.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, json, math
from pathlib import Path


def require(condition, message):
    if not condition: raise ValueError(message)


def recorded_file(root, record):
    name=record['file']; path=root/name
    require(Path(name).name==name and path.is_file() and not path.is_symlink(), 'Geçersiz kanıt dosyası: '+str(name))
    require(path.stat().st_size==record['bytes'], 'Dosya boyutu değişmiş: '+name)
    with path.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
    require(digest==record['sha256'], 'SHA-256 eşleşmiyor: '+name)
    return path


def number(value, label):
    result=float(value)
    require(math.isfinite(result) and result>=0, 'Geçersiz süre: '+label)
    return result


def distribution(values):
    if not values:return None
    ordered=sorted(values)
    def percentile(p):return ordered[max(0,math.ceil(p*len(ordered))-1)]
    return {'samples':len(ordered),'p50':percentile(.5),'p95':percentile(.95),
            'p99':percentile(.99),'max':ordered[-1],'mean':sum(ordered)/len(ordered),
            'over_100_ms':sum(v>100 for v in ordered),'over_250_ms':sum(v>250 for v in ordered)}


def analyze(root, min_samples):
    meta=json.loads((root/'capture.json').read_text(encoding='utf-8-sig'))
    require(meta.get('schema')==1 and meta.get('capture_completed') is True, 'Yakalama tamamlanmamış.')
    require(meta.get('os')=='Windows' and meta.get('presentmon_exit_code')==0 and meta.get('timed_out') is False,
            'PresentMon oturumu başarısız veya eksik.')
    frequency=int(meta['qpc_frequency']); start=int(meta['qpc_start']); end=int(meta['qpc_end']); target=int(meta['process_id'])
    require(frequency>0 and 0<=start<end and target>0,'Oturum kimliği veya zaman sınırı geçersiz.')
    path=recorded_file(root,meta['csv']);require(path.stat().st_size<=2*1024**3,'CSV sınırı 2 GiB.')
    groups={};total=0
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        headers={name.lower():name for name in reader.fieldnames or []}
        required=('processid','swapchainaddress','qpctime','dropped','msbetweenpresents','msbetweendisplaychange','msinpresentapi')
        require(all(name in headers for name in required),'PresentMon v1 QPC/display sütunları eksik.')
        require(len(headers)==len(reader.fieldnames),'Yinelenmiş CSV sütunu.')
        for row in reader:
            require(None not in row,'Bozuk CSV satırı.')
            data={name:row[headers[name]] for name in required}
            require(int(data['processid'])==target,'CSV farklı süreç içeriyor.')
            stamp=int(data['qpctime']);require(start<=stamp<=end,'Yakalama dışından QPC; eski veri kabul edilmedi.')
            chain=data['swapchainaddress'];require(chain and chain.strip() not in ('0','0x0'),'Swapchain kimliği eksik.')
            dropped=int(data['dropped']);require(dropped in (0,1),'Dropped alanı 0 veya 1 olmalı.')
            group=groups.setdefault(chain,{'samples':0,'dropped':0,'first':stamp,'last':None,'present':[],'display':[],'api':[]})
            require(group['last'] is None or stamp>group['last'],'Aynı swapchain için QPC tekrarı/geriye gidiş.')
            group['last']=stamp;group['samples']+=1;group['dropped']+=dropped
            for field,key in [('msbetweenpresents','present'),('msinpresentapi','api'),('msbetweendisplaychange','display')]:
                value=number(data[field],field)
                if key!='display' or (not dropped and value>0):group[key].append(value)
            total+=1;require(total<=2_000_000,'CSV örnek sınırı aşıldı.')
    require(total>=min_samples,'Yeterli kare örneği yok.')
    require(any(g['display'] for g in groups.values()),'Görüntüleme aralığı ölçülememiş.')
    chains=[]
    for identity,g in sorted(groups.items()):
        chains.append({'identity':identity,'samples':g['samples'],'dropped':g['dropped'],
          'observed_seconds':(g['last']-g['first'])/frequency,'present_interval_ms':distribution(g['present']),
          'display_interval_ms':distribution(g['display']),'present_api_ms':distribution(g['api'])})
    markers={'device_removed':0,'dred':0,'ack_timeout':0,'daniel_failure':0,'exact_frame_rejection':0}
    log_scope=[];log_data_collected=False
    log_errors=meta.get('log_errors',[])
    require(isinstance(log_errors,list) and all(isinstance(error,str) for error in log_errors),'Günlük hata kaydı geçersiz.')
    for record in meta.get('logs',[]):
        log=recorded_file(root,record)
        require(log.stat().st_size<=16*1024**2,'Günlük kesiti 16 MiB sınırını aşıyor.')
        for line in log.read_text(encoding='utf-8',errors='replace').splitlines():
            lower=line.lower()
            log_data_collected=log_data_collected or bool(line.strip())
            markers['device_removed']+=int(any(x in lower for x in ('dxgi_error_device_hung','dxgi_error_device_reset','dxgi_error_device_removed')))
            markers['dred']+=int('dred ' in lower)
            markers['ack_timeout']+=int('ack' in lower and ('timeout' in lower or 'timed out' in lower))
            markers['daniel_failure']+=int('daniel' in lower and any(x in lower for x in ('exception','discard','kayıt hatası')))
            markers['exact_frame_rejection']+=int('sl2 xefg gerçek kare:' in lower)
        log_scope.append({'file':record['file'],'truncated':record.get('truncated',False),'rotated':record.get('rotated',False)})
    incomplete_logs=bool(log_errors) or any(log['truncated'] or log['rotated'] for log in log_scope)
    log_status='incomplete' if incomplete_logs else ('complete' if log_data_collected else 'not-collected')
    return {'schema':1,'evidence_valid':True,'product_stability_verified':False,'physical_gpu_identity_verified':False,
      'process_id':target,'total_samples':total,'swapchains':chains,'internal_log_markers':markers,'log_scope':log_scope,
      'log_errors':log_errors,'internal_log_status':log_status,'internal_logs_complete':log_status=='complete',
      'scope':'PresentMon zamanlama verisi; marker sayıları günlük satırlarıdır, kare veya kesin kök neden sayısı değildir.',
      'remaining_acceptance':['Görüntü kalitesi ve gerçek üretilmiş kare oranı','Hedef GPU ve sürücü kimliğinin bağımsız doğrulanması',
                              'Yeniden boyutlandırma, menü ve uzun oturum matrisi','ETW olay kaybı ve fiziksel scanout doğrulaması']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--min-samples',type=int,default=300)
    a=p.parse_args();root=a.capture.resolve();require(root.is_dir(),'Yakalama dizini yok.');require(a.min_samples>=2,'En az iki örnek gerekir.')
    try:report=analyze(root,a.min_samples)
    except (ValueError,KeyError,TypeError,OSError,csv.Error) as error:
        report={'schema':1,'evidence_valid':False,'product_stability_verified':False,'error':str(error)}
    (root/'analysis.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False));return 0 if report['evidence_valid'] else 1
if __name__=='__main__':raise SystemExit(main())
