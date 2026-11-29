# GitHub Actions: iOS / TestFlight

The **iOS TestFlight** workflow runs on a GitHub-hosted Mac; you do not need to
own a Mac. It exports a Godot Xcode project, archives it, and can export and
upload a signed IPA to App Store Connect. The run is manual and does not submit
for App Review or assign testers. Apple processes an uploaded build before it
appears in TestFlight; external testing may require Beta App Review.

**Status:** Previous Xcode 26.6 builds were uploaded successfully. The workflow
now selects GitHub's `xcode-27` Apple Silicon runner and checks for Xcode 27 and
an iOS 27 SDK or later to meet Apple's April 2027 SDK requirement. **This
updated toolchain has not yet been built, signed, uploaded, or tested on a
device.** Before distributing it, run an unsigned build check, then test a signed
build on an iPhone (including cold launch, orientation, touch, and resume).
Apple processing and physical testing are separate from upload success.

## Game Center in the build

The iOS export now carries Game Center (one achievement; see
`docs/GAME_CENTER.md`). Two things must stay true or the build will link GameKit
and silently fail to report anything:

- `entitlements/game_center=true` in the iOS preset — checked by the audit,
- `[editor_plugins]` in `project.godot` loading `addons/gamecenter/plugin.cfg` —
  this is what adds `GameKit.framework` at export time.

After a successful run, confirm on the machine that built it before uploading:

```sh
unzip -o build/ios/ScopaFourRealms.ipa -d /tmp/ipa
codesign -d --entitlements :- /tmp/ipa/Payload/*.app | grep -A1 game-center
```

And on the app version in App Store Connect, **tick the Game Center checkbox** —
an upload carrying the entitlement is rejected without it.

## Recommended: cloud signing, no personal Mac

1. Have an active Apple Developer Program membership and an app record in App
   Store Connect with a registered, explicit bundle ID.
