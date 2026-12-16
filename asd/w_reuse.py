"""W1. Validate a known synthetic build before accepting a local compiler result.

No driver discovery, registration, writes to input, or cache deletion. The
active revision, device tuple and ownership are independent lab controls.
Receipts stay in trusted memory. Do not accept one from the input directory.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from experiment import TARGETS
from u_library import digest
from v_consumer import GUID
from v_source import need, Blocked, Release, Source, select
from w_baseline import pinned, witness, PINS, TAGS

FIXED = ('d-a-24','d-a-32')
MARK = b'W synthetic D version shared by both depth policies'
CATALOG = json.loads(Path(__file__).with_name('w_lock.json').read_text(encoding='utf-8'))


def lab_build(sha):
    # Only the CI harness supplies its executable, never a candidate directory.
    found = [(version, build) for version, build in CATALOG['builds'].items()
             if sha == build['exe']]
    need(len(found) == 1, 'unrecognized-lab-exe')
    return found[0]


@dataclass(frozen=True)
class Device:
    target: str
    family: str
    abi: str
    compiler: str
    plugin: str
    sdk_tool: str
    driver: str


@dataclass(frozen=True)
class Binding:
    application: str
    exe: str
    profile: str
    source: str
    graphics: int
    compute: int
    device: Device


@dataclass(frozen=True)
class Receipt:
    scope: Binding
    sha256: bytes


def release(tag):
    exe = bytes.fromhex(CATALOG['exe'])
    if tag in TAGS:
        profile = pinned(tag)
        return Release(exe,digest(profile.build),(),profile)
    need(tag in FIXED, 'unsupported-profile')
    h = bytes.fromhex(CATALOG['fixed'][tag])
    return Release(exe,digest(MARK),(Source(h,32,0),),None)


def identify(root, current, owner):
    # Match all known revisions independently of the external expectation.
    # Stale data plus its own formerly correct receipt must also fail.
    need(owner=='clear','ownership')
    need(current in (*TAGS,*FIXED),'unknown-revision')
    matches = []
    for tag in (*TAGS,*FIXED):
        try:
            candidate = select(root,release(tag),owner)
        except Blocked:
            continue
        n = (candidate.graphics,candidate.compute)
        if n == ((64,16) if tag in TAGS else (32,0)):
            matches.append((tag,n))
    need(len(matches)==1,'no-unique-source')
    tag,n = matches[0]
    need(tag==current,'stale-revision')
    return tag,n


def bind(root, current, owner, device):
    tag,(g,c) = identify(root,current,owner)
    need(device.target in TARGETS and device.driver in ('lab-driver-A','lab-driver-B'),'unknown-device')
    version,family,abi = TARGETS[device.target]
    need((device.compiler,device.family,device.abi)==(version,family,abi),'compiler-target')
    need(device.plugin==CATALOG['plugins'][version] and device.sdk_tool==CATALOG['soc'],'tool')
    approved = PINS[tag]['sodb'] if tag in TAGS else CATALOG['fixed'][tag]
    return Binding(GUID,CATALOG['exe'],tag,approved,g,c,device)


def validate(scope, data):
    # Only previously vetted synthetic compiler output. A fresh database
    # copy cannot inherit a journal from the original path.
    need(0<len(data)<=16*1024*1024,'size')
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        path = Path(tmp)/'check.psdb'
        path.write_bytes(data)
        seen = witness(path,scope.device.target,scope.graphics+scope.compute)
    previous = CATALOG['proofs'][scope.profile][scope.device.target]
    need(seen['payload']==previous['payload'],'compiled-values')
    need(seen['groups']==previous['groups'],'group-links')


def certify(scope, source, data):
    # Only the harness that compiled this source may issue a receipt.
    need(digest(source).hex()==scope.source,'source-content')
    validate(scope,data)
    return Receipt(scope,digest(data))


def reuse(scope, receipt, data):
    need(isinstance(receipt,Receipt),'no-receipt')
    need(receipt.scope==scope,'binding')
    need(receipt.sha256==digest(data),'changed-output')
    validate(scope,data)
    return True
