#!/usr/bin/env python3
"""Regression checks for the workflow's "Resolve signing and upload secrets" step.

test_signing_env.py tests the resolver in isolation. This file tests the step as
GitHub will run it: the `run:` block is read out of the workflow YAML itself, so
a change to the workflow that reintroduces a hard-coded secret name, or that
demands a credential a mode does not use, fails here.

The property that matters most is the one that was violated: `unsigned` is
documented as a credentials-free build check and must stay that way. A
half-entered or stale secret must not fail a run that never reads it.
"""
import base64
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

# Deliberately no PyYAML. It is not in the ubuntu-latest Python image, so
# importing it made this whole job fail with ModuleNotFoundError before a single
# test ran - locally, with PyYAML installed, everything passed. A test that only
# passes on a machine that happens to have a package installed is not a test.
# WORKFLOW_STEP below reads the one thing this file needs.

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github' / 'workflows' / 'testflight.yml'
STEP_NAME = 'Resolve signing and upload secrets'


def workflow_step(path, name):
    """Return {key: value} for one step of a workflow, by its `- name:`.

    Handles exactly the shape these workflows use: a step is a list item at a
    fixed indent, its keys sit two spaces deeper, and a value is either inline
    or a `|` block whose lines are indented further. A key with nothing after it
    opens a nested mapping (such as `env:`), which is skipped: this file needs
    `run` and `if`, and WorkflowStepParseTest checks it reads those correctly.
    A step that cannot be found raises, so a rename fails loudly instead of
    silently testing an empty string.
    """
    lines = Path(path).read_text().splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == f'- name: {name}':
            start = index
            break
    if start is None:
        raise AssertionError(f'workflow has no step named {name!r}')

    step_indent = len(lines[start]) - len(lines[start].lstrip())
    key_indent = step_indent + 2

    def indent_of(text):
        return len(text) - len(text.lstrip())

    fields = {}
    index = start + 1
    while index < len(lines):
        line = lines[index]
        if line.strip() and indent_of(line) < key_indent:
            break                       # next step, or end of the job
        if not line.strip() or indent_of(line) > key_indent:
            index += 1
            continue
        stripped = line.strip()
        if stripped.startswith('#'):
            index += 1
            continue
        key, sep, value = stripped.partition(':')
        if not sep:
            index += 1
            continue
        value = value.strip()
        if value in ('|', '|-', '>', '>-'):
            block = []
            index += 1
            while index < len(lines):
                body = lines[index]
                if body.strip() and indent_of(body) <= key_indent:
                    break
                block.append(body[key_indent + 2:] if body.strip() else '')
                index += 1
            fields[key.strip()] = '\n'.join(block) + '\n'
            continue
        if value:
            fields[key.strip()] = value
        index += 1
    return fields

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


def b64(text):
    """Valid base64 of a stand-in payload, the way a real secret arrives."""
    return base64.b64encode(text.encode()).decode()


# Values shaped like the real ones, so length and character checks are exercised.
CERT = b64('c' * 600)
PROFILE = b64('p' * 900)
P8 = b64('-----BEGIN PRIVATE KEY-----\nMIGT\n-----END PRIVATE KEY-----\n')
ASC = {
    'SECRET_ASC_KEY_ID': '977D274A63',
    'SECRET_ASC_ISSUER_ID': '69a6de7c-1111-2222-3333-444455556666',
    'SECRET_ASC_PRIVATE_KEY_BASE64': P8,
}
# The names this account actually used, which the old workflow could not see.
USER_NAMES = {
    'SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64': CERT,
    'SECRET_IOS_CERTIFICATE_PASSWORD': 'hunter2',
    'SECRET_IOS_PROVISIONING_PROFILE_BASE64': PROFILE,
}


def load_step():
    return workflow_step(WORKFLOW, STEP_NAME)


class WorkflowStepParseTest(unittest.TestCase):
    """If the reader misreads the workflow, every other test here is testing
    the wrong script while still passing."""

    def test_reads_the_run_block_and_the_if_condition(self):
        step = load_step()
        self.assertIn('signing_env.sh', step['run'])
        self.assertTrue(step['run'].startswith('set -euo pipefail'))
        self.assertEqual(step['shell'], 'bash')

    def test_does_not_swallow_the_next_step(self):
        step = load_step()
        self.assertNotIn('Download and verify Godot', step['run'])
        self.assertNotIn('Resolve signing and upload secrets', step['run'])

    def test_reads_a_later_step_independently(self):
        step = workflow_step(WORKFLOW, 'Install signing certificate and validate provisioning profile')
        self.assertEqual(step['if'], "inputs.signing == 'manual'")
        self.assertEqual(step['shell'], 'bash')
        self.assertIn('security cms -D', step['run'])
        # Nested mappings such as env: are not captured - see the docstring.
        # What matters is that this step's `run` is its own, not the previous
        # step's.
        self.assertIn('distribution.p12', step['run'])

    def test_missing_step_is_an_error_not_an_empty_dict(self):
        with self.assertRaises(AssertionError):
            workflow_step(WORKFLOW, 'No such step')


