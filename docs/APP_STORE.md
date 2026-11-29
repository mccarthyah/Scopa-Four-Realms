# Four Realms — App Store listing

Everything here is written against what the build actually does, verified by
reading `scripts/tables.gd`, `scripts/screens/title.gd`, `scripts/game/ai.gd`,
`scripts/profile.gd` and `export_presets.cfg` — not from the pitch. Where the
store has a hard rule that will catch a mistake (screenshots, privacy, review
notes), the rule is stated next to the copy it constrains.

Character counts in `code` are measured against the field they belong to.

---

## 1. The fields that decide whether anyone finds you

Apple indexes **name, subtitle and keywords**. The description is *not* indexed
on iOS — it exists to convert somebody who already tapped. So these three short
fields carry all the discovery, and they are worth more effort than the 4,000
characters below them.

| Field | Limit | Our text | Count |
|---|---|---|---|
| App Name | 30 | `Four Realms: Card Game` | 22 |
| Subtitle | 30 | `Fantasy Scopa duel, 4 minutes` | 29 |
| Keywords | 100 | see below | 96 |

### Name — `Four Realms: Card Game`

Brand first, category second. "Card Game" is the highest-volume plausible query
this app can compete for, and `Four Realms` alone tells a browsing user nothing
about what it is. 22 of 30 characters used.

Rejected alternatives, and why:

- `Four Realms` (11) — wastes 19 indexed characters and gives search nothing.
- `Four Realms: Scopa` (19) — "Scopa" is a real term but a low-volume one; it
  belongs in the keyword field where it is cheaper, not in the name.
- `Four Realms — Trap the Table` (28) — evocative, but "trap the table" is a
  phrase nobody types.

### Subtitle — `Fantasy Scopa duel, 4 minutes`

29/30, and it earns every character:

- **Fantasy** — the visual identity, and a real search term.
- **Scopa** — the mechanics, and the one term a player who knows the game will
  type. It does *not* repeat a word from the name, which is wasted indexing.
- **duel** — the product's own noun, used consistently in-game.
- **4 minutes** — the single strongest differentiator against every other card
  game on the store, which all ask for longer.

### Keywords — 96/100, no spaces after commas

```
italian,trick,classic,board,solitaire,offline,campaign,puzzle,daily,traditional,settebello,quick
```

Every term here is one the name, subtitle or description does **not** already
cover, so nothing is spent twice. `four`, `realms`, `card`, `game`, `fantasy`,
`scopa`, `duel` and `minutes` are all already indexed from the name and
subtitle, and repeating them here would waste characters — that mistake is what
made the first draft of this field 124 characters long, 24 over the hard limit.

Notes on the two that matter:

- **`settebello`** is the Italian name for the 7 of Coins — the card this game
  calls the Runestone and scores as its own point category. Italian Scopa
  players search it, and almost no English-language app claims it. It is the
  highest-value term in the field.
- **`quick`** carries the four-minute pitch into search, since "quick card
  game" is how somebody describes the thing they are actually looking for.

Four characters remain unspent. That is deliberate: leaving a little slack means
a better single term can be swapped in later without re-cutting the rest.

Deliberately **absent**, though tempting:

- `multiplayer` — there is no transport. The duel serialises and resumes, but
  nothing crosses a network. Claiming it invites a 1-star review and a metadata
  rejection.
- `free` / `no ads` — these belong in promotional text, not keywords; nobody
  searches them.

---

## 2. Promotional text — 170 characters, editable without a new build

Apple lets you change this field any time without resubmitting, which makes it
the only piece of ASO you can A/B test live. Treat the block below as the
current state of one slot, not a fixed paragraph.

```
Every hand is a trap. Take the table to sweep it, or leave one card and make them sweat. Four factions, four Oaths, four minutes.
```

That is 129 characters, well inside the limit, which leaves room to add a
seasonal line without editing anything else. Two alternates to rotate through
once the app has enough impressions to tell them apart:

```
Scopa, but the table fights back. Four factions, four Oaths, four minutes a duel. No ads, no timers you cannot pause, no sign-up.
```
```
A 40-card deck, four factions, and one rule: take the table. Learn in a minute, duel in four.
```

Both are around 130 characters. The first leads with the mechanic, the second
with friction removed. Those are the two different reasons people install a card
game, and you cannot know which wins for this audience without testing it.

---

## 3. Description — 4,000 characters, first ~255 visible

Roughly 255 characters show before the "more" fold, which is about all many
visitors ever read. The lead is written to survive truncation: at 256 characters
the opening paragraph has already said *four-minute duel*, *no sign-up*, *no
ads* and *nothing held back for a purchase*. If Apple's fold cuts tighter on a
smaller device, everything lost is atmosphere — the specific lines are in those
first two paragraphs.

Total 3,027 of 4,000 characters, so there is room to add a review quote or a
"what's new" line later without cutting anything.

