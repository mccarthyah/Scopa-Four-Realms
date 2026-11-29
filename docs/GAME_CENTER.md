# Game Center

The game awards one Game Center achievement: **Won your first game**, earned the
first time the player wins a duel.

Nothing here is required to play. On desktop, Android, web and in the editor the
`GameCenterKit` singleton does not exist, every call in `scripts/game_center.gd`
returns immediately, and the game is unaffected.

---

## What is already done in the repo

| Piece | Where | Status |
| --- | --- | --- |
| Native extension (prebuilt) | `addons/gamecenter/` | Committed — GameCenterKit 1.0.1, MIT |
| Godot editor plugin enabled | `project.godot` → `[editor_plugins]` | Done — adds `GameKit.framework` at export |
| Game Center entitlement | `export_presets.cfg` → `entitlements/game_center=true` | Done — writes `com.apple.developer.game-center` |
| Achievement logic | `scripts/game_center.gd` (autoload) | Done — `first_win` |
| Awarded on a win | `scripts/screens/duel.gd` → `_record_match()` | Done — only for a newly recorded result |
| Replay for existing saves | `scripts/main.gd` → `_ready()` | Done — `Profile.wins > 0` awards on boot |
| Regression tests | `scripts/audit.gd` → `_test_game_center()` | Done — 8 checks, part of the 162-check suite |

Verified against the Godot 4.7.2 source: `editor/export/editor_export_platform_apple_embedded.cpp`
declares the export option `entitlements/game_center` (bool, default **false**) and
emits `<key>com.apple.developer.game-center</key><true/>` when it is set. With the
option at its default, a build links GameKit but carries no entitlement, and every
report fails at runtime.

### Why this matters more than it looks

The engine itself cannot do Game Center: Godot 4.7.2's iOS exporter contains no
GameKit or entitlement-option code of its own, and the iOS base class exposes only
haptics, vibration and alerts. Hence the extension. The two switches above are the
whole difference between "Game Center works" and "Game Center silently fails", and
neither is on by default.

---

## One-time App Store Connect setup

Do this before the first build that ships Game Center.

1. **Create the achievement.** App Store Connect → your app → **Game Center** →
   **Achievements** → **＋**. Then:
   - **Reference name / display name:** `Victory!!!` (as configured in App Store
     Connect). The reference name is internal, the display name is what players
     see; both can be renamed at any time without touching the code.
   - **Achievement ID:** `top.velocedigital.scopafourrealms.first_win` — exactly,
     case-sensitive. **This is the only field the code depends on, and renaming
     the achievement does not change it.** Leave it alone unless you also edit
     `GameCenter.FIRST_WIN`.
     The audit fails if the constant is not a single valid identifier, but only
     App Store Connect knows whether it exists.
   - **Point value:** `10` (any value works — the game sends percent complete,
     not points; the only hard limit is 1,000 total across all achievements)
   - **Hidden:** no — a hidden achievement does **not** show the completion banner,
     which is the whole player-facing point of this one
   - **Achievable more than once:** no
   - **Description / unearned + earned text:** player-facing, e.g.
     - Unearned: *Win your first duel.*
     - Earned: *Victory! You won your first duel. The Four Realms take notice.*
   - **Image:** required (1024×1024 PNG). The App Store Connect UI will not let you
     save without one.
2. **Localise it** if you ship more than English; the game is English-only today.
3. **Tick the Game Center checkbox on the app version** (App Store tab → the
   version you are submitting → Game Center). A build that carries the entitlement
   is rejected at upload without it:
   > *To submit a build with the Game Center entitlement, you must select the Game
   > Center checkbox.*
   Once a version is approved with Game Center enabled it cannot be turned off for
   that version — only for a later one. That is fine here: this is a first release.
4. **The App ID capability needs no action, but the *profile* does.** Game Center
   (like In-App Purchase) is enabled automatically for every App ID; the portal
   toggle is typically greyed-out or absent, so there is nothing to switch on.
   What is *not* automatic: an App Store distribution profile generated **before**
   Game Center was on the App ID does not carry the entitlement, and signing the
   export fails. Regenerate the profile after this change lands and update
   `IOS_APP_STORE_PROFILE_BASE64`. See *The errors you will actually see* below.

There are no leaderboards, no multiplayer, no saved games and no `GKAccessPoint` in
this integration, so nothing else to configure.

---

## Verifying a build before upload

Entitlement present in the exported app:

```sh
unzip -o build/ios/FourRealms.ipa -d /tmp/ipa
codesign -d --entitlements :- /tmp/ipa/Payload/*.app
```

Expect `com.apple.developer.game-center` → `true`. **Absent means the export
preset flag did not apply** — check that `entitlements/game_center=true` is still
in the iOS preset and that the build actually used that preset.

GameKit actually linked:

```sh
otool -L /tmp/ipa/Payload/*.app/FourRealms | grep -i gamekit
```

Functionally, on a physical device with a sandbox Apple ID signed in
(Settings → Game Center), win a duel: the Game Center completion banner appears.
The simulator can authenticate but reporting is unreliable; test on device.

To confirm the achievement appears in the UI, `GameCenterKit` also exposes
`show_achievements()` — not wired to a button, because the game has no Game Center
screen and adding one is out of scope for a single achievement.

---

## The errors you will actually see

These are the concrete failures, in the order you are likely to hit them. Each one
is a real error string with a specific cause — not a guess.

### 1. Export or signing fails, and the message does not mention Game Center

```
Provisioning profile "..." doesn't include the com.apple.developer.game-center entitlement.
```