2. In [App Store Connect → Users and Access → Integrations → App Store Connect API](https://appstoreconnect.apple.com/access/integrations/api),
   enable API access if needed and create a **team API key** with permissions
   suitable for cloud-managed distribution signing and uploads. Apple states
   that Admin or Account Holder can cloud-sign by default; use an appropriately
   authorized key and check your team's access settings. Note the **Key ID** and
   **Issuer ID**, and download its `.p8` private key (Apple permits only one
   download). Do not share the private key or Apple password in chat.
3. In the GitHub repository's **Settings → Environments → testflight**, add
   these **environment variables**:

   | Name | Value |
   | --- | --- |
   | `APPLE_TEAM_ID` | 10-character Apple Developer team ID. |
   | `IOS_BUNDLE_ID` | Exact bundle ID in your App Store Connect app record. |
   | `IOS_VERSION` | Marketing version, e.g. `1.0`; already set to `1.0`. |

4. In the same environment, add these **environment secrets**:

   | Name | Value |
   | --- | --- |
   | `ASC_KEY_ID` | App Store Connect API key ID. |
   | `ASC_ISSUER_ID` | App Store Connect API issuer ID. |
   | `ASC_PRIVATE_KEY_BASE64` | Base64-encoded contents of the `.p8` file. |

   To prepare the Base64 value **on Windows**, open PowerShell and run:

   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\to\AuthKey_KEYID.p8")) | Set-Clipboard
   ```

   Paste it directly into the `ASC_PRIVATE_KEY_BASE64` GitHub secret, then clear
   your clipboard. Do not post it in chat or commit the `.p8` file. On macOS,
   `base64 -i /path/to/AuthKey_KEYID.p8 | pbcopy` does the equivalent.

Cloud signing uses an unsigned Xcode archive and asks Xcode, authenticated with
the API key, to export with automatic signing. Apple may create or update
profiles and cloud signing assets. It depends on Apple account permissions and
cloud-signing availability; if this unsigned-archive approach fails for your
account or Xcode version, use the manual signing alternative below. Cloud signing
and upload succeeded once with this app's Apple account; future runs still depend
on valid credentials and Apple processing.

## Run the workflow

1. Open **Actions → iOS TestFlight → Run workflow** and choose the branch.
2. Choose **cloud** signing. Optionally enter a positive integer build number
   greater than previous builds for that marketing version. The default is
   `run_number × 100 + run_attempt`, unique within this workflow but potentially
   lower than or colliding with builds made elsewhere.
3. Leave **Upload** off for an export-only test (just proving the project builds
   and signs), or turn it on to upload to App Store Connect / TestFlight. There is
   no option to keep the IPA: the run either uploads to Apple or discards the
   build. This is deliberate — the repository is public, so any Actions artifact
   would be broadly downloadable, and a signed IPA does not belong on a public
   shelf.
4. After an upload, wait for processing in App Store Connect → TestFlight,
   complete any required compliance questions, and assign testers there.

**unsigned** signing mode is a credentials-free Mac/Xcode archive check, not an
installable IPA and not a TestFlight build. It requires Upload to be off, and uses
a dummy team and bundle ID if the real variables are unset. It is the cheapest way
to find out whether Godot and the GDExtension produce a linkable Xcode project,
before worrying about certificates or App Store Connect.

## Alternative: manual certificate signing

Select **manual** signing if you already have an Apple Distribution certificate
with its private key and a matching App Store provisioning profile. In addition
to the variables above, add these environment secrets:

| Name | Value |
| --- | --- |
| `IOS_DISTRIBUTION_P12_BASE64` | Base64 of the password-protected `.p12` certificate and private key. |
| `IOS_DISTRIBUTION_P12_PASSWORD` | Password used to export that `.p12`. |
| `IOS_APP_STORE_PROFILE_BASE64` | Base64 of the App Store `.mobileprovision` profile. |

The three `ASC_*` secrets are also needed when uploading in manual mode. It is
possible to create a certificate and profile on Windows using OpenSSL and the
Apple Developer portal; no Mac is required for that preparation. Never commit
or share the certificate, private key, or password. Use an explicit App ID and
a distribution profile containing the matching certificate.

### Other names for the same secrets

A GitHub secret answers only to its own name. A value filed as
`IOS_CERTIFICATE_PASSWORD` is invisible to a workflow that reads
`IOS_DISTRIBUTION_P12_PASSWORD`: the secret looks configured, reads as empty, and
the run fails naming the spelling that does not exist. So that this cannot happen
silently, the workflow accepts every common spelling and the **Resolve signing and
upload secrets** step prints which name each value came from:

| Value | Accepted secret names |
| --- | --- |
| `.p12` | `IOS_DISTRIBUTION_P12_BASE64`, `IOS_DISTRIBUTION_CERTIFICATE_BASE64`, `IOS_CERTIFICATE_BASE64` |
| `.p12` password | `IOS_DISTRIBUTION_P12_PASSWORD`, `IOS_CERTIFICATE_PASSWORD` |
| Profile | `IOS_APP_STORE_PROFILE_BASE64`, `IOS_PROVISIONING_PROFILE_BASE64` |
| API key `.p8` | `ASC_PRIVATE_KEY_BASE64`, `ASC_KEY_BASE64` |

When several are set, the first name in each row wins. To add a spelling, add one
line to `tools/ci/signing_env.sh` and one to the workflow's `env:` block;
`tools/ci/test_signing_env.py` covers the rest.

That step also repairs the paste damage that has broken earlier runs, and says so
when it does: a trailing newline or a byte-order mark on a base64 value, base64
wrapped across lines by macOS `base64`, and spaces around an API key ID. A value
that is present but not valid base64 — a PEM pasted instead of base64 of the PEM,
which produced a 0-byte `.p8` and Xcode's `keyPathInvalid` exit 78 — is rejected
there, by the secret's name, before the twenty-minute build.

## Replacing the provisioning profile (after enabling Game Center)

A provisioning profile is a signed snapshot of an App ID's capabilities. It does
not gain a capability later. Enabling Game Center therefore makes every existing
profile stale, and **a wildcard profile (`top.velocedigital.*`) can never work** —
Game Center needs an explicit App ID.

Only the **manual** signing mode uses `IOS_APP_STORE_PROFILE_BASE64`. If you run
with the default `signing: cloud`, Xcode fetches a current profile for you via the
App Store Connect API key and there is nothing to replace — but the App ID must
still have Game Center enabled, and the app version must still have the Game Center
box ticked.

### 1. Create the profile

On <https://developer.apple.com/account> → **Certificates, Identifiers & Profiles**:

1. **Identifiers → App IDs →** `top.velocedigital.scopafourrealms`. Game Center is normally
   already on (it is enabled automatically for every App ID and the control is
   often greyed out). If it is genuinely off, switch it on and save.
2. **Profiles → ＋** → **App Store Connect** (distribution — *not* Ad Hoc or
   Development).
3. **App ID:** `top.velocedigital.scopafourrealms`, explicitly. Do not pick a wildcard.
4. **Certificate:** an **Apple Distribution** certificate. It must be the same one
   whose `.p12` is in `IOS_DISTRIBUTION_P12_BASE64`, or signing fails with
   *"does not match any certificates"*.

   **The name cannot tell you whether you picked the right one.** Every Apple
   Distribution certificate issued for a team is called
   `Apple Distribution: <your name> (<TEAMID>)`, so two valid certificates for the
   same team are indistinguishable on screen and indistinguishable in Xcode's
   error message. The workflow compares the certificate's fingerprint against
   the profile's `DeveloperCertificates` in *Install signing certificate and
   validate provisioning profile*, so a mismatch fails there and names the two
   ways out. To check by hand on Windows, the portal writes the certificate ID
   into the profile's Name, e.g. `FourRealms AppStore (ABC123DEFG)`, and
   **Certificates, Identifiers & Profiles → Certificates** lists that same ID
   next to the certificate whose `.p12` you exported.
5. Name it something you will recognise later, e.g.
   `FourRealms AppStore GC 2026-11`, and download the `.mobileprovision`.

No Mac is needed for this step.

### 2. Confirm the profile actually carries the entitlement

Before uploading it, check — `.mobileprovision` is a CMS-signed plist:

```sh
# macOS
security cms -D -i FourRealms.mobileprovision > profile.plist

# Linux, no Mac (what this repository's preflight does)
openssl smime -inform der -verify -noverify -in FourRealms.mobileprovision \
  -out profile.plist
```

Then:

```sh
grep -A1 'com.apple.developer.game-center' profile.plist
```

A `<true/>` under that key means it is ready. If the key is absent, the portal
still has Game Center off for the App ID or you picked a wildcard — go back to
step 1. This is the exact check `tools/ci/check_profile.py` now performs, so
uploading a profile that would fail is pointless: the preflight rejects it by name.

### 3. Replace the secret

Put the value on the clipboard as base64 of the file's **bytes**. On Windows,
write the file path out in full — a placeholder in a copy-pasted command is how
`ReadAllBytes` ends up reporting "Illegal characters in path":

```powershell
# Windows. ReadAllBytes returns bytes; do NOT use Out-File or > to save base64,
# because PowerShell 5 writes UTF-16LE and PowerShell 7 writes a UTF-8 BOM, and
# both encode to base64 that decodes to something which is not your file.
$ErrorActionPreference = 'Stop'
$f = 'C:\path\to\your\Four_Realms.mobileprovision'
if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { throw "No such file: $f" }
$b = [IO.File]::ReadAllBytes($f)
if ($b.Length -lt 1000) { throw "$f is only $($b.Length) bytes; a profile is tens of KB" }
$s = [Convert]::ToBase64String($b)
Set-Clipboard $s
$s.Length          # multiple of 4
```

**Prove the file exists before using it.** A PowerShell cmdlet that fails leaves
its output variable `$null`, and a check written against that variable then
fires and blames the wrong thing: a mistyped `.p12` path once produced
`Wrong certificate:` with no subject, because `Get-PfxCertificate` had returned
nothing at all. `$ErrorActionPreference = 'Stop'` plus a `Test-Path` first means
the message you get is about the file, which is where the mistake is.

File names are yours to choose. `VeloceDigital_Distribution.p12` and
`AstralBoom_Distribution.p12` holding the same bytes produce byte-identical
base64, and a `.p12`'s name is never read by Apple — only the certificate inside
it matters, and the workflow checks that certificate's fingerprint against the
profile.

```sh
# macOS / Linux
base64 -w0 FourRealms.mobileprovision | pbcopy   # macOS: base64 -i ... | tr -d '\n'
```

GitHub → the repository → **Settings → Secrets and variables → Actions** →
`IOS_APP_STORE_PROFILE_BASE64` → **Update** → paste the whole single-line base64 →
save. Never commit the file; `.gitignore` does not protect you from a mistake here,
so do not put it in the working tree at all.

If the value ends up under a different name, it still works — see
*Other names for the same secrets* above. The **Resolve signing and upload
secrets** step in the run log names the secret it read.

Only this one secret changes. The `.p12` and its password stay as they are **as
long as the certificate did not change**. If you had to create a new distribution
certificate (because the old one expired or was revoked), replace all three:
`IOS_DISTRIBUTION_P12_BASE64`, `IOS_DISTRIBUTION_P12_PASSWORD`, and
`IOS_APP_STORE_PROFILE_BASE64` — a profile and a certificate are a matched pair.

### 4. Re-run the workflow

Actions → **iOS TestFlight** → **Run workflow** → `signing: manual`, `upload: true`.
The *Install signing certificate and validate provisioning profile* step now runs
the entitlement preflight, so a wrong or stale profile fails there with the reason
rather than inside `xcodebuild` three steps later.

### What the old profile actually breaks

Everything works up to signing, then the export dies with a message that never
mentions Game Center:

```
Provisioning profile "..." doesn't include entitlement: com.apple.developer.game-center
```

Nothing in the app needs changing when you replace the profile — the entitlement
side is already correct in `export_presets.cfg`.

## Security and maintenance

Limit repository access and use environment protection rules as appropriate.
The workflow deletes its temporary signing files and keychain at the end of the
hosted run. It targets iOS 15 or later and downloads the official Godot 4.7.2
macOS editor and matching export templates with pinned SHA-256 checksums. It
uses GitHub's `xcode-27` Apple Silicon runner and verifies the selected Xcode and
iPhoneOS SDK are both version 27 or later. The runner's installed Xcode may
change within the major release; the check prevents a silent fallback to SDK 26.
This changes the build SDK, not the iOS 15 minimum deployment target.

Godot 4.7.2's iOS template includes a scene manifest and scene delegate, but
Xcode 27 compatibility, signing and device launch still require real testing.
To upgrade Godot, update its version and both checksums together. Runner images
and Apple's signing requirements can change; inspect failure logs rather than
assuming the build was uploaded. The workflow modifies `export_presets.cfg` only
on the runner, and uses the supplied opaque iPhone icon.

References: [Apple's scene-based lifecycle guidance](https://developer.apple.com/videos/play/wwdc2026/278/)
and [GitHub's Xcode 27 runner announcement](https://github.blog/changelog/2026-10-15-xcode-27-runner-image-generally-available/).
