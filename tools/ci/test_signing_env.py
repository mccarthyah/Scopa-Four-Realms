#!/usr/bin/env python3
"""Regression checks for the signing-secret name resolver.

The failure these pin down is silent: a GitHub secret created as
`IOS_CERTIFICATE_PASSWORD` is invisible to a workflow that only reads
`IOS_DISTRIBUTION_P12_PASSWORD`, so the value is correct, present, and reported
as missing. And the two follow-on failures both came from bytes that look like
text: a PEM pasted where base64 belongs, and whitespace that base64 tolerates
but a regex does not.
"""
import base64
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'tools' / 'ci' / 'signing_env.sh'

# Something that is structurally valid base64 and obviously not a real secret.
B64 = 'QUJDREVGR0g='

# Every variable the resolver may read, cleared before each case so a value in
# the developer's own environment cannot leak in and make a test pass.
SECRET_VARS = (
    'SECRET_IOS_DISTRIBUTION_P12_BASE64',
    'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64',
    'SECRET_IOS_CERTIFICATE_BASE64',
    'SECRET_IOS_DISTRIBUTION_P12_PASSWORD',
    'SECRET_IOS_CERTIFICATE_PASSWORD',
    'SECRET_IOS_APP_STORE_PROFILE_BASE64',
    'SECRET_IOS_PROVISIONING_PROFILE_BASE64',
    'SECRET_ASC_KEY_ID',
    'SECRET_ASC_ISSUER_ID',
    'SECRET_ASC_PRIVATE_KEY_BASE64',
    'SECRET_ASC_KEY_BASE64',
)

CANONICAL = ('P12_BASE64', 'P12_PASSWORD', 'PROFILE_BASE64',
             'ASC_KEY_ID', 'ASC_ISSUER_ID', 'ASC_KEY_BASE64')


