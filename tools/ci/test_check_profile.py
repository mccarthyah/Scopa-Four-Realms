#!/usr/bin/env python3
"""Regression checks for the App Store provisioning-profile preflight.

The interesting case is the one that used to fail inside Xcode during the export,
with a message that never mentioned Game Center: a valid App Store profile that
predates the Game Center entitlement. These tests pin the failure to the
preflight, where the message names the cause and the fix.
"""
import datetime
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'tools' / 'ci' / 'check_profile.py'
TEAM = 'ABCDE12345'
BUNDLE = 'com.example.fourrealms'


def make_profile(**overrides):
    """A profile that passes every pre-existing check, Game Center aside."""
    entitlements = {
        'application-identifier': f'{TEAM}.{BUNDLE}',
        'beta-reports-active': True,
    }
    profile = {
        'TeamIdentifier': [TEAM],
        'ApplicationIdentifierPrefix': [TEAM],
        'Entitlements': entitlements,
        'ExpirationDate': datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(days=180),
        'UUID': '12345678-1234-1234-1234-1234567890AB',
    }
    ent_overrides = overrides.pop('Entitlements', None)
    profile.update(overrides)
    if ent_overrides:
        # Values of None remove the key, so a test can model an older profile.
        for key, value in ent_overrides.items():
            if value is None:
                profile['Entitlements'].pop(key, None)
            else:
                profile['Entitlements'][key] = value
    return profile


class CheckProfileTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)
        self.env = dict(os.environ, APPLE_TEAM_ID=TEAM, IOS_BUNDLE_ID=BUNDLE,
                        GITHUB_ENV=str(self.work / 'github_env'))
        (self.work / 'github_env').write_text('')

    def tearDown(self):
        self.temp.cleanup()

    def run_check(self, profile):
        src = self.work / 'profile.plist'
        with open(src, 'wb') as f:
            plistlib.dump(profile, f)
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(src), str(self.work / 'ExportOptions.plist')],
            env=self.env, text=True, capture_output=True)

    def test_accepts_a_profile_carrying_the_entitlement(self):
        result = self.run_check(make_profile(
            Entitlements={'com.apple.developer.game-center': True}))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.work / 'ExportOptions.plist').exists())
        self.assertIn('PROFILE_UUID=', (self.work / 'github_env').read_text())

    def test_rejects_a_profile_without_the_entitlement(self):
        result = self.run_check(make_profile(
            Entitlements={'com.apple.developer.game-center': None}))
        self.assertNotEqual(result.returncode, 0)
        # The message has to name Game Center, or the failure is invisible.
        self.assertIn('game-center', result.stderr)
        self.assertIn('regenerate', result.stderr.lower())
        self.assertFalse((self.work / 'ExportOptions.plist').exists())

    def test_still_rejects_the_older_failure_modes(self):
        cases = {
            'wrong team': make_profile(TeamIdentifier=['ZZZZZZZZZZ']),
            'wildcard bundle': make_profile(
                Entitlements={'application-identifier': f'{TEAM}.*'}),
            'not for distribution': make_profile(
                Entitlements={'beta-reports-active': None}),
            'development profile': make_profile(
                Entitlements={'get-task-allow': True}),
        }
        for name, profile in cases.items():
            with self.subTest(name):
                self.assertNotEqual(self.run_check(profile).returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
