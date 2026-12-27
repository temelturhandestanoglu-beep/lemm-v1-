"""Accept only the observed, ordered RenoDX startup block. Resume the first Cut capture."""
from pathlib import Path
import os
import re
import sys
import cutrun34 as R
from phaseveilrun import require, verify

PREP = 'ce4ca2636fa43e750506b98f9ffd482121d1fa57465ef91b9ace2e69438588b5'
BIN = '93eca711b3b9c0fe92d2f7a2481812e040b766c5ed86f498cbc8817a54fa93a5'
LOG = '5bb99641b54efece62f3cbe27376aa48b47114563564ea2fcce776f3b724a5b1'
ORIGINAL = R.validate_log
STAGE = (
    'stage: 224x128 (network 224x128), SDR (legacy codec), frame format 37',
    'stage: the frame copied in, the answer copied out',
    'stage: Detail stability reads the motion vectors in place',
    None,
    'stage: Interleaved depth preference on (depth mode 1)',
    "stage: Interleaved reads the game's depth (VkFormat 100, 224x128, layout 1 -> 1)",
    'stage: Fast 2 display rule: Sade',
)
TIME = r'fast first use 224x128: pipelines [0-9]+\.[0-9]{3} ms, images\+barriers [0-9]+\.[0-9]{3} ms \(CPU\)'


def full_log(log, device, names):
    lines = log.splitlines()
    arms = len(R.B.ARMS)
    require(len(lines) == 3+len(names)*(arms+len(STAGE)), 'log size')
    protocol = lines[:2]
    i = 2
    for name in names:
        for expected in STAGE:
            pattern = re.escape('[nr] RenoDX ')+(TIME if expected is None else re.escape(expected))
            require(re.fullmatch(pattern,lines[i]),f'{name} startup line {i+1}')
            i += 1
        protocol.extend(lines[i:i+arms])
        i += arms
    protocol.append(lines[i])
    ORIGINAL('\n'.join(protocol),device,names)


def first(root):
    verify(root/'base.bin', BIN)
    verify(root/'base.txt', LOG)


def resume(root):
    cfg = R.inspect(root,PREP)
    require([m['name'] for m in cfg['methods']]==['V3','pinion','heddle','pawl'],'ordered methods')
    first(root)
    result = {'base':R.files(root,'base',cfg)}
    for k in ('alt.bin','alt.txt','record.json'):
        require(not os.path.lexists(root/k),'existing output '+k)
    folders = [root/'methods'/m['name'] for m in cfg['methods']]
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NR_IL_','NR_RDX_','NR_RENODX_')) and k!='SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1',LP_NUM_THREADS='1')
    print('base',result['base']['trace'],flush=True)
    log = R.R.invoke(root/'surface',root/'alt.spv',root/'inputs.bin',root/'alt.bin',*folders,env=env)
    with (root/'alt.txt').open('x') as out:
        out.write(log)
    result['alt'] = R.files(root,'alt',cfg)
    require(R.inspect(root,PREP)==cfg,'capture changed')
    first(root)
    print(R.write(root/'record.json',dict(**cfg,prepared_sha256=PREP,files=result)))


def main():
    import cutscore34 as S
    verify(R.D/'cutrun34.py','3940797c0ebca36225024068bf833a286c75114c55022a682209026a273cc8ce')
    verify(R.D/'cutscore34.py','95e9f7022f41964d652fc1134699c073aceb3a1ea4ce5a6d9d406f3ca11afd8b')
    cmd = sys.argv.pop(1)
    root = Path(sys.argv[1]).resolve()
    first(root)
    R.validate_log = full_log
    try:
        if cmd == 'resume' and len(sys.argv)==2:
            resume(root)
        elif cmd == 'verify' and len(sys.argv)==3:
            require(R.verify_capture(root,PREP)==sys.argv[2],'wrong record')
            print(sys.argv[2])
        elif cmd == 'score':
            S.main()
        else:
            raise ValueError('resume ROOT | verify ROOT RECORD | score ROOT [cutscore34 options]')
    finally:
        R.validate_log = ORIGINAL


if __name__=='__main__':
    main()
