import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('readiness', SCRIPTS / 'check-release-readiness.py')
readiness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readiness)
HASH = 'a' * 32


class ReadinessTests(unittest.TestCase):
    def fixtures(self, history_hash=HASH, missing='', code='succeeded', current_hash=HASH):
        return {
            f'/source/{readiness.PROJECT}/{readiness.PACKAGE}': f'<directory srcmd5="{current_hash}"/>',
            f'/source/{readiness.PROJECT}/_meta': '<project><repository name="Fedora_44"><arch>x86_64</arch></repository><repository name="AppImage"><arch>x86_64</arch></repository></project>',
            f'/source/{readiness.PROJECT}/{readiness.PACKAGE}/_meta': '<package><build><disable repository="AppImage"/></build></package>',
            f'/build/{readiness.PROJECT}/Fedora_44/x86_64/{readiness.PACKAGE}/_history': f'<buildhistory><entry srcmd5="{history_hash}"/></buildhistory>',
            f'/build/{readiness.PROJECT}/Fedora_44/x86_64/{readiness.PACKAGE}': '<binarylist>' + ''.join(f'<binary filename="gitmun-shell-{part}-1.2.3-1.x86_64.rpm"/>' for part in ('core', 'kde', 'gnome')) + '</binarylist>',
            f'/published/{readiness.PROJECT}/Fedora_44/x86_64': '<directory>' + ''.join(f'<entry name="gitmun-shell-{part}-1.2.3-1.x86_64.rpm"/>' for part in ('core', 'kde', 'gnome') if part != missing) + '</directory>',
            'results': f'<resultlist><result repository="Fedora_44" arch="x86_64" code="published" state="published"><status package="gitmun-shell" code="{code}"/></result></resultlist>',
        }

    def check(self, fixtures):
        def run(args, **kwargs):
            key = args[-1] if args[1] == 'api' else 'results'
            return fixtures[key]
        with patch.object(readiness.subprocess, 'check_output', side_effect=run):
            return readiness.check(HASH, '1.2.3')

    def test_ready_requires_current_source_and_published_packages(self):
        self.assertEqual(self.check(self.fixtures()), 0)
        self.assertEqual(self.check(self.fixtures(history_hash='b' * 32)), 2)
        self.assertEqual(self.check(self.fixtures(missing='gnome')), 2)
        with self.assertRaisesRegex(ValueError, 'revision changed'):
            self.check(self.fixtures(current_hash='b' * 32))

    def test_published_files_must_match_the_actual_build(self):
        fixtures = self.fixtures()
        key = f'/published/{readiness.PROJECT}/Fedora_44/x86_64'
        fixtures[key] = fixtures[key].replace('-1.x86_64.rpm', '-0.x86_64.rpm')
        self.assertEqual(self.check(fixtures), 2)

    def test_debian_publication_uses_amd64(self):
        fixtures = {key.replace('Fedora_44', 'Debian_13'): value.replace('Fedora_44', 'Debian_13')
                    .replace('-1.2.3-1.x86_64.rpm', '_1.2.3-1_amd64.deb')
                    for key, value in self.fixtures().items()}
        prefix = f'/published/{readiness.PROJECT}/Debian_13/'
        fixtures[prefix + 'amd64'] = fixtures.pop(prefix + 'x86_64')
        self.assertEqual(self.check(fixtures), 0)

    def test_single_adapter_target_still_requires_core(self):
        with patch.dict(readiness.SINGLE_ADAPTER_TARGETS, {'Fedora_44': 'kde'}):
            self.assertEqual(self.check(self.fixtures(missing='gnome')), 0)
            self.assertEqual(self.check(self.fixtures(missing='core')), 2)

    def test_terminal_failure_is_reported(self):
        for code in ('failed', 'unresolvable', 'broken'):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                self.check(self.fixtures(code=code))

    def test_blocked_is_pending(self):
        self.assertEqual(self.check(self.fixtures(code='blocked')), 2)

    def test_disabled_targets_are_skipped(self):
        project = ET.fromstring('<project><repository name="A"><arch>x86_64</arch></repository><repository name="B"><arch>x86_64</arch></repository></project>')
        package = ET.fromstring('<package><build><disable repository="B"/></build></package>')
        self.assertEqual(readiness.targets(project, package), [('A', 'x86_64')])


