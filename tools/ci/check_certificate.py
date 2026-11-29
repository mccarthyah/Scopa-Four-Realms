#!/usr/bin/env python3
"""Check that the .p12 certificate is one the provisioning profile permits.

A provisioning profile names the certificates it accepts in
`DeveloperCertificates`, as DER blobs. If the certificate imported from the .p12
is not among them, `xcodebuild` fails during the archive with

    Provisioning profile "..." doesn't include signing certificate
    "Apple Distribution: ..." (XXXXXXXXXX)

which reads like a problem with the certificate, or the profile, or signing in
general, and says nothing about the actual mismatch. Worse, when a team has two
distribution certificates the names are identical - every Apple Distribution
certificate for a team is called "Apple Distribution: <name> (<TEAMID>)" - so
nothing in the message distinguishes "wrong certificate" from "correct
certificate, something else broken".

This compares SHA-1 (and SHA-256) fingerprints and names the fix. It uses only
the standard library and reads the identity list that `security find-identity`
prints, so it works wherever that command does and needs nothing installed.

Usage:
    security find-identity -v -p codesigning <keychain> > identities.txt
    check_certificate.py profile.plist identities.txt
    security find-identity -v -p codesigning <keychain> | check_certificate.py profile.plist
"""
import hashlib
import plistlib
import re
import sys

# `security find-identity` prints the certificate fingerprint as 40 hex digits
# (SHA-1). Match 64 too, in case a future version prints SHA-256: a 40-digit
# pattern inside a 64-digit string will not match, because the word boundaries
# fail against the surrounding hex characters.
FINGERPRINT = re.compile(r'\b(?:[0-9A-Fa-f]{40}|[0-9A-Fa-f]{64})\b')


def fingerprints_of(der):
    return {hashlib.sha1(der).hexdigest().lower(),
            hashlib.sha256(der).hexdigest().lower()}


def main():
    if len(sys.argv) < 2:
        raise SystemExit('usage: check_certificate.py <profile.plist> [identities.txt]')
    profile_path = sys.argv[1]
    if len(sys.argv) > 2:
        with open(sys.argv[2], 'r', encoding='utf-8', errors='replace') as f:
            identities = f.read()
    else:
        identities = sys.stdin.read()

    with open(profile_path, 'rb') as f:
        profile = plistlib.load(f)

    certificates = profile.get('DeveloperCertificates') or []
    if not certificates:
        raise SystemExit(
            'Provisioning profile lists no DeveloperCertificates, so no certificate can '
            'sign with it. Regenerate the profile in the Apple Developer portal with a '
            'certificate selected.')

    allowed = set()
    for der in certificates:
        allowed |= fingerprints_of(der)

    present = {match.group(0).lower() for match in FINGERPRINT.finditer(identities)}
    if not present:
        raise SystemExit(
            'security find-identity reported no signing identities, so no certificate and '
            'private key pair was imported. Two causes, and they are worth telling apart:\n'
            '  1. the .p12 password is wrong - a wrong password makes `security import`\n'
            '     fail with "Mac verify error" or a pkcs12 MAC error and import nothing.\n'
            '     Check IOS_DISTRIBUTION_P12_PASSWORD / IOS_CERTIFICATE_PASSWORD.\n'
            '  2. the .p12 contains the certificate but not its private key. A p12\n'
            '     exported without the key imports a certificate that cannot sign, and\n'
            '     find-identity does not list it. Re-export with the private key included.')

    if not (allowed & present):
        profile_uuid = profile.get('UUID', 'this profile')
        raise SystemExit(
            'The certificate in the .p12 is not one this provisioning profile authorises.\n'
            f'  profile {profile_uuid} accepts {len(certificates)} certificate(s)\n'
            '  the keychain imported a different one\n'
            'Every Apple Distribution certificate for a team has the same name, so a\n'
            'matching name proves nothing. Two ways to fix it:\n'
            '  1. export a .p12 from the certificate this profile was created against\n'
            '     (Developer portal -> Certificates, Identifiers & Profiles ->\n'
            '     Profiles -> this profile -> Edit lists it), or\n'
            '  2. regenerate the profile against the certificate you already have.')

    matched = len(allowed & present)
    print(f'Signing certificate matches the provisioning profile '
          f'({matched} of {len(certificates)} authorised certificate(s) present).')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, plistlib.InvalidFileException) as exc:
        raise SystemExit(str(exc))
