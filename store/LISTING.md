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

NO ADS. NO PAYMENTS. JUST PUZZLES.
Everything in Softslide is earned by playing. There are no ads, no in-app purchases and no accounts.

FIVE WAYS TO PLAY
• Chill – no timer, no pressure, just vibes
• Daily Puzzle – one 4×4 board, the same for everyone today. Share your stars with friends
• Picture – piece together dreamy pictures, or turn your own photo into a puzzle
• Time Rush – race the clock for bonus coins
• Move Limit – make every move count

BOARDS FROM 3×3 TO 6×6
Start small and work up to the big brain 6×6. Stuck? A gentle hint shows the next tile to slide.

A GALLERY TO FILL
Collect and complete pretty pictures: sunsets, a sleepy moon, cherry blossoms, a happy kitty and more.
Each new picture you solve joins your gallery.

MAKE IT YOURS
Earn coins and unlock tile styles (Strawberry Milk, Matcha Latte, Bubble Wrap, Y2K Chrome…), soft
backgrounds (Cherry Blossom, Aurora, Lavender Haze…) and sweet win effects like butterflies and confetti.

LITTLE WINS EVERY DAY
Stars for smooth solves, streaks, levels, achievements and a daily treat with a kind affirmation.

Soft sounds and gentle haptics, all of which you can turn off. Your progress stays on your device.
```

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

**Content rating (IARC questionnaire):** Category **Game** (Puzzle). Answer **No** to violence, fear, sexual
content, language, controlled substances, crude humor, gambling and simulated gambling (coins are earned
in-game only, there are no random paid rewards), user interaction/chat, sharing location, and digital
purchases. Expected result: Everyone / PEGI 3.

**Data safety:**
- Does your app collect or share any of the required user data types? **No.**
  (Progress and the chosen photo stay on the device and are never sent anywhere. On-device processing
  doesn't count as collection.)
- Is all user data encrypted in transit? Not applicable (no data leaves the device).
- Account deletion: not applicable (no accounts).

**Government apps / Financial features / Health / News:** No / None / No / No.

## Testing before production (new personal accounts)
If your developer account is a personal account created after Nov 13, 2023, Google requires a **closed
test with at least 12 testers opted in for 14 days in a row** before you can apply for production.
1. Testing → Closed testing → create a track, upload the release AAB (see `store/RELEASE.md`).
2. Add testers by email list or Google Group; share the opt-in link.
3. Keep at least 12 opted in for 14 continuous days, and ask them to really play (Google may check).
4. Then Dashboard → Apply for production, answering the questions about your test.
