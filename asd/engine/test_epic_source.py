"""Process-boundary tests with inert files. Neither an engine nor a GPU is used."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
import epic_source as ep
from test_ue_inputs import compute
from test_ue_order import capture
from u_fixture import table


def bundle(token,platform=49):
    data=bytearray(capture([(302,1,5,8,4,token),(107,0,8,11,3,23)]))
    pack_into('<B',data,16,platform)
    return bytes(data)


def key(n):
    return pack('<I',n)+bytes(16)


SHADER=table([(key(23),5,compute()),(key(4),0,b'vs'),(key(6),0,b'vs-b'),
              (b'P'*20,3,b'ps')])
REC=bundle(4)
STABLE=bundle(6)



class EpicSource(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory())).resolve()
        self.game=self.root/'Game'
        self.work=self.root/'Private lab'
        self.work.mkdir()
        self.exe=self.asset(self.game/'Sample-Win64-Shipping.exe',b'inert game')
        self.tool=self.asset(self.root/'Engine'/'Binaries'/'Win64'/'ASDTool.exe',b'inert builder')
        self.identity=ep.Identity(sha256(b'approved revision').digest(),'Sample',
                                  self.exe.path.name,'5.8','PCD3D_SM6')
        self.shader=self.asset(self.game/'ShaderArchive-Sample-PCD3D_SM6.ushaderbytecode',SHADER)
        self.rec=self.asset(self.game/'Records'/'Sample_PCD3D_SM6.rec.upipelinecache',REC)
        self.stable=self.asset(self.game/'Cooked'/'Sample_PCD3D_SM6.stable.upipelinecache',STABLE)
        self.profile=ep.Profile(self.identity,self.exe,self.tool,(self.shader,),(self.rec,self.stable))

    def asset(self,path,data):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        return ep.Pin(path,sha256(data).digest())

    def trial(self,profile=None,runner=None,identity=None,**options):
        if profile is None:
            profile=self.profile
        if identity is None:
            identity=self.identity
        try:
            return ep.generate(profile,identity,self.work,run=runner,**options)
        finally:
            self.assertEqual(list(self.work.iterdir()),[])

    def test_merge_only_pinned_files_in_private_scratch(self):
        self.asset(self.game/'Records'/'Other_PCD3D_SM6.rec.upipelinecache',b'foreign')
        duplicate=self.asset(self.game/'Mirror'/self.rec.path.name,REC)
        profile=replace(self.profile,caches=(self.rec,self.stable,duplicate))
        def generate(argv,**kwargs):
            self.assertEqual(argv[0:2],[str(self.tool.path),'generatesodb'])
            self.assertEqual(kwargs['cwd'].parent,self.work)
            self.assertFalse(kwargs['shell'])
            self.assertGreater(kwargs['timeout'],0)
            paths={arg.split('=')[0]:Path(arg.split('=',1)[1]) for arg in argv[2:] if 'Dir=' in arg}
            for entry in paths.values():
                self.assertEqual(entry.parent,kwargs['cwd'])
            self.assertEqual({p.name:p.read_bytes() for p in paths['-BundleDir'].iterdir()},
                             {self.rec.path.name:REC,self.stable.path.name:STABLE})
            self.assertEqual([p.read_bytes() for p in paths['-ShaderCodeDir'].iterdir()],[SHADER])
            self.assertEqual(set(argv[2:])-{k+'='+str(v) for k,v in paths.items()},
                             {'-Name=Sample','-ExeFilename='+self.exe.path.name,
                              '-Engine=UnrealEngine5.8','-OneThread','-AllCompute'})
            (paths['-OutputDir']/'default.sodb').write_bytes(b'opaque')
            return subprocess.CompletedProcess(argv,0)
        candidate=self.trial(profile,generate)
        self.assertEqual(candidate.data,b'opaque')
        self.assertEqual(candidate.identity,self.identity)
        self.assertFalse(candidate.verified)
        self.assertEqual(candidate.bundles,2)

    def test_alternative_sources(self):
        for compute in (False,True):
            profile=replace(self.profile,caches=() if compute else (self.rec,))
            def generate(argv,**kwargs):
                self.assertNotIn('-OneThread',argv)
                self.assertEqual('-AllCompute' in argv,compute)
                self.assertEqual(any(arg.startswith('-BundleDir=') for arg in argv),not compute)
                directory=Path(next(s.split('=',1)[1] for s in argv if s.startswith('-OutputDir=')))
                (directory/'default.sodb').write_bytes(b'candidate')
                return subprocess.CompletedProcess(argv,0)
            self.assertIsNotNone(self.trial(profile,generate,one_thread=False,all_compute=compute))

    def test_unknown_or_foreign_identity_and_build(self):
        run=Mock()
        for bad in (dict(engine='5.3'),dict(engine='5.8.1'),dict(engine='5.8 -Clean'),
                    dict(platform='PCD3D_SM5'),dict(build=bytes(32)),dict(app=''),
                    dict(exe='Else.exe'),dict(app='Sample -Clean')):
            wrong=replace(self.identity,**bad)
            self.assertIsNone(self.trial(replace(self.profile,identity=wrong),run,wrong))
        self.assertIsNone(self.trial(runner=run,identity=replace(self.identity,build=b'x'*32)))
        self.assertIsNone(ep.generate(None,None,self.work,run=run))
        run.assert_not_called()

    def test_unknown_files_or_wrong_digests(self):
        run=Mock()
        for pin in (self.exe,self.shader,self.rec,self.stable,self.tool):
            data=pin.path.read_bytes()
            pin.path.write_bytes(data[::-1])
            self.assertIsNone(self.trial(runner=run))
            pin.path.unlink()
            self.assertIsNone(self.trial(runner=run))
            pin.path.write_bytes(data)
        collision=self.asset(self.game/'Other'/self.rec.path.name.upper(),b'new')
        sm5=self.asset(self.game/'ShaderArchive-Sample-PCD3D_SM5.ushaderbytecode',b'old')
        unknown=self.asset(self.game/'Sample_PCD3D_SM6.upipelinecache',b'unknown')
        for bad in (dict(archives=()),dict(archives=(sm5,)),dict(caches=(unknown,)),
                    dict(caches=(self.rec,collision)),dict(tool=self.exe)):
            self.assertIsNone(self.trial(replace(self.profile,**bad),run))
        self.assertIsNone(self.trial(replace(self.profile,caches=()),run,all_compute=False))
        run.assert_not_called()

    def test_partial_outputs_and_failed_processes(self):
        for mode in ('empty','missing','sidecar','exit','timeout','extra','changed'):
            def generate(argv,**kwargs):
                if mode=='timeout':
                    raise subprocess.TimeoutExpired(argv,1)
                out=Path(next(s.split('=',1)[1] for s in argv if s.startswith('-OutputDir=')))
                if mode!='missing':
                    (out/'default.sodb').write_bytes(b'' if mode=='empty' else b'candidate')
                if mode in ('sidecar','extra'):
                    (out/('default.sodb-wal' if mode=='sidecar' else 'other.sodb')).touch()
                if mode=='changed':
                    self.rec.path.write_bytes(b'mutated')
                return subprocess.CompletedProcess(argv,int(mode=='exit'))
            with self.subTest(mode=mode):
                self.assertIsNone(self.trial(runner=generate))

    def test_format_and_references_checked_even_after_hash_match(self):
        run=Mock()
        for blob in (bundle(4,0),bundle(7),bundle(23),REC[:-4]):
            bad=self.asset(self.game/'Negative'/self.rec.path.name,blob)
            self.assertIsNone(self.trial(replace(self.profile,caches=(bad,)),run))
        for blob in (SHADER[:-1],bytes(52),table([(key(4),0,b'vs')])):
            bad=self.asset(self.game/'Negative'/self.shader.path.name,blob)
            self.assertIsNone(self.trial(replace(self.profile,archives=(bad,)),run))
        duplicate=self.asset(self.game/'Mirror'/self.rec.path.name,REC)
        duplicate.path.write_bytes(b'!'*len(REC))
        self.assertIsNone(self.trial(replace(self.profile,caches=(self.rec,duplicate)),run))
        run.assert_not_called()

    def test_distinct_sources_cannot_rebind_a_shader_id(self):
        extra=self.game/'ShaderArchive-Global-PCD3D_SM6.ushaderbytecode'
        pin=self.asset(extra,table([(key(23),5,compute(root=True))]))
        run=Mock()
        self.assertIsNone(self.trial(replace(self.profile,archives=(self.shader,pin)),run))
        run.assert_not_called()

    def test_linked_input_rejected(self):
        link=self.game/'Links'/self.shader.path.name
        link.parent.mkdir()
        try:
            link.hardlink_to(self.shader.path)
        except OSError:
            self.skipTest('hardlinks unavailable')
        run=Mock()
        self.assertIsNone(self.trial(runner=run))
        run.assert_not_called()