class PublisherGateTests(unittest.TestCase):
    def test_rejects_mismatched_recipe_before_osc(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('gitmun-shell-1.2.3.tar.xz', 'vendor.tar.xz', '_service', 'debian.control', 'debian.rules'):
                (root / name).write_text('fixture')
            (root / 'gitmun-shell.spec').write_text('Version: 9.9.9\n')
            (root / 'gitmun-shell.dsc').write_text('Version: 1.2.3-1\n')
            (root / 'debian.changelog').write_text('gitmun-shell (1.2.3-1) unstable\n')
            env = dict(os.environ, OBS_PUBLISH_ENABLED='true', REPOSITORY_VISIBILITY='public')
            result = subprocess.run(['/bin/bash', str(SCRIPTS / 'publish-release-package.sh'), directory, 'v1.2.3'], env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('does not match release version', result.stderr)

    def test_unchanged_submission_and_timeout(self):
        import hashlib
        import shutil

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inputs = root / 'inputs'
            shutil.copytree(SCRIPTS.parents[1] / 'packaging/obs', inputs)
            recipe = inputs / 'gitmun-shell.spec'
            recipe.write_text('Version: 0.1.0\nLicense: LicenseRef-Not-Distributable\n')
            for name in ('gitmun-shell-0.1.0.tar.xz', 'vendor.tar.xz'):
                (inputs / name).write_text('fixture')
            env = dict(os.environ, OBS_PUBLISH_ENABLED='true', REPOSITORY_VISIBILITY='public',
                       OBS_APIURL='https://example.invalid', OBS_USERNAME='fixture', OBS_PASSWORD='fixture',
                       PATH=f"{root}:{os.environ['PATH']}", FIXTURE=directory,
                       OBS_WAIT_TIMEOUT_SECONDS='1', OBS_POLL_SECONDS='1')
            command = [SCRIPTS / 'publish-release-package.sh', inputs, 'v0.1.0']
            osc = root / 'osc'
            osc.write_text(r'''#!/bin/bash
set -eu
echo "$@" >> "$FIXTURE/calls"
case "$1" in
    checkout) mkdir "$3" ;;
    status|addremove) ;;
    results) cat "$FIXTURE/results" ;;
    api) cat "$FIXTURE/${2//\//_}" ;;
    *) exit 1 ;;
esac
''')
            osc.chmod(0o755)
            result = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertIn('Private test packages', result.stderr)
            self.assertFalse((root / 'calls').exists())
            recipe.write_text(recipe.read_text().replace('LicenseRef-Not-Distributable', 'LicenseRef-Fixture'))
            fixtures = ReadinessTests().fixtures()
            fixtures['/about'] = '<about/>'
            fixtures['/source/home:cst8t:gitmun/gitmun-shell/_meta'] = (
                '<package project="home:cst8t:gitmun" name="gitmun-shell">'
                '<build><disable repository="AppImage"/></build></package>')
            source = ET.Element('directory', srcmd5=HASH)
            for path in inputs.iterdir():
                ET.SubElement(source, 'entry', name=path.name, md5=hashlib.md5(path.read_bytes()).hexdigest())
            fixtures['/source/home:cst8t:gitmun/gitmun-shell'] = ET.tostring(source, encoding='unicode')
            for key, xml in fixtures.items():
                (root / key.replace('/', '_')).write_text(xml.replace('1.2.3', '0.1.0'))
            result = subprocess.run(command, env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('commit', (root / 'calls').read_text())
            (root / 'results').write_text('<resultlist/>')
            result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Timed out', result.stderr)

    def test_requires_public_and_enabled_before_osc(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, OBS_PUBLISH_ENABLED='true', REPOSITORY_VISIBILITY='private', PATH=directory)
            result = subprocess.run(['/bin/bash', str(SCRIPTS / 'publish-release-package.sh'), directory, 'v1.2.3'], env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('public repository', result.stderr)
            env.update(OBS_PUBLISH_ENABLED='false', REPOSITORY_VISIBILITY='public')
            result = subprocess.run(['/bin/bash', str(SCRIPTS / 'publish-release-package.sh'), directory, 'v1.2.3'], env=env, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('public repository', result.stderr)


if __name__ == '__main__':
    unittest.main()
