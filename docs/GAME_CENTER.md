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
   - **Reference name:** `First Win` (internal only, never shown to players)
   - **Achievement ID:** `com.fourrealms.scopa.first_win` — exactly, case-sensitive.
     It must match `GameCenter.FIRST_WIN` in `scripts/game_center.gd`. The audit
     fails if the constant is not a single valid identifier, but only App Store
     Connect knows whether it exists.
   - **Point value:** `1`
   - **Hidden:** no
   - **Achievable more than once:** no
   - **Description / unearned + earned text:** player-facing, e.g.
     - Unearned: *Win your first duel.*
     - Earned: *You won your first duel. The Four Realms take notice.*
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
4. **The App ID capability needs no action.** Game Center (like In-App Purchase) is
   enabled automatically for every App ID; the portal toggle is typically
   greyed-out or absent. If you have previously *disabled* Game Center on the
   identifier, re-enable it and regenerate the provisioning profile.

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

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| No banner, no warning at all | `GameCenterKit` absent → extension not in the build, or wrong platform |
| `achievement … rejected` in the log | id missing or misspelled in App Store Connect, or achievement not yet live |
| `authentication failed` | No player signed in, sandbox account not set up, or device offline |
| Upload rejected for the entitlement | Game Center checkbox not ticked on the app version |
| Export fails to link GameKit | Editor plugin disabled — check `[editor_plugins]` in `project.godot` |

---

## Licensing

`addons/gamecenter/` is GameCenterKit 1.0.1 by Kerem Vatandas, MIT-licensed, and
includes the MIT notice for the statically linked `godot-cpp` runtime. Its
`LICENSE` is committed alongside it. This does not affect the game's own licence,
which remains all rights reserved.

The binaries are ~125 MB of static archives and are excluded from every export
filter (`addons/gamecenter/bin/*`), so they never land in a shipped package — the
`.gdextension` file stays included, which is what the iOS export uses to find them
at build time. `scripts/audit.gd` fails if that exclusion is ever dropped.
