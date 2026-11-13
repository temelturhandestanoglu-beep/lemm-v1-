#!/usr/bin/env python3
"""Check the native build boundary and execute metadata generation when available."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

SOURCE = Path(__file__).resolve().parents[3]
SCRIPT = SOURCE/'tools/write-build-metadata.ps1'
PWSH = shutil.which('pwsh') or shutil.which('powershell')
REVISION = '1234567890abcdef1234567890abcdef12345678'


class NativeBuildBoundary(unittest.TestCase):
    def test_release_configs_invoke_shared_metadata_writer(self):
        ns = {'v': 'http://schemas.microsoft.com/developer/msbuild/2003'}
        project = ET.parse(SOURCE/'OptiScaler/OptiScaler.vcxproj').getroot()
        for config in ['Release', 'ReleaseDebug']:
            with self.subTest(config=config):
                group = next(x for x in project.findall('v:ItemDefinitionGroup', ns)
                             if x.attrib.get('Condition') == "'$(Configuration)|$(Platform)'=='"+config+"|x64'")
                command = group.find('v:PreBuildEvent/v:Command', ns).text
                self.assertIn('-File "$(ProjectDir)..\\tools\\write-build-metadata.ps1"', command)
                self.assertIn('-RepositoryDirectory "$(ProjectDir).."', command)
                self.assertIn('-OutputDirectory "$(ProjectDir)."', command)
        self.assertTrue(SCRIPT.is_file())


@unittest.skipUnless(PWSH, 'PowerShell unavailable; native metadata behavior was not executed')
class MetadataBehavior(unittest.TestCase):
    def invoke(self, root, output):
        return subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File', str(SCRIPT),
            '-RepositoryDirectory', str(root), '-OutputDirectory', str(output)], capture_output=True, text=True)

    def test_gitless_archive_uses_full_marker_without_git_in_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)/"kaynak [çığ] '"; root.mkdir()
            (root/'SOURCE_REVISION.txt').write_text(REVISION+'\n')
            output = root/'objects'; env = dict(os.environ, PATH=str(root/'empty-path'))
            run = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File', str(SCRIPT),
                '-RepositoryDirectory', str(root), '-OutputDirectory', str(output)], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout+run.stderr)
            self.assertEqual((output/'resource_build_commit.h').read_text(), '#define VER_BUILD_COMMIT "1234567890ab"\n')
            self.assertRegex((output/'resource_build_date.h').read_text(), r'^#define VER_BUILD_DATE "\d{8}_\d{6}"\n$')

    def test_invalid_archive_marker_has_no_output_writes(self):
        for value in ['', 'short', 'g'*40, 'a'*41]:
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                root = Path(directory); output = root/'objects'
                (root/'SOURCE_REVISION.txt').write_text(value)
                run = self.invoke(root, output)
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(output.exists())

    def test_missing_archive_marker_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); run = self.invoke(root, root/'objects')
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse((root/'objects').exists())

    def test_invalid_marker_preserves_existing_headers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); output = root/'objects'; output.mkdir()
            (root/'SOURCE_REVISION.txt').write_text('invalid')
            prior = {'resource_build_commit.h': b'prior commit\r\n', 'resource_build_date.h': b'prior date\r\n'}
            for name, data in prior.items():
                (output/name).write_bytes(data)
            run = self.invoke(root, output)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, prior)

    @unittest.skipUnless(shutil.which('git'), 'Git needed only to construct unrelated-parent fixture')
    def test_archive_does_not_inherit_unrelated_parent_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory); subprocess.run(['git', 'init', '-q', str(parent)], check=True)
            subprocess.run(['git', '-C', str(parent), '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid',
                            'commit', '-q', '--allow-empty', '-m', 'fixture'], check=True)
            root = parent/'archive'; root.mkdir(); (root/'SOURCE_REVISION.txt').write_text(REVISION)
            run = self.invoke(root, root/'objects')
            self.assertEqual(run.returncode, 0, run.stdout+run.stderr)
            self.assertIn('"1234567890ab"', (root/'objects/resource_build_commit.h').read_text())

    @unittest.skipUnless(shutil.which('git'), 'Git needed for worktree identity fixture')
    def test_own_repository_uses_git_revision_instead_of_stale_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); subprocess.run(['git', 'init', '-q', str(root)], check=True)
            subprocess.run(['git', '-C', str(root), '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid',
                            'commit', '-q', '--allow-empty', '-m', 'fixture'], check=True)
            revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
            (root/'SOURCE_REVISION.txt').write_text(REVISION)
            run = self.invoke(root, root/'objects')
            self.assertEqual(run.returncode, 0, run.stdout+run.stderr)
            self.assertIn('"'+revision[:12]+'"', (root/'objects/resource_build_commit.h').read_text())


if __name__ == '__main__':
    unittest.main()
