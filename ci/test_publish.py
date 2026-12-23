"""Exercise the tag publisher with an offline GitHub CLI substitute."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Publisher(unittest.TestCase):
    def launch(self, fail=False, **settings):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            for name, body in {
                'git': 'echo testcommit',
                'gh': '''echo "$*" >> calls
case "$1 $2" in
  "api "*) echo "$REMOTE" ;;
  "release view") exit "$MISSING" ;;
  "run download"|"release create") exit 0 ;;
  *) exit 88 ;;
esac''',
                'python3': '''echo "$*" >> calls
if [ "$3" = package ]; then exit "$INVALID"; fi''',
            }.items():
                command = path/name
                command.write_text('#!/bin/sh\n'+body+'\n')
                command.chmod(0o700)
            env = dict(PATH=temp+':/usr/bin:/bin', GITHUB_EVENT_NAME='push',
                       GITHUB_REF='refs/tags/v1.5.0', GITHUB_REF_NAME='v1.5.0',
                       GITHUB_REPOSITORY='example/project', GITHUB_SHA='testcommit',
                       GITHUB_RUN_ID='42', BUNDLE='release-testcommit-1',
                       REMOTE='testcommit', MISSING='1', INVALID='0')
            env.update(settings)
            result = subprocess.run(['bash', ROOT/'ci/publish.sh'], cwd=path, env=env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode != 0, fail, result.stderr)
            return (path/'calls').read_text() if (path/'calls').exists() else ''

    def test_create_once_and_verify(self):
        calls = self.launch()
        self.assertIn('run download 42 --name release-testcommit-1', calls)
        self.assertLess(calls.index('package --tag'), calls.index('release create'))
        self.assertIn('release create v1.5.0 --verify-tag', calls)
        self.assertNotIn('--prerelease', calls)
        self.assertNotIn('--draft', calls)
        self.assertIn('--notes-file dist/notes.md dist/UniFi-App-Store-1.5.0.zip dist/UniFi-App-Store-1.5.0.zip.sha256', calls)
        self.assertTrue(calls.endswith('release --tag v1.5.0\n'))

    def test_existing_release_is_read_only(self):
        calls = self.launch(MISSING='0')
        self.assertNotIn('release create', calls)
        self.assertNotIn('run download', calls)
        self.assertIn('release --tag v1.5.0', calls)

    def test_invalid_inputs_never_publish(self):
        for options in [dict(INVALID='1'), dict(REMOTE='changed'), dict(GITHUB_REF_NAME='v1.5'),
                        dict(GITHUB_REF='refs/heads/main'), dict(GITHUB_EVENT_NAME='pull_request')]:
            with self.subTest(options=options):
                self.assertNotIn('release create', self.launch(True, **options))