class ResolveStepTest(unittest.TestCase):
    def setUp(self):
        self.step = load_step()
        self.env = {k: v for k, v in os.environ.items()
                    if k not in SECRET_VARS and not k.startswith('INPUT_')}

    def run_step(self, secrets, mode, upload):
        env = dict(self.env, SIGNING_MODE=mode, DO_UPLOAD=upload, **secrets)
        env['GITHUB_ENV'] = tempfile.mktemp()
        return subprocess.run(['bash', '-c', self.step['run']], env=env,
                              text=True, capture_output=True, cwd=str(ROOT))

    def assertPasses(self, secrets, mode, upload, note=''):
        result = self.run_step(secrets, mode, upload)
        self.assertEqual(result.returncode, 0,
                         f'{note}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}')
        return result

    def assertBlocks(self, secrets, mode, upload, note=''):
        result = self.run_step(secrets, mode, upload)
        self.assertNotEqual(result.returncode, 0,
                            f'{note} should have been blocked\nstdout:\n{result.stdout}')
        return result

    # -- the account's own spelling ----------------------------------------

    def test_manual_upload_passes_with_the_alternate_names(self):
        self.assertPasses(dict(USER_NAMES, **ASC), 'manual', 'true')

    def test_manual_upload_passes_with_the_documented_names(self):
        self.assertPasses({
            'SECRET_IOS_DISTRIBUTION_P12_BASE64': CERT,
            'SECRET_IOS_DISTRIBUTION_P12_PASSWORD': 'pw',
            'SECRET_IOS_APP_STORE_PROFILE_BASE64': PROFILE,
            **ASC,
        }, 'manual', 'true')

    def test_log_names_the_secret_that_supplied_each_value(self):
        result = self.assertPasses(dict(USER_NAMES, **ASC), 'manual', 'true')
        self.assertIn('P12_PASSWORD <- IOS_CERTIFICATE_PASSWORD', result.stdout)
        self.assertIn('P12_BASE64 <- IOS_DISTRIBUTION_CERTIFICATE_BASE64', result.stdout)
        self.assertIn('PROFILE_BASE64 <- IOS_PROVISIONING_PROFILE_BASE64', result.stdout)

    # -- a mode must not demand what it never reads -------------------------

    def test_unsigned_passes_with_no_secrets(self):
        self.assertPasses({}, 'unsigned', 'false', 'unsigned is a credentials-free check')

    def test_unsigned_passes_despite_a_broken_secret(self):
        """A half-entered secret must not fail the smoke test."""
        self.assertPasses({'SECRET_IOS_CERTIFICATE_PASSWORD': 'only-half-entered'},
                          'unsigned', 'false')

    def test_manual_without_upload_still_needs_the_certificate(self):
        self.assertBlocks({}, 'manual', 'false')

    # -- absence, named precisely ------------------------------------------

    def test_manual_upload_with_nothing_set_names_every_spelling(self):
        result = self.assertBlocks({}, 'manual', 'true')
        output = result.stdout + result.stderr
        for name in ('IOS_DISTRIBUTION_P12_BASE64', 'IOS_DISTRIBUTION_CERTIFICATE_BASE64',
                     'IOS_CERTIFICATE_BASE64', 'IOS_DISTRIBUTION_P12_PASSWORD',
                     'IOS_CERTIFICATE_PASSWORD', 'IOS_APP_STORE_PROFILE_BASE64',
                     'IOS_PROVISIONING_PROFILE_BASE64', 'ASC_PRIVATE_KEY_BASE64'):
            self.assertIn(name, output)
        # The message has to say where a secret goes, including the environment
        # that shadows repository-level secrets of the same name.
        self.assertIn('Environments -> testflight', output)
        self.assertIn('shadow', output)
        # And the canonical name must not appear as a bare "Not set:" line
        # above the guidance, which read like a second, unexplained fault.
        self.assertNotIn('Not set:', output)

    def test_cloud_without_upload_still_needs_the_api_key(self):
        """Cloud signing authenticates with the API key during export."""
        self.assertBlocks({}, 'cloud', 'false')

    def test_cloud_with_the_api_key_passes(self):
        self.assertPasses(dict(ASC), 'cloud', 'false')

    def test_missing_profile_only_reports_the_profile(self):
        secrets = {k: v for k, v in dict(USER_NAMES, **ASC).items()
                   if k != 'SECRET_IOS_PROVISIONING_PROFILE_BASE64'}
        result = self.assertBlocks(secrets, 'manual', 'true')
        output = result.stdout + result.stderr
        self.assertIn('PROFILE_BASE64', output)
        # Values that were supplied must not be listed as missing.
        self.assertNotIn('create the secret IOS_DISTRIBUTION_P12_BASE64', output)

    # -- present but wrong -------------------------------------------------

    def test_raw_pem_is_rejected_before_the_build(self):
        secrets = dict(USER_NAMES, **ASC)
        secrets['SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64'] = \
            '-----BEGIN PRIVATE KEY-----\nMIGT\n-----END PRIVATE KEY-----'
        result = self.assertBlocks(secrets, 'manual', 'true')
        self.assertIn('not base64', result.stderr)
        self.assertIn('IOS_DISTRIBUTION_CERTIFICATE_BASE64', result.stderr)

    def test_issuer_id_pasted_into_the_key_id_is_rejected(self):
        secrets = dict(USER_NAMES, **ASC)
        secrets['SECRET_ASC_KEY_ID'] = '69a6de7c-1111-2222-3333-444455556666'
        result = self.assertBlocks(secrets, 'manual', 'true')
        self.assertIn('alphanumeric only', result.stderr)

    def test_trailing_newline_on_the_key_id_is_repaired(self):
        secrets = dict(USER_NAMES, **ASC)
        secrets['SECRET_ASC_KEY_ID'] = '977D274A63\n'
        result = self.assertPasses(secrets, 'manual', 'true')
        self.assertIn('ASC_KEY_ID <- ASC_KEY_ID', result.stdout)

    # -- the log is public -------------------------------------------------

    def test_no_secret_value_appears_in_the_log(self):
        marker = 'SECRETVALUE0123456789'
        secrets = dict(USER_NAMES, **ASC)
        secrets['SECRET_IOS_CERTIFICATE_PASSWORD'] = marker
        secrets['SECRET_ASC_KEY_ID'] = marker
        result = self.assertPasses(secrets, 'manual', 'true')
        self.assertNotIn(marker, result.stdout)
        self.assertNotIn(marker, result.stderr)

    # -- the workflow itself -----------------------------------------------

    def test_no_step_reads_a_secret_by_a_single_hard_coded_name(self):
        """Every read must go through the resolver, or a rename silently
        reintroduces the empty-string failure."""
        text = WORKFLOW.read_text()
        secrets_used = set()
        for line in text.splitlines():
            if 'secrets.' in line:
                for token in line.split('secrets.')[1:]:
                    secrets_used.add(token.split('}')[0].strip())
        allowed = {
            'IOS_DISTRIBUTION_P12_BASE64', 'IOS_DISTRIBUTION_CERTIFICATE_BASE64',
            'IOS_CERTIFICATE_BASE64', 'IOS_DISTRIBUTION_P12_PASSWORD',
            'IOS_CERTIFICATE_PASSWORD', 'IOS_APP_STORE_PROFILE_BASE64',
            'IOS_PROVISIONING_PROFILE_BASE64', 'ASC_KEY_ID', 'ASC_ISSUER_ID',
            'ASC_PRIVATE_KEY_BASE64', 'ASC_KEY_BASE64',
        }
        self.assertEqual(secrets_used - allowed, set(),
                         'these secret names are read but not declared as supported')

    def test_the_quick_check_workflow_uses_the_same_resolver(self):
        """A second place that reads these secrets is a second place that can
        get the names wrong. It must go through signing_env.sh, and it must sit
        in the environment or the environment-scoped secrets are invisible."""
        other = ROOT / '.github' / 'workflows' / 'check-asc-key.yml'
        text = other.read_text()
        self.assertIn('signing_env_resolve', text)
        self.assertIn('environment: testflight', text)
        step = workflow_step(other, 'Resolve the App Store Connect secrets')
        self.assertIn('signing_env.sh', step['run'])
        # A raw secrets.* read outside the declared spellings would reintroduce
        # the empty-string failure in a place nobody looks.
        for line in text.splitlines():
            if 'secrets.' in line:
                token = line.split('secrets.')[1].split('}')[0].strip()
                self.assertIn(token, ('ASC_KEY_ID', 'ASC_ISSUER_ID',
                                      'ASC_PRIVATE_KEY_BASE64', 'ASC_KEY_BASE64'))

    def test_every_declared_spelling_is_used_somewhere(self):
        text = WORKFLOW.read_text()
        for name in ('IOS_DISTRIBUTION_CERTIFICATE_BASE64', 'IOS_CERTIFICATE_PASSWORD',
                     'IOS_PROVISIONING_PROFILE_BASE64', 'ASC_KEY_BASE64'):
            self.assertIn(f'secrets.{name}', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