or, from `xcodebuild`:

```
error: Provisioning profile ... doesn't include entitlement: com.apple.developer.game-center
```

**Cause.** The iOS export now writes that entitlement into the app. Your
`IOS_APP_STORE_PROFILE_BASE64` secret holds a profile generated when the App ID had
no Game Center. A profile is a signed snapshot of the App ID's capabilities — it
does not gain a capability retroactively.

**Fix.** In the Apple Developer portal: Certificates, Identifiers & Profiles → the
App ID → confirm Game Center is enabled → Profiles → generate a **new** App Store
distribution profile for that App ID → base64 it into
`IOS_APP_STORE_PROFILE_BASE64`. The `check_profile.py` preflight now fails on this
by name before Xcode is reached, so you will see it as a red step, not a signing
error.

A **wildcard** App ID (`top.velocedigital.*`) can never carry this entitlement. The
profile has to be for `top.velocedigital.scopafourrealms` exactly.

### 2. Upload rejected: "you must select the Game Center checkbox"

The binary carries the entitlement; the *app version* does not have Game Center
ticked. App Store Connect → your app → the version → Game Center → tick it.

### 3. Runtime: `GameCenterKit` is not available

`Engine.has_singleton("GameCenterKit")` is false, so `scripts/game_center.gd` does
nothing at all — silently, by design. Check, in order:

- You are running an **iOS build**, not the editor. The singleton never exists in
  the editor, and there is no macOS equivalent on an iOS-only run.
- `[editor_plugins]` in `project.godot` loads `res://addons/gamecenter/plugin.cfg`.
  Without it the export never adds `GameKit.framework`. This is the most likely
  cause, because it is a project setting and not part of the app.
- `addons/gamecenter/gamecenter.gdextension` is present in the exported app, with
  `compatibility_minimum = "4.5"` satisfied by 4.7.2.

### 4. Runtime log: `authentication failed`

The extension reports a failure via `authenticated(false, error)`. The game logs a
warning and stops trying — it does not retry and does not interrupt play. Causes,
most common first:

- No Apple Account signed in under Settings → Game Center on that device.
- Sandbox account not set up; see Apple's *Authenticating a player*.
- Game Center not enabled for the App ID, so the entitlement means nothing.

Note the state you are in when this happens: the achievement is **queued, not
lost**, if it was earned before sign-in. It flushes on the next successful
authentication.

### 5. Runtime log: `achievement ... rejected`

GameKit reached the server and refused the id. Almost always one of:

- `top.velocedigital.scopafourrealms.first_win` does not exist in App Store
  Connect, or still shows **Prepare for Submission** rather than being live. A
  draft achievement is not visible to GameKit, so the report is refused.
- Case or spelling differs. Ids are case-sensitive; the game sends the constant in
  `scripts/game_center.gd`, which the audit checks is a single valid identifier,
  but only App Store Connect knows whether it exists.
- Point value or image is missing, so the achievement never saved.

### 6. Achievement reports fine but no banner appears

`showsCompletionBanner` is not controlled by the game — GameKit draws the banner.
If a report succeeds and nothing shows, the achievement was **already earned** for
that player. Game Center shows the banner once per achievement per account, so
after the first award, re-earning is silent. Reset it for testing with
`reset_achievements` in Apple's *Manage Game Progress* tooling, or a new sandbox
account.

## What is deliberately not covered

- **No Game Center button in the game.** One achievement does not justify a menu
  entry; the native banner is the whole player-facing surface.
- **No leaderboards.** Ranked mode is local-only; a global leaderboard needs
  server-side validation to be worth anything, and there is no server.
- **Puzzles do not count** toward `first_win`. A puzzle is a fixed deal, not an
  opponent, so clearing one is not "winning a game".
- **No retry on rejection.** A rejected id means the App Store Connect definition
  is missing or misspelled. It is logged once via `push_warning` and dropped;
  retrying would just burn battery.

---

## A note on Apple's "Initialize the local player"

Apple's guidance is to authenticate at launch, on the shared `GKLocalPlayer`,
before any other GameKit call — not behind a menu. `scripts/game_center.gd` does
that: `_ready()` resolves the singleton, connects `authenticated`, and calls
`authenticate()` immediately. It is an autoload, so this runs once at boot.

Two parts of that article do not apply here and are worth being explicit about:

- **GameKit bundle file / Game Progress Manager.** These are Xcode-side tools for
  authoring and testing configuration. A Godot project exports to an Xcode
  project and has no `.gchbundle` in source, so achievements are defined in App
  Store Connect directly. Game Progress Manager still works for testing against
  the exported build if you open it in Xcode.
- **Game Center is not an authentication service.** Apple says so explicitly, and
  this game treats it that way: the player's identity is never used, never stored,
  and never sent anywhere. The only thing that leaves the device is "this Apple
  Account completed achievement X". Declining sign-in costs the player nothing but
  the banner.

## Licensing

`addons/gamecenter/` is GameCenterKit 1.0.1 by Kerem Vatandas, MIT-licensed, and
includes the MIT notice for the statically linked `godot-cpp` runtime. Its
`LICENSE` is committed alongside it. This does not affect the game's own licence,
which remains all rights reserved.

The binaries are ~125 MB of static archives and are excluded from every export
filter (`addons/gamecenter/bin/*`), so they never land in a shipped package — the
`.gdextension` file stays included, which is what the iOS export uses to find them
at build time. `scripts/audit.gd` fails if that exclusion is ever dropped.