class SigningEnvTest(unittest.TestCase):
    def setUp(self):
        self.env = {k: v for k, v in os.environ.items() if k not in SECRET_VARS}

    def run_sh(self, script, extra_env=None):
        env = dict(self.env, **(extra_env or {}))
        return subprocess.run(['sh', '-c', script], env=env, text=True,
                              capture_output=True, cwd=str(ROOT))

    def resolve(self, extra_env=None):
        """Source the resolver and run it.

        Everything the resolver itself prints stays above a marker line; the
        canonical values a test needs to inspect are printed below it. Keeping
        the two apart is what lets `test_values_are_never_printed` assert about
        the resolver's output without tripping over the harness's own dump.
        """
        script = (
            '. tools/ci/signing_env.sh\n'
            'signing_env_resolve\n'
            'printf "STATUS=%s\\n" "$?"\n'
            'printf "%s\\n" "----- values -----"\n'
            'for name in ' + ' '.join(CANONICAL) + '; do\n'
            '  eval "printf \'%s=<%s>\\\\n\' \\"$name\\" \\"\\${$name-}\\""\n'
            'done\n'
            'exit 0\n'
        )
        return self.run_sh(script, extra_env)

    @staticmethod
    def resolver_output(output):
        """What the resolver printed: everything before the harness's marker."""
        head, _, _ = output.partition('----- values -----')
        return head

    def value_of(self, output, name):
        for line in output.partition('----- values -----')[2].splitlines():
            if line.startswith(name + '=<'):
                return line[len(name) + 2:-1]
        self.fail(f'{name} was not reported by the resolver:\n{output}')

    def status_of(self, output):
        for line in output.splitlines():
            if line.startswith('STATUS='):
                return int(line.split('=', 1)[1])
        self.fail(f'no STATUS line:\n{output}')

    # -- names -------------------------------------------------------------

    def test_preferred_names_resolve(self):
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': B64,
            'SECRET_IOS_DISTRIBUTION_P12_PASSWORD': 'pw',
            'SECRET_IOS_APP_STORE_PROFILE_BASE64': B64,
            'SECRET_ASC_KEY_ID': 'ABCD123456',
            'SECRET_ASC_ISSUER_ID': '11111111-2222-3333-4444-555555555555',
            'SECRET_ASC_PRIVATE_KEY_BASE64': B64,
        })
        self.assertEqual(self.status_of(result.stdout), 0, result.stdout + result.stderr)
        self.assertEqual(self.value_of(result.stdout, 'P12_BASE64'), B64)
        self.assertEqual(self.value_of(result.stdout, 'P12_PASSWORD'), 'pw')
        self.assertEqual(self.value_of(result.stdout, 'ASC_KEY_ID'), 'ABCD123456')

    def test_alternate_spellings_resolve(self):
        """The names an Apple-template secret set actually uses."""
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': B64,
            'SECRET_IOS_CERTIFICATE_PASSWORD': 'pw',
            'SECRET_IOS_PROVISIONING_PROFILE_BASE64': B64,
            'SECRET_ASC_KEY_BASE64': B64,
        })
        self.assertEqual(self.status_of(result.stdout), 0, result.stdout + result.stderr)
        self.assertEqual(self.value_of(result.stdout, 'P12_BASE64'), B64)
        self.assertEqual(self.value_of(result.stdout, 'P12_PASSWORD'), 'pw')
        self.assertEqual(self.value_of(result.stdout, 'PROFILE_BASE64'), B64)
        self.assertEqual(self.value_of(result.stdout, 'ASC_KEY_BASE64'), B64)

    def test_reports_which_secret_was_read(self):
        result = self.resolve({
            'SECRET_IOS_CERTIFICATE_PASSWORD': 'pw',
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': B64,
        })
        self.assertIn('P12_PASSWORD <- IOS_CERTIFICATE_PASSWORD', result.stdout)
        self.assertIn('P12_BASE64 <- IOS_DISTRIBUTION_CERTIFICATE_BASE64',
                      result.stdout)

    def test_two_names_with_the_same_value_is_accepted_and_noted(self):
        """The state this account reached by adding both spellings."""
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': B64,
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': B64,
        })
        self.assertEqual(self.status_of(result.stdout), 0, result.stderr)
        self.assertEqual(self.value_of(result.stdout, 'P12_BASE64'), B64)
        self.assertIn('they hold the same value', result.stderr)
        self.assertIn('IOS_DISTRIBUTION_P12_BASE64', result.stderr)

    def test_two_names_that_disagree_is_an_error(self):
        """Picking one by name order would silently use a stale paste."""
        other = base64.b64encode(b'different payload').decode()
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': B64,
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': other,
        })
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('different values', result.stderr)
        self.assertIn('stale', result.stderr)
        # Both names are printed, so it is obvious which two to compare.
        self.assertIn('IOS_DISTRIBUTION_P12_BASE64', result.stderr)
        self.assertIn('IOS_DISTRIBUTION_CERTIFICATE_BASE64', result.stderr)

    def test_the_preferred_name_is_used_when_two_agree(self):
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': B64,
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': B64,
        })
        self.assertIn('P12_BASE64 <- IOS_DISTRIBUTION_P12_BASE64', result.stdout)

    def test_whitespace_difference_is_not_a_disagreement(self):
        """A wrapped copy and a joined copy are the same secret."""
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': B64,
            'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': B64[:4] + '\n' + B64[4:],
        })
        self.assertEqual(self.status_of(result.stdout), 0, result.stderr)

    # -- absence -----------------------------------------------------------

    def test_missing_names_no_spellings(self):
        result = self.resolve({})
        self.assertEqual(self.status_of(result.stdout), 0)
        for name in CANONICAL:
            self.assertEqual(self.value_of(result.stdout, name), '')

    def test_missing_message_names_every_spelling(self):
        script = (
            '. tools/ci/signing_env.sh\n'
            'signing_env_resolve >/dev/null 2>&1\n'
            'signing_env_missing\n'
        )
        result = self.run_sh(script, {'SECRET_ASC_KEY_ID': 'ABCD123456'})
        self.assertIn('IOS_DISTRIBUTION_P12_BASE64', result.stdout)
        self.assertIn('IOS_CERTIFICATE_BASE64', result.stdout)
        self.assertIn('IOS_DISTRIBUTION_P12_PASSWORD', result.stdout)
        self.assertIn('IOS_CERTIFICATE_PASSWORD', result.stdout)
        self.assertIn('IOS_PROVISIONING_PROFILE_BASE64', result.stdout)
        # A name that *was* provided must not be listed as missing.
        self.assertNotIn('ASC_KEY_ID:', result.stdout)

    def test_whitespace_only_is_treated_as_unset(self):
        """Warnings go to stderr; the point is that the reason is stated
        somewhere, not which stream carries it."""
        result = self.resolve({'SECRET_IOS_CERTIFICATE_PASSWORD': '  \n '})
        self.assertEqual(self.value_of(result.stdout, 'P12_PASSWORD'), '')
        self.assertIn('whitespace only', self.resolver_output(result.stdout)
                      + result.stderr)

    # -- whitespace that base64 tolerates but a regex does not ---------------

    def test_trailing_newline_is_removed(self):
        result = self.resolve({'SECRET_ASC_KEY_ID': 'ABCD123456\n'})
        self.assertEqual(self.status_of(result.stdout), 0, result.stderr)
        self.assertEqual(self.value_of(result.stdout, 'ASC_KEY_ID'), 'ABCD123456')

    def test_surrounding_spaces_and_crlf_are_removed(self):
        result = self.resolve({'SECRET_ASC_ISSUER_ID': ' 11111111-2222-3333-4444-555555555555\r\n'})
        self.assertEqual(self.value_of(result.stdout, 'ASC_ISSUER_ID'),
                         '11111111-2222-3333-4444-555555555555')

    def test_byte_order_mark_is_removed(self):
        # What PowerShell 7 `Out-File` puts in front of a base64 string.
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_BASE64': '\ufeff' + B64})
        self.assertEqual(self.status_of(result.stdout), 0, result.stderr)
        self.assertEqual(self.value_of(result.stdout, 'P12_BASE64'), B64)

    def test_wrapped_base64_is_joined(self):
        # `base64` on macOS wraps at 76 columns; GitHub stores the newlines.
        wrapped = B64[:4] + '\n' + B64[4:]
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_BASE64': wrapped})
        self.assertEqual(self.value_of(result.stdout, 'P12_BASE64'), B64)

    def test_password_keeps_its_spaces_but_warns(self):
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_PASSWORD': ' pass word '})
        self.assertEqual(self.value_of(result.stdout, 'P12_PASSWORD'), ' pass word ')
        self.assertIn('begins or ends with a space', result.stdout)

    def test_password_newline_is_removed(self):
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_PASSWORD': 'pw\n'})
        self.assertEqual(self.value_of(result.stdout, 'P12_PASSWORD'), 'pw')

    # -- data that is present but wrong ------------------------------------

    def test_utf16_text_is_rejected_by_name(self):
        """PowerShell 5 `Out-File` writes UTF-16. The base64 of that is
        well-formed and a multiple of 4, so it passed every other check and
        only failed inside altool as an unreadable .p8."""
        import base64
        utf16 = b'\xff\xfe' + 'x'.encode('utf-16-le')
        result = self.resolve({'SECRET_ASC_PRIVATE_KEY_BASE64':
                               base64.b64encode(utf16).decode()})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('UTF-16', result.stderr)
        self.assertIn('ASC_PRIVATE_KEY_BASE64', result.stderr)

    def test_utf8_bom_from_powershell7_is_rejected_by_name(self):
        import base64
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_BASE64':
                               base64.b64encode(b'\xef\xbb\xbf' + b'x').decode()})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('byte-order mark', result.stderr)

    def test_a_real_p8_encoding_is_accepted(self):
        """The shape produced by the documented PowerShell command."""
        import base64
        pem = (b'-----BEGIN PRIVATE KEY-----\n'
               b'MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQg\n'
               b'-----END PRIVATE KEY-----\n')
        result = self.resolve({'SECRET_ASC_PRIVATE_KEY_BASE64':
                               base64.b64encode(pem).decode()})
        self.assertEqual(self.status_of(result.stdout), 0, result.stderr)
        self.assertTrue(self.value_of(result.stdout, 'ASC_KEY_BASE64')
                        .startswith('LS0tLS1CRUdJTiBQUklWQVRFIEtFWS0tLS0t'))

    def test_raw_pem_is_rejected_by_name(self):
        """The exact mistake that produced a 0-byte .p8 and exit 78."""
        pem = '-----BEGIN PRIVATE KEY-----\\nMIGT\\n-----END PRIVATE KEY-----'
        result = self.resolve({'SECRET_ASC_PRIVATE_KEY_BASE64': pem})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('ASC_PRIVATE_KEY_BASE64', result.stderr)
        self.assertIn('not base64', result.stderr)

    def test_truncated_base64_is_rejected(self):
        result = self.resolve({'SECRET_IOS_DISTRIBUTION_P12_BASE64': 'QUJDREVGR0'})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('multiple of 4', result.stderr)

    def test_quoted_key_id_is_rejected(self):
        result = self.resolve({'SECRET_ASC_KEY_ID': '"ABCD123456"'})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('alphanumeric only', result.stderr)

    def test_issuer_pasted_into_key_id_is_rejected(self):
        result = self.resolve({'SECRET_ASC_KEY_ID': '11111111-2222-3333-4444-555555555555'})
        self.assertNotEqual(self.status_of(result.stdout), 0)
        self.assertIn('alphanumeric only', result.stderr)

    # -- the log must stay publishable -------------------------------------

    def test_values_are_never_printed(self):
        """This log is attached to a public repository's run."""
        marker = 'SECRETVALUE0123456789'
        result = self.resolve({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': marker + 'QUJD',
            'SECRET_IOS_DISTRIBUTION_P12_PASSWORD': marker,
            'SECRET_ASC_KEY_ID': marker,
            'SECRET_ASC_ISSUER_ID': marker,
            'SECRET_ASC_PRIVATE_KEY_BASE64': marker + 'QUJD',
        })
        emitted = self.resolver_output(result.stdout) + result.stderr
        self.assertNotIn(marker, emitted)

    def test_resolver_is_sourceable_and_has_no_main(self):
        """`sh tools/ci/signing_env.sh` must not run anything: the workflow
        sources it, and a direct invocation that resolved secrets by accident
        would report them into a log."""
        result = self.run_sh('sh tools/ci/signing_env.sh', {
            'SECRET_ASC_KEY_ID': 'ABCD123456', 'SECRET_IOS_CERTIFICATE_PASSWORD': 'pw'})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '')


if __name__ == '__main__':
    unittest.main(verbosity=2)
