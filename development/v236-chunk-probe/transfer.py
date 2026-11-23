"""Context-bound private Git transfer of fixed public probe bytes."""
from __future__ import annotations
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

REPOSITORY = 'temelturhandestanoglu-beep/lemm-v1-'
REF = 'refs/heads/work/v236-chunk-probe-20261123'
JOB = 'chunk-probe'
CHUNK_BYTES = 192*1024
MAX_BYTES = 64*1024*1024
SEED = 'Lemmylevni-2.3.6-log-probe-2026-11-23:v1'
PROBE_BYTES = 7026992
PROBE_SHA = '57ff94c66c280362017c9be8ce83b2d5c1f201fabcf39a0c6932a614f9f8d567'


def require(condition, message):
    if not condition: raise ValueError(message)


def git_blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()


def sha(data): return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True)


def validate_context(context):
    require(type(context) is dict and set(context)=={
        'repository','ref','revision','run_id','run_attempt','job'} and
        all(type(v) is str for v in context.values()),'Context fields differ')
    require(context['repository']==REPOSITORY and context['ref']==REF and
            context['job']==JOB,'Workflow scope differs')
    require(re.fullmatch('[0-9a-f]{40}',context['revision']) and
            re.fullmatch('[1-9][0-9]{0,19}',context['run_id']) and
            re.fullmatch('[1-9][0-9]{0,19}',context['run_attempt']),
            'Invalid revision or run identity')


def make_manifest(data, context):
    validate_context(context)
    require(type(data) is bytes and 0<len(data)<=MAX_BYTES,'Payload size limit')
    parts=[data[i:i+CHUNK_BYTES] for i in range(0,len(data),CHUNK_BYTES)]
    rows=[dict(path=f'payload/{i:04d}.bin',offset=i*CHUNK_BYTES,bytes=len(p),
               sha256=sha(p),git_blob=git_blob(p)) for i,p in enumerate(parts)]
    return dict(schema=1,context=dict(context),bytes=len(data),sha256=sha(data),
                chunk_bytes=CHUNK_BYTES,parts=rows),parts


def recover(manifest, parts, context, expected_bytes, expected_sha, sink):
    validate_context(context)
    require(type(manifest) is dict and set(manifest)=={
        'schema','context','bytes','sha256','chunk_bytes','parts'},'Manifest fields differ')
    require(type(manifest['schema']) is int and manifest['schema']==1 and
            canonical(manifest['context'])==canonical(context),'Manifest origin differs')
    require(type(expected_bytes) is int and 0<expected_bytes<=MAX_BYTES and
            type(expected_sha) is str and re.fullmatch('[0-9a-f]{64}',expected_sha),
            'Invalid independent expectation')
    require(type(manifest['bytes']) is int and manifest['bytes']==expected_bytes and
            manifest['sha256']==expected_sha and type(manifest['chunk_bytes']) is int and
            manifest['chunk_bytes']==CHUNK_BYTES,'Payload identity differs')
    count=(expected_bytes+CHUNK_BYTES-1)//CHUNK_BYTES
    require(type(manifest['parts']) is list and len(manifest['parts'])==count and
            type(parts) is list and len(parts)==count,'Part count differs')
    digest=hashlib.sha256();offset=0
    for i,(row,part) in enumerate(zip(manifest['parts'],parts)):
        require(type(row) is dict and set(row)=={
            'path','offset','bytes','sha256','git_blob'},'Part row fields differ')
        size=min(CHUNK_BYTES,expected_bytes-offset)
        require(row['path']==f'payload/{i:04d}.bin' and type(row['offset']) is int and
                row['offset']==offset and type(row['bytes']) is int and row['bytes']==size,
                'Part position or size differs')
        require(type(part) is bytes and len(part)==size and sha(part)==row['sha256'] and
                git_blob(part)==row['git_blob'],'Part content differs')
        digest.update(part);offset+=len(part)
    require(offset==expected_bytes and digest.hexdigest()==expected_sha,'Whole digest differs')
    # No output before every fragment and the complete digest have passed.
    for part in parts: sink.write(part)
    return dict(passed=True,bytes=offset,sha256=digest.hexdigest(),parts=count)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError('Unexpected GitHub API redirect')