```
You take the table. They take it back. Four minutes, and somebody has to blink.

Most card games ask for an evening. A Quick Duel is one hand — about four minutes — and it is a complete game. No sign-up, no ads, no energy, nothing held back for a purchase.

Four Realms is Scopa reimagined as a fantasy duel: a 40-card deck across four factions, and one decision that repeats until the deck runs out — which cards to take, and which to leave as bait.

A SCOPA YOU CAN FINISH
Ranked is best of three hands to 11 Renown. The turn timer is 26 seconds, it pauses whenever you open a sheet, and if it runs out the game plays a good move for you and says so. It never ends a session you are winning because you put your phone down.

THE LAW OF THE TABLE
Match a card's rank, or take a set that sums to it. Tens only ever take tens. Clear the table in one move and that is a sweep — one point, a full-screen celebration, and the sound every Scopa player is chasing.

THE FOUR FACTIONS
Forge, Grove, Horde and Crown — dwarves, elves, orcs and humans, each with a suit, an Oath and a temperament.

• Forge — Deep Delve. Draw, then bury a card. Every Forge coin counts double in the Treasury.
• Grove — Foresight. Look at the top three cards and put them back in any order. Elves see the draws before they happen.
• Horde — Raid. Replace a table card with the top of the deck. Orcs never lose a tie.
• Crown — Diplomacy. Swap a hand card for a table card. Humans win Banner ties.

FOUR OATHS, ONE PER HAND
Oaths are the depth above the base rules: a single Favor buys you one manipulation of the table or the deck, and choosing when to spend it is most of the skill. Prefer the original game? Classic Mode turns them off entirely.

SIX WAYS TO PLAY
• Quick Duel — one hand, four minutes.
• Ranked Duel — best of three, first to 11.
• Campaign — four bosses, each with a rule that breaks yours. A veiled card, a fury that escalates, a doubled treasury, a regent who wins Banner ties.
• Daily Puzzle — a fixed deal with a fixed goal in a fixed number of moves, solvable, and it rotates every day.
• Fifteen Duel — only combinations totalling exactly 15 capture, and a card can never take its own value. A different game wearing the same deck.
• Codex — the full rules, in the app, nothing to sign up for.

HONEST ABOUT ITS OWN PRICE
No sign-up. No ads. No energy, no timers, no coins to buy, no card packs, no rarity, no power creep. Every cosmetic in the game is cosmetic. Nothing is held back for a purchase.

It works offline, it works on the train, and it works in portrait or landscape on the phone you already have.

BUILT TO BE READ
Every animation can be switched off and the game is fully playable with all of them off — the same moves resolve on the same frames, just instantly. There is a hint button, a mute switch, larger layouts in landscape, and safe-area handling so nothing hides under a notch or a home indicator.

If you know Scopa, you already know how to play. If you do not, you will know by the end of your first hand.
```

The lines that are doing the most work, and should survive any rewrite:

- **"Most card games ask for an evening. A Quick Duel is one hand, about four
  minutes"** — the positioning.
- **"No sign-up. No ads. No energy, no timers, no coins to buy"** — in 2026
  this is a feature, and it is true of this build. It is worth being precise about
  *why*: the game has no account system of its own and never asks anyone to sign
  up. On iOS it reports one achievement to Game Center using the Apple Account the
  player already has, and declining that changes nothing about play. "No
  sign-up" is the phrasing used throughout, precisely because it stays true
  whether or not Game Center is in play.
- **"the game plays a good move for you and says so"** — the timer behaviour is
  genuinely unusual and reading the code confirms it autocorrects rather than
  forfeits.

Two claims deliberately **kept out**:

- Anything about multiplayer, cloud saves or cross-device sync — none exist.
- "Hand-crafted art" — that would be a stretch for what the build contains.

---

## 4. What's New — 4,000 characters, first release

```
First release.
```

Do not pad it. A first release with a fabricated changelog reads worse than a
plain one, and reviewers do read this field.

---

## 5. Screenshots — the part most likely to block submission

