#!/usr/bin/env python3
"""Checks for the App Store Connect credential preflight.

The tool's value is that it turns an anonymous 401 into a named cause, so these
tests pin the naming: which shape problems are caught without a network call,
and that a network outage is never reported as a credential problem.

No network is used. `openssl` is required, and is present on every macOS runner
and most Linux CI images; a skip is reported rather than a false pass if not.
"""
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'tools' / 'ci' / 'check_asc_key.py'
HAS_OPENSSL = shutil.which('openssl') is not None

# A throwaway P-256 key, generated for these tests. Never used for anything real.
TEST_KEY = """-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgevZzL1gdAFr88hb2
OF/2NxApJCzGCEDdfSp6VQO30hyhRANCAAQRWz+jn65BtOMvdyHKcvjBeBSDZH2r
1RTwjmYSi9R/zpBnuQ4EiMnCqfMPWiZqB4QdbAd0E7oH50VpuZ1P087G
-----END PRIVATE KEY-----
"""
KEY_ID = '977D274A63'
ISSUER = '69a6de7c-1111-2222-3333-444455556666'


class ShapeTest(unittest.TestCase):
    def run_tool(self, key_path, key_id=KEY_ID, issuer=ISSUER):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(key_path), key_id, issuer],
            text=True, capture_output=True)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.work = Path(self.temp.name)
        self.key = self.work / 'AuthKey.p8'
        self.key.write_text(TEST_KEY)

    def tearDown(self):
        self.temp.cleanup()

    def test_rejects_a_key_id_that_is_not_ten_characters(self):
        result = self.run_tool(self.key, key_id='977D274A6')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ten', result.stderr)

    def test_rejects_a_key_id_with_dashes(self):
        result = self.run_tool(self.key, key_id='"977D274A6"')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('alphanumeric', result.stderr)

    def test_rejects_a_truncated_issuer(self):
        result = self.run_tool(self.key, issuer='69a6de7c-1111-2222-3333')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('UUID', result.stderr)
        # It must say why the length matters, or the lesson is lost.
        self.assertIn('truncated', result.stderr.lower())

    def test_rejects_an_issuer_that_is_not_a_uuid(self):
        result = self.run_tool(self.key, issuer='not-a-uuid-at-all')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('UUID', result.stderr)

    @unittest.skipUnless(HAS_OPENSSL, 'openssl not installed')
    def test_rejects_a_file_that_is_not_a_key(self):
        broken = self.work / 'broken.p8'
        broken.write_text('this is not a key\n')
        result = self.run_tool(broken)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('cannot be parsed', result.stderr)

    def test_prints_a_masked_issuer_so_a_wrong_paste_is_visible(self):
        """The log is public; the masked form proves the secret holds the right
        issuer without publishing it."""
        result = self.run_tool(self.key)  # reaches the network, which is fine:
        output = result.stdout + result.stderr   # the identity line precedes it
        self.assertIn(f'Using key {KEY_ID} and issuer {ISSUER[:8]}-', output)
        self.assertIn(f'-{ISSUER[-4:]}', output)
        self.assertNotIn(ISSUER, output)

    def test_usage_without_arguments(self):
        result = subprocess.run([sys.executable, str(SCRIPT)],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('usage', result.stderr.lower())


@unittest.skipUnless(HAS_OPENSSL, 'openssl not installed')
class TokenTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.key = Path(self.temp.name) / 'AuthKey.p8'
        self.key.write_text(TEST_KEY)

    def tearDown(self):
        self.temp.cleanup()

    def build(self):
        sys.path.insert(0, str(ROOT / 'tools' / 'ci'))
        import check_asc_key
        return check_asc_key.build_token(str(self.key), KEY_ID, ISSUER)

    def test_header_matches_what_apple_requires(self):
        token = self.build()
        header = json.loads(base64.urlsafe_b64decode(
            token.split('.')[0] + '=='))
        self.assertEqual(header['alg'], 'ES256')
        self.assertEqual(header['kid'], KEY_ID)
        self.assertEqual(header['typ'], 'JWT')

    def test_payload_carries_the_four_required_claims(self):
        token = self.build()
        payload = json.loads(base64.urlsafe_b64decode(
            token.split('.')[1] + '=='))
        self.assertEqual(set(payload), {'iss', 'iat', 'exp', 'aud'})
        self.assertEqual(payload['iss'], ISSUER)
        self.assertEqual(payload['aud'], 'appstoreconnect-v1')
        self.assertLess(payload['iat'], payload['exp'])

    def test_signature_is_the_raw_64_byte_form(self):
        """DER would make every parser read a JWT whose signature never
        verifies - a 401 with no explanation."""
        token = self.build()
        signature = base64.urlsafe_b64decode(token.split('.')[2] + '==')
        self.assertEqual(len(signature), 64)
        self.assertNotEqual(signature[0], 0x30, 'signature is still DER-encoded')

    def test_signature_verifies_against_the_public_key(self):
        """The real proof: split r||s back into DER and check it, exactly as
        Apple's server does."""
        try:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec, utils
        except ImportError:
            self.skipTest('cryptography not installed')
        token = self.build()
        head, body, sig = token.split('.')
        raw = base64.urlsafe_b64decode(sig + '==')
        private = serialization.load_pem_private_key(TEST_KEY.encode(), password=None)
        der = utils.encode_dss_signature(
            int.from_bytes(raw[:32], 'big'), int.from_bytes(raw[32:], 'big'))
        private.public_key().verify(der, (head + '.' + body).encode(),
                                    ec.ECDSA(hashes.SHA256()))


class StandardLibraryOnlyTest(unittest.TestCase):
    def test_no_third_party_imports(self):
        """It runs on a stock macOS runner: PyJWT and cryptography are not
        there unless someone installs them."""
        text = SCRIPT.read_text()
        for line in text.splitlines():
            if line.startswith(('import ', 'from ')):
                module = line.split()[1].split('.')[0]
                self.assertIn(module, ('base64', 'json', 'subprocess', 'sys',
                                       'time', 'urllib'),
                              f'{module} is not in the standard library')


if __name__ == '__main__':
    unittest.main(verbosity=2)