def publish(data, context):
    manifest,parts=make_manifest(data,context)
    token=os.environ.get('GITHUB_TOKEN','')
    require(bool(token),'Missing scoped GitHub token')
    opener=urllib.request.build_opener(NoRedirect())

    def post(endpoint,body):
        require(endpoint in {'git/blobs','git/trees','git/commits','git/refs'},
                'Unexpected API mutation')
        request=urllib.request.Request('https://api.github.com/repos/'+REPOSITORY+'/'+endpoint,
            data=canonical(body).encode(),method='POST',headers={
                'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
                'Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28',
                'User-Agent':'Lemmylevni-reviewed-transfer-probe'})
        try:
            with opener.open(request,timeout=60) as response:
                raw=response.read(1024*1024+1)
                require(len(raw)<=1024*1024,'Oversized API response')
                return json.loads(raw)
        except urllib.error.HTTPError as error:
            # Never print request headers, the token or arbitrary response bodies.
            raise ValueError('GitHub API request failed with HTTP '+str(error.code)) from None

    entries=[]
    for row,part in zip(manifest['parts'],parts):
        result=post('git/blobs',dict(encoding='base64',content=base64.b64encode(part).decode()))
        require(result.get('sha')==row['git_blob'],'Remote fragment Git identity differs')
        entries.append(dict(path=row['path'],mode='100644',type='blob',sha=result['sha']))
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    result=post('git/blobs',dict(encoding='base64',content=base64.b64encode(raw).decode()))
    require(result.get('sha')==git_blob(raw),'Remote manifest Git identity differs')
    entries.append(dict(path='manifest.json',mode='100644',type='blob',sha=result['sha']))
    tree=post('git/trees',dict(tree=entries))
    require(re.fullmatch('[0-9a-f]{40}',tree.get('sha','')),'Invalid output tree identity')
    commit=post('git/commits',dict(message='Store public transfer probe '+context['run_id'],
        tree=tree['sha'],parents=[context['revision']]))
    require(re.fullmatch('[0-9a-f]{40}',commit.get('sha','')),'Invalid output commit identity')
    output_ref='refs/heads/build/v236-public-probe-'+context['run_id']+'-'+context['run_attempt']
    published=post('git/refs',dict(ref=output_ref,sha=commit['sha']))
    require(published.get('ref')==output_ref and
            published.get('object',{}).get('sha')==commit['sha'],'Output ref identity differs')
    return dict(passed=True,context=context,output_ref=output_ref,output_commit=commit['sha'],
                output_tree=tree['sha'],manifest_sha256=sha(raw),bytes=len(data),sha256=sha(data),
                fragments=len(parts),public_probe=True,product_binary=False)


def main():
    names=dict(repository='GITHUB_REPOSITORY',ref='GITHUB_REF',revision='GITHUB_SHA',
               run_id='GITHUB_RUN_ID',run_attempt='GITHUB_RUN_ATTEMPT',job='GITHUB_JOB')
    context={k:os.environ.get(v,'') for k,v in names.items()}
    validate_context(context)
    prefix=SEED.encode()+b'\0'
    data=b''.join(hashlib.sha256(prefix+i.to_bytes(8,'big')).digest()
                  for i in range((PROBE_BYTES+31)//32))[:PROBE_BYTES]
    require(len(data)==PROBE_BYTES and sha(data)==PROBE_SHA,'Public probe identity differs')
    print(json.dumps(publish(data,context),sort_keys=True))


if __name__=='__main__':
    try: main()
    except (OSError,ValueError) as error:
        print('Transfer probe failed: '+str(error),file=sys.stderr);sys.exit(1)