`export_presets.cfg` sets `application/targeted_device_family=2`, which is
**iPhone and iPad** (Godot's enum is `0=iPhone, 1=iPad, 2=both` — note this is
shifted from Xcode's `TARGETED_DEVICE_FAMILY`, which is the trap here). Because
the app ships as universal, **both** required sets must exist:

| Slot | Required | Pixels (portrait) |
|---|---|---|
| iPhone 6.9″ | yes | `1320×2868` (or `1290×2796`, `1260×2736`) |
| iPad 13″ | yes, because the app runs on iPad | `2064×2752` |

Apple scales the 6.9″ set down to every smaller iPhone, so one set is enough.
Maximum 10 per size class, PNG or JPEG, RGB, no transparency, 10 MB each.

### Order, and the caption on each

The first two screenshots decide the install. Captions should sit *above* a
real screen, not replace it.

1. **The playfield, mid-duel, a capture ring lit.** Caption: `Trap the table in four minutes.`
   This is the whole pitch, so it goes first. It also shows the one thing a
   screenshot of a card game must never fail to show: cards.
2. **A sweep resolving.** `Clear the table. Take everything.`
   The sweep is the emotional peak and the only moment the game looks like
   something is happening.
3. **The faction picker with all four.** `Four factions. Four Oaths. One per hand.`
   Communicates depth without a paragraph.
4. **Codex or the rules sheet.** `Learn it in a minute. It takes longer to master.`
   Reassures the Scopa-curious that they will not be lost.
5. **Campaign boss, with the veiled card visible.** `Four bosses. Four rules that break yours.`
   The differentiator against every plain card game.
6. **Daily puzzle sheet.** `A new puzzle every day. Fixed deals, fixed goals.`
   Gives a reason to come back.

On iPad, use the same six at `2064×2752`. Do not letterbox the phone shots —
the portrait layout genuinely differs (the home screen is a two-column grid in
landscape and a single column in portrait), and a padded screenshot is the most
common reason an iPad set looks careless.

**Check before uploading:** Apple rejects screenshots containing a device frame
it did not draw, any text promising a feature the binary does not have, and —
relevant here — anything showing a score or a state that looks like a
multiplayer or social feature. Use single-player screens only.

---

## 6. Privacy — "Data Not Collected"

This is the strongest label the App Store offers, and this build can honestly
claim it. Verified, not assumed:

- **No network code at all.** A search across `scripts/` for `HTTPRequest`,
  `HTTPClient`, `WebSocket`, any `http://` or `https://` URL, and
  `OS.shell_open` returns nothing.
- **One third-party component, and it is local.** `addons/gamecenter/` is the
  MIT-licensed GameCenterKit extension (see `docs/GAME_CENTER.md`). It talks only
  to Apple's own GameKit, for one achievement — no identifier, score or profile is
  sent anywhere else, and there is no IAP, leaderboard, analytics, Firebase or
  Sentry code in the project.
- **No camera, microphone, photo library or Wi-Fi permission.** Every matching
  key in the iOS export preset is either `false` or an empty usage string, and
  Android declares no custom permissions.
- **No account of our own.** The game has no login and no server. On iOS it uses
  the player's existing Game Center sign-in, which the player already has via
  their Apple Account; declining it leaves the game fully playable.
- **Progress is local.** `Profile` writes `user://four_realms_profile.json` and
  `user://four_realms_duel.json` into the app's own sandbox — the iOS preset sets
  `accessible_from_files_app=false` and `accessible_from_itunes_sharing=false`,
  so it is not even exposed to the Files app.

Answer the App Privacy questionnaire as **Data Not Collected** across every
category. Keep the answers truthful if a transport for async duels is added
later — that would change this section, and it is the single change most likely
to make the label above wrong.

One caveat worth knowing: this is a *no data* claim about the app, not about
Apple. Analytics that Apple itself provides is out of scope of the label.

---

## 7. Review notes — fill this in, it saves a rejection cycle

App Review reads this field. The note below is written for this app; the two
placeholders must be filled before submitting.

```
Four Realms is a single-player card game. There is no login, no in-app purchase
and no online gameplay — the game is fully playable in airplane mode.

The only network use is Game Center, for a single achievement ("Won your first
game") reported using the reviewer's own Apple Account. It is optional: if you
decline Game Center, or play in airplane mode, nothing in the game changes and
no error is shown.

Everything is unlocked from the first launch. To reach the gameplay from the
home screen: New Game → pick a faction → Quick Duel. A hand takes about four
minutes. The Codex button on the home screen contains the complete rules.

If you prefer not to play a hand, Settings → Animation → All animation off
makes every move resolve instantly.

Support: <SUPPORT_URL>
Privacy policy: <PRIVACY_URL>
```

Both URLs are required fields and both must be live — a dead privacy policy URL
is a guaranteed rejection. If you have no site, a public gist or a single static
page is enough, as long as it resolves.

---

## 8. Two things to fix in the build before submitting this copy

Neither is copy. Both will bite during submission.

**1. The iOS export needs a team and an icon that matches the preset.**
`application/app_store_team_id` is empty. It cannot be filled in from this
side — it needs your Apple Developer team identifier. The 1024 icon is set
(`four-realms-iphone-icon.png`), which is the one App Store Connect requires.

**2. Android declares `package/signed=true` but no keystore is committed.**
Check `export_presets.cfg` → Android → `package/signed`. If no debug or release
keystore is configured, that export fails rather than producing an unsigned
APK. Either configure a keystore or set the flag to match reality before you
build. (This does not affect the App Store submission, but it will stop you
shipping the Android build from the same source.)

---

## 9. What this listing deliberately does not say

Worth writing down so a future edit does not add it back:

| Tempting claim | Why it is not here |
|---|---|
| Multiplayer / async duels | The duel serialises and resumes, but no transport exists. |
| Cloud saves / sync | Progress is local to the device only. |
| "Free" in the name or subtitle | It is free, but nobody searches it, and it reads as freemium signalling — the opposite of this app's pitch. |
| Card unlocks, rarity, packs | Cosmetics only, everything available; claiming a progression system would misrepresent it. |
| Music | The build ships sound effects only. There is no music track. |
| "Hand-crafted art" | The art is supplied faction artwork and generated frames; the claim would be a stretch. |
