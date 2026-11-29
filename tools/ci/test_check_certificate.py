#!/usr/bin/env python3
"""Regression checks for the certificate/profile match preflight.

The failure being pinned down is the one that reads like an unrelated error:
xcodebuild says "Provisioning profile doesn't include signing certificate
"Apple Distribution: ..."", which is true whether the certificate is wrong, the
profile is stale, or the .p12 password silently failed. Every Apple Distribution
certificate for a team shares a name, so only the fingerprint distinguishes them.

No real certificate is needed: the profile stores DER blobs and the tool compares
digests, so the fixtures are DER-ish bytes with distinct digests.
"""
import hashlib
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'tools' / 'ci' / 'check_certificate.py'

CERT_A = b'\x30\x82\x01\x0a' + b'A' * 200
CERT_B = b'\x30\x82\x01\x0a' + b'B' * 200
UUID = 'E90FC5AD-1C7B-403E-9459-BBF664C94A52'


def sha1(der):
    return hashlib.sha1(der).hexdigest().upper()


def sha256(der):
    return hashlib.sha256(der).hexdigest().upper()


def identity_line(fingerprint, name='Apple Distribution: Andrew McCarthy (9DYUUE6Y85)'):
    return f'  1) {sha1(CERT_A) if False else fingerprint} "{name}"'


def find_identity_output(*fingerprints):
    """What `security find-identity -v -p codesigning` prints, near enough."""
    lines = [f'{i + 1}) {fp} "Apple Distribution: Andrew McCarthy (9DYUUE6Y85)"'
             for i, fp in enumerate(fingerprints)]
    lines.append(f'  {len(fingerprints)} valid identities found')
    return '\n'.join(lines) + '\n'


class CheckCertificateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def profile(self, *certs):
        path = self.work / 'profile.plist'
        with open(path, 'wb') as f:
            plistlib.dump({'UUID': UUID, 'DeveloperCertificates': list(certs)}, f)
        return path

    def run_check(self, profile, identities):
        return subprocess.run([sys.executable, str(SCRIPT), str(profile)],
                              input=identities, text=True, capture_output=True)

    # -- the good case -----------------------------------------------------

    def test_accepts_the_certificate_the_profile_authorises(self):
        result = self.run_check(self.profile(CERT_A), find_identity_output(sha1(CERT_A)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('matches the provisioning profile', result.stdout)

    def test_accepts_when_the_profile_lists_several(self):
        result = self.run_check(self.profile(CERT_A, CERT_B),
                                find_identity_output(sha1(CERT_B)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1 of 2', result.stdout)

    def test_accepts_a_sha256_fingerprint(self):
        """Does not assume which digest `security` prints."""
        result = self.run_check(self.profile(CERT_A), find_identity_output(sha256(CERT_A)))
        self.assertEqual(result.returncode, 0, result.stderr)

    # -- the failure that names the wrong cause ---------------------------

    def test_rejects_a_different_certificate_with_the_same_name(self):
        """Two valid Apple Distribution certificates for one team are
        indistinguishable by name. Only this check catches it."""
        result = self.run_check(self.profile(CERT_A), find_identity_output(sha1(CERT_B)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not one this provisioning profile authorises', result.stderr)
        self.assertIn(UUID, result.stderr)
        # It must say why the name was not enough.
        self.assertIn('same name', result.stderr)

    def test_rejects_when_nothing_was_imported(self):
        """A wrong .p12 password imports nothing; find-identity prints
        "0 valid identities found"."""
        result = self.run_check(self.profile(CERT_A),
                                '  0 valid identities found\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('no certificate and private key pair was imported', result.stderr)
        # Both causes must be named: a wrong password, and a p12 without a key.
        self.assertIn('password', result.stderr.lower())
        self.assertIn('private key', result.stderr.lower())

    def test_rejects_a_profile_with_no_certificates(self):
        result = self.run_check(self.profile(), find_identity_output(sha1(CERT_A)))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('no DeveloperCertificates', result.stderr)

    # -- plumbing ----------------------------------------------------------

    def test_reads_identities_from_a_file(self):
        profile = self.profile(CERT_A)
        identities = self.work / 'identities.txt'
        identities.write_text(find_identity_output(sha1(CERT_A)))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(profile), str(identities)],
            text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_argument_prints_usage(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('usage', result.stderr.lower())

    def test_uses_only_the_standard_library(self):
        text = SCRIPT.read_text()
        for line in text.splitlines():
            if line.startswith(('import ', 'from ')):
                module = line.split()[1].split('.')[0]
                self.assertIn(module, ('hashlib', 'plistlib', 're', 'sys'),
                              f'{module} is not in the standard library')


if __name__ == '__main__':
    unittest.main(verbosity=2)
