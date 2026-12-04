# Google Play listing – Softslide

Everything to paste into Play Console. Package name: `io.github.akrc84.softslide`.

## Before you start
- [ ] Turn on GitHub Pages so the privacy policy is online: repo **Settings → Pages → Build and deployment →
      Deploy from a branch → `main` / `/docs`**. After it deploys (a minute or two), check
      <https://akrc84.github.io/SoftSlide/privacy.html> opens.
- [ ] Check the name: search Play for "Softslide" and make sure no other app uses it.
- [ ] Have a contact email ready (Play shows it on the listing; it can be a dedicated address).

## Main store listing

**App name** (max 30): `Softslide: Cozy Slide Puzzle`

**Short description** (max 80):
```
A cozy pastel sliding puzzle. No ads, no pressure, just calm little wins.
```

**Full description** (max 4000):
```
Slide, breathe, solve. Softslide is a calm, pastel take on the classic sliding tile puzzle, made for cozy
breaks, commutes and winding down before bed.

NO ADS. NO PRESSURE. JUST PUZZLES.
There are no ads, no accounts and nothing to grind. Coins, styles and pictures are all earned by playing.

FIVE WAYS TO PLAY
• Chill – no timer, no pressure, just vibes
• Daily Puzzle – one 4×4 board, the same for everyone today. Share your stars with friends
• Picture – piece together classic paintings and storybook art, or turn your own photo into a puzzle
• Time Rush – race the clock for bonus coins
• Move Limit – make every move count

BOARDS FROM 3×3 TO 6×6
Start small and work up to the big brain 6×6. Stuck? A gentle hint shows the next tile to slide.

A GALLERY TO FILL
Collect and complete beloved vintage art: Hokusai's Great Wave, Beatrix Potter's animals, Ohara Koson's
birds and flowers, Redouté's roses and storybook scenes by Kate Greenaway, Elsa Beskow and Jessie Willcox
Smith. Level up to earn a new picture at every level up to 13.
Each new picture you solve joins your gallery.

MAKE IT YOURS
Earn coins and unlock tile styles (Strawberry Milk, Matcha Latte, Bubble Wrap, Y2K Chrome…), soft
backgrounds (Cherry Blossom, Aurora, Lavender Haze…) and sweet win effects like butterflies and confetti.

LITTLE WINS EVERY DAY
Stars for smooth solves, streaks, levels, achievements and a daily treat with a kind affirmation.

SOFTSLIDE PLUS (OPTIONAL)
Love Softslide? One small, one-time purchase supports a tiny indie game and adds cozy extras: 8
pictures (the Garden Gallery: irises, a moonlit heron, poppies, an azalea, a bouquet, a bunny, a cherry seller
and a winter gnome), 4 photo styles for your own photo puzzles (Pastel, Dreamy, Vintage, Soft Mono), two tile styles,
two backgrounds, two win effects and a supporter heart. No subscriptions, and everything else stays free.

Soft sounds and gentle haptics, all of which you can turn off. Your progress stays on your device.
```

**In-app products:** see "Softslide Plus product" below.

**Category:** Game → Puzzle  **Tags:** Puzzle, Casual, Relaxing (pick from Play's list)

**Graphics** (all in this folder):
| Asset | File | Required size |
|---|---|---|
| App icon | `assets/icon.png` | 512×512 PNG |
| Feature graphic | `store/feature-graphic.png` | 1024×500 |
| Phone screenshots | `store/screenshots/1_board.png` … `6_daily.png` | 1080×1920 (9:16), 2–8 images |

Regenerate the screenshots and feature graphic after visual changes: `python tools/make_store_art.py`.

**Contact details:** your email; website `https://akrc84.github.io/SoftSlide/` (optional).

## App content (Policy → App content)

**Privacy policy:** `https://akrc84.github.io/SoftSlide/privacy.html`

**Ads:** No, my app does not contain ads.

**App access:** All functionality is available without special access (no login).

**Target audience and content:** Ages **18 and over** (you can also tick 16–17). Don't select any age under
13: that puts the app under the stricter Families policy. "Could the app unintentionally appeal to
children?" → No (it's a general audience puzzle; the style is cozy, not childish).

**Content rating (IARC questionnaire):** Category **Game** (Puzzle). Answer **Yes** to "digital purchases"
(Softslide Plus). Answer **No** to violence, fear, sexual content, language, controlled substances, crude
humor, gambling and simulated gambling (coins are earned in-game only and never sold; there are no random
paid rewards), user interaction/chat and sharing location. Expected result: Everyone / PEGI 3, with an
"In-app purchases" notice.

**Data safety:** Softslide itself sends nothing anywhere: progress and photos stay on the device. But the
Google Play Billing Library (needed for Softslide Plus) is part of the app, and Google counts what an SDK
sends as your app's collection. It talks to the Play Store app about purchases, and it uploads diagnostic
logs about billing calls to Google (it adds the INTERNET permission for that). Google doesn't publish an
exact list, so declare it honestly rather than answering "No data collected":

- Does your app collect or share any of the required user data types? **Yes.**
- Is all user data encrypted in transit? **Yes** (Google's libraries use HTTPS).
- Account creation: **No accounts.** Data deletion: no data is held by you; answer that users can't
  request deletion from you (or link the privacy policy, which explains there's nothing stored).
- Data types to declare:

| Data type | Collected / shared | Purpose | Optional? | Ephemeral? |
|---|---|---|---|---|
| Financial info → **Purchase history** | Collected, not shared | App functionality (unlocking and restoring Softslide Plus) | Yes (only if the user buys Plus) | No |
| App info and performance → **Diagnostics** | Collected, not shared | App functionality (Google Play billing diagnostics) | No | No |

- **Don't declare** User payment info (card numbers): Google Play collects it directly and the app never
  sees it, which Google's help page explicitly exempts.
- Transfers to Google as the billing service provider count as collection, not "sharing".
- After the first AAB upload, check **App bundle explorer → Permissions** in Play Console: expect
  VIBRATE, com.android.vending.BILLING, INTERNET and ACCESS_NETWORK_STATE, and nothing else. If anything
  else shows up (a library added it), revisit these answers.

**Government apps / Financial features / Health / News:** No / None / No / No.

## Softslide Plus product (Monetize with Play → Products → One-time products)
Needs a payments (merchant) profile on your developer account, and at least one uploaded AAB that
contains the billing library (any release from now on).
- **Product ID:** `softslide_plus` (must match `PRODUCT_ID` in `billing.py`; it can never be reused)
- **Name:** Softslide Plus
- **Description:** 8 pictures (the Garden Gallery), 4 photo styles, 2 tile styles, 2 backgrounds, 2 win
  effects and a supporter heart.
- **Purchase option:** buy, one-time (non-consumable); **price €2.00** as the default, and let Play convert
  other countries' prices
- **Activate** the product. The app reads the localized price from Play.

**Testing purchases without paying:** Play Console → Settings → License testing → add your testers'
Google accounts. They see test cards ("Test card, always approves", "slow test card" for pending) in the
purchase sheet. A test purchase can be refunded in Order management to check that Plus is taken away.

## Testing before production (new personal accounts)
If your developer account is a personal account created after Nov 13, 2023, Google requires a **closed
test with at least 12 testers opted in for 14 days in a row** before you can apply for production.
1. Testing → Closed testing → create a track, upload the release AAB (see `store/RELEASE.md`).
2. Add testers by email list or Google Group; share the opt-in link.
3. Keep at least 12 opted in for 14 continuous days, and ask them to really play (Google may check).
4. Then Dashboard → Apply for production, answering the questions about your test.
