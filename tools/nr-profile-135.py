#!/usr/bin/env python3
"""Summarize bounded NR-TIMING-135 evidence; never converts sampled logs to FPS/GPU time."""
import argparse,json,math,re
from pathlib import Path
MAX_TAIL=16*1024*1024
FIELDS=('intervalP50Ms','intervalP95Ms','intervalMaxMs','cpuMaxUs','waitMaxUs','guideMaxUs','recordMaxUs','submitMaxUs')
def summarize(text):
 rows=[];maxima={};last_dropped=None;contexts=set();providers={}
 for line in text.splitlines():
  if 'NR-TIMING-135 ' not in line:continue
  row=dict(re.findall(r'([A-Za-z][A-Za-z0-9]*)=([^\s]+)',line));rows.append(row)
  if 'ctx' in row:contexts.add(row['ctx'])
  group=providers.setdefault(row.get('provider','unknown'),{'records':0,'cut_deadline_records':0})
  group['records']+=1;group['cut_deadline_records']+=row.get('cutDeadline') in ('1','true')
  for name in ('waitMaxUs','intervalP95Ms'):
   try:value=float(row[name])
   except (KeyError,ValueError):continue
   if math.isfinite(value) and 0<=value<=1e15:group[name]=max(value,group.get(name,value))
  for name in FIELDS:
   try:value=float(row[name])
   except (KeyError,ValueError):continue
   if math.isfinite(value) and 0<=value<=1e15:maxima[name]=max(value,maxima.get(name,value))
  try:
   dropped=int(row['logDropped'])
   if dropped>=0:last_dropped=dropped
  except (KeyError,ValueError):pass
 return dict(records=len(rows),contexts=sorted(contexts),max_reported=maxima,log_dropped_last=last_dropped,by_provider=providers,
  gpu_verified=False,scope='CPU and NR-call rolling-window evidence, not game-wide FPS or completed-result age',
  caveat='Max of reported window percentiles is NOT a whole-run percentile. Compare identical game/model/settings/scenes.')
def read_tail(path):
 with path.open('rb') as f:
  f.seek(0,2);size=f.tell();f.seek(max(0,size-MAX_TAIL));data=f.read(MAX_TAIL)
 if size>MAX_TAIL:data=data.partition(b'\n')[2]
 result=summarize(data.decode('utf-8',errors='replace'));result['tail_truncated']=size>MAX_TAIL;return result
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('logs',type=Path,nargs='+');p.add_argument('--out',type=Path)
 a=p.parse_args();result={str(path):read_tail(path) for path in a.logs};text=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
 if a.out:a.out.write_text(text,encoding='utf-8')
 else:print(text,end='')
if __name__=='__main__':main()
