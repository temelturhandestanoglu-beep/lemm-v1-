import copy
import hashlib
import io
import unittest

from transfer import make_manifest, recover, validate_context, git_blob


CONTEXT = dict(repository='temelturhandestanoglu-beep/lemm-v1-',
               ref='refs/heads/work/v236-chunk-probe-20261123',
               revision='1'*40, run_id='123', run_attempt='1', job='chunk-probe')


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.data = bytes(range(256))*2100
        self.manifest, self.parts = make_manifest(self.data, CONTEXT)
        self.sha = hashlib.sha256(self.data).hexdigest()

    def read(self, manifest=None, parts=None, context=None, digest=None):
        sink = io.BytesIO()
        recover(manifest or self.manifest, self.parts if parts is None else parts,
                context or CONTEXT, len(self.data), digest or self.sha, sink)
        return sink.getvalue()

    def test_complete_roundtrip(self):
        self.assertEqual(self.data, self.read())

    def test_git_blob_identity(self):
        self.assertEqual(git_blob(b'hello\n'), 'ce013625030ba8dba906f756967f9e9ca394464a')

    def test_missing_part(self):
        with self.assertRaises(ValueError): self.read(parts=self.parts[:-1])

    def test_extra_part(self):
        with self.assertRaises(ValueError): self.read(parts=self.parts+self.parts[:1])

    def test_reordered_parts(self):
        with self.assertRaises(ValueError): self.read(parts=list(reversed(self.parts)))

    def test_corrupt_part(self):
        parts=self.parts.copy(); parts[0]=b'X'+parts[0][1:]
        with self.assertRaises(ValueError): self.read(parts=parts)

    def test_missing_row(self):
        m=copy.deepcopy(self.manifest); m['parts'].pop()
        with self.assertRaises(ValueError): self.read(manifest=m)

    def test_duplicate_row(self):
        m=copy.deepcopy(self.manifest); m['parts'][1]=m['parts'][0]
        with self.assertRaises(ValueError): self.read(manifest=m)

    def test_offset_changed(self):
        m=copy.deepcopy(self.manifest); m['parts'][1]['offset']+=1
        with self.assertRaises(ValueError): self.read(manifest=m)

    def test_hash_changed(self):
        m=copy.deepcopy(self.manifest); m['parts'][0]['sha256']='0'*64
        with self.assertRaises(ValueError): self.read(manifest=m)

    def test_wrong_whole_digest(self):
        with self.assertRaises(ValueError): self.read(digest='0'*64)

    def test_wrong_run(self):
        c=dict(CONTEXT,run_id='124')
        with self.assertRaises(ValueError): self.read(context=c)

    def test_wrong_revision(self):
        c=dict(CONTEXT,revision='2'*40)
        with self.assertRaises(ValueError): self.read(context=c)

    def test_invalid_context(self):
        for key,value in [('repository','elsewhere/repo'),('ref','refs/heads/main'),
                          ('job','elsewhere'),('revision','bad'),('run_id','0'),
                          ('run_attempt','-1')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                validate_context(dict(CONTEXT,**{key:value}))

    def test_boolean_is_not_size(self):
        m=copy.deepcopy(self.manifest);m['parts'][0]['bytes']=True
        with self.assertRaises(ValueError): self.read(manifest=m)


if __name__=='__main__': unittest.main()
