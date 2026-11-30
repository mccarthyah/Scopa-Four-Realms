#!/usr/bin/env python3
"""Prove the App Store Connect key works, before using it to upload.

A 401 from `altool` says "Authentication credentials are missing or invalid" and
names nothing. It means one of: the .p8 is not a P-256 key, the .p8 is not the
key that ASC_KEY_ID names, the Issuer ID belongs to another team, or the key is
not authorized for the API. All four arrive as the same 401, after the archive
has already been built, at the end of a run.

This asks Apple directly, once, with the same token `altool` builds:

    python3 tools/ci/check_asc_key.py <AuthKey.p8> <KEY_ID> <ISSUER_ID>

Exit 0 means Apple accepted the credentials and the upload will authenticate.
Exit 1 means the message says which of the causes applies. Standard library
only, plus the `openssl` every macOS runner already has for the signature -
`cryptography` is not part of a stock python3 on GitHub's macOS images.
"""
import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = 'https://api.appstoreconnect.apple.com/v1/apps?limit=1'


def b64url(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')


def der_to_raw(der):
    """DER SEQUENCE{ INTEGER r, INTEGER s } -> 32-byte r followed by 32-byte s.

    JWT ES256 is defined over the raw r||s pair; OpenSSL emits DER. Sending DER
    produces a token that is structurally a JWT and that every parser reads,
    but whose signature never verifies - one of the silent 401s.
    """
    if not der or der[0] != 0x30:
        raise ValueError('signature is not a DER SEQUENCE')
    index = 2
    if der[1] & 0x80:
        index = 2 + (der[1] & 0x7F)
    if der[index] != 0x02:
        raise ValueError('malformed DER: expected INTEGER r')
    r_len = der[index + 1]
    r = der[index + 2:index + 2 + r_len]
    index = index + 2 + r_len
    if der[index] != 0x02:
        raise ValueError('malformed DER: expected INTEGER s')
    s_len = der[index + 1]
    s = der[index + 2:index + 2 + s_len]
    # DER prepends 0x00 when the high bit is set; the raw form is fixed width.
    r = r.lstrip(b'\x00').rjust(32, b'\x00')
    s = s.lstrip(b'\x00').rjust(32, b'\x00')
    return r + s


def sign(signing_input, key_path):
    result = subprocess.run(
        ['openssl', 'dgst', '-sha256', '-sign', key_path],
        input=signing_input, capture_output=True)
    if result.returncode != 0:
        raise ValueError('openssl could not sign with this key: '
                         + result.stderr.decode('utf-8', 'replace').strip())
    return der_to_raw(result.stdout)


def build_token(key_path, key_id, issuer_id):
    now = int(time.time())
    header = {'alg': 'ES256', 'kid': key_id, 'typ': 'JWT'}
    payload = {'iss': issuer_id, 'iat': now, 'exp': now + 600,
               'aud': 'appstoreconnect-v1'}
    signing_input = (b64url(json.dumps(header, separators=(',', ':')).encode())
                     + '.' +
                     b64url(json.dumps(payload, separators=(',', ':')).encode()))
    signature = sign(signing_input.encode(), key_path)
    return signing_input + '.' + b64url(signature)


def check_shape(key_id, issuer_id):
    if not key_id.isalnum():
        raise ValueError(f'ASC_KEY_ID is not alphanumeric: {key_id!r}. Apple key '
                         'IDs are ten letters and digits.')
    if len(key_id) != 10:
        raise ValueError(f'ASC_KEY_ID is {len(key_id)} characters; Apple key IDs '
                         'are ten.')
    parts = issuer_id.split('-')
    if len(parts) != 5 or [len(p) for p in parts] != [8, 4, 4, 4, 12]:
        raise ValueError(
            f'ASC_ISSUER_ID is not a UUID ({len(issuer_id)} characters, '
            f'{len(parts)} dash-separated group(s) instead of 5). Copy it from '
            'App Store Connect -> Users and Access -> Integrations. A truncated '
            'Issuer ID produces the same 401 as a wrong one.')


def mask(value):
    """First 8 and last 4 characters: enough to spot a wrong paste, not enough
    to be worth anything."""
    if len(value) <= 14:
        return value
    return value[:8] + '-' + '\u2026' + '-' + value[-4:]


def main():
    if len(sys.argv) != 4:
        raise SystemExit('usage: check_asc_key.py <AuthKey.p8> <KEY_ID> <ISSUER_ID>')
    key_path, key_id, issuer_id = sys.argv[1], sys.argv[2].strip(), sys.argv[3].strip()

    # The key has to parse before a token can be built, and a corrupt .p8 is a
    # cause on its own.
    parsed = subprocess.run(['openssl', 'pkey', '-in', key_path, '-noout', '-text'],
                            capture_output=True, text=True)
    if parsed.returncode != 0:
        raise SystemExit('The .p8 cannot be parsed as a private key: '
                         + parsed.stderr.strip().splitlines()[0]
                         + '. Re-download it from App Store Connect; Apple allows '
                           'the download once per key.')
    if '256 bit' not in parsed.stdout or 'prime256v1' not in parsed.stdout:
        raise SystemExit('The .p8 is not an EC P-256 key. App Store Connect keys '
                         'are ES256; a different key type cannot produce a token '
                         'Apple accepts.')

    check_shape(key_id, issuer_id)
    # The Issuer ID is not secret material but this log is published, so show
    # enough to compare against the portal and no more. A wrong issuer is
    # indistinguishable from a wrong key in Apple's 401.
    print(f'Using key {key_id} and issuer {mask(issuer_id)}.')
    token = build_token(key_path, key_id, issuer_id)
    print(f'Built a {len(token)}-character ES256 token.')

    request = urllib.request.Request(API, headers={'Authorization': f'Bearer {token}'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.loads(response.read().decode())
            apps = body.get('data', [])
            print(f'Apple accepted the token (HTTP {response.status}).')
            if apps:
                print(f'  first app visible: {apps[0]["attributes"]["name"]!r}')
            return 0
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', 'replace')[:500]
        if exc.code == 401:
            raise SystemExit(
                'Apple rejected the token (HTTP 401).\n'
                'The .p8 parses as a P-256 key and the IDs are well formed, so the\n'
                'remaining causes are:\n'
                '  1. this .p8 is not the private key for ASC_KEY_ID - the two are\n'
                '     out of step, which happens when a key was regenerated and only\n'
                '     one of the three secrets was updated; or\n'
                '  2. the Issuer ID belongs to a different team.\n'
                'Create a fresh key and set ASC_KEY_ID, ASC_ISSUER_ID and\n'
                'ASC_PRIVATE_KEY_BASE64 from that one generation, together.\n'
                f'Apple said: {detail}')
        if exc.code == 403:
            raise SystemExit(
                'Apple accepted the credentials but refused the request (HTTP 403).\n'
                f'The key is valid; its role is too low. Apple said: {detail}')
        raise SystemExit(f'Apple returned HTTP {exc.code}: {detail}')
    except urllib.error.URLError as exc:
        # Not a credential problem: do not report it as one.
        raise SystemExit(f'Could not reach Apple from this runner: {exc.reason}. '
                         'This is a network problem, not a key problem.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
