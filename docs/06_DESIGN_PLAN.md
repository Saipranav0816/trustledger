# 06 — DESIGN PLAN: warm, clean, phone-friendly look

> Status: **APPROVED and BUILT** (Wed 9 Dec 2026, ~12:30 PM IST). The live stylesheet is `app/static/theme.css`, with fonts in `app/static/fonts/`. `docs/design/` keeps the original static preview.
> Preview files: `docs/design/` (open `home.html`, `need.html`, `today.html`, `tracker.html`, `wall.html`, `parts.html` in a browser; resize the window to phone width to see the phone layout). The proposed stylesheet is `docs/design/theme.css`.
> Rule for the restyle: **only templates and CSS change**. No routes, services, ledger, tests or add-on logic are touched, so the 5-step flow cannot break.

## 1. The feeling we want
The team's brief: neat, clean, stylish, warm and welcoming; buttons that look good; works on phones.

- **Warm, not corporate.** Use a cream background instead of stark white, with terracotta (a burnt clay orange) and saffron as the main colours. It feels like a village courtyard, not a bank.
- **Calm and trustworthy.** Lots of space, rounded cards, one clear main button per screen.
- **Proof stays visible.** Ledger hashes, green "verified" ticks and the traffic lights stay, but they become soft badges instead of harsh black boxes.
- **Phone first.** Field coordinators and most donors use phones, so every page is designed for a 360–430 px screen first, then widened for laptops.

## 2. Colours (with contrast checked)
All text pairs meet WCAG AA (4.5:1 for normal text, 3:1 for big text and field borders). The ratios were calculated.

| Role | Name | Hex | Used for | Contrast |
| --- | --- | --- | --- | --- |
| Page background | Cream | `#FFF8F0` | every page | — |
| Section tint | Sand | `#F6EBDD` | table headers, hover, quiet blocks | — |
| Card | White | `#FFFFFF` | cards, inputs | — |
| Text | Ink (warm brown-black) | `#2B2118` | body text | 14.95 on cream |
| Secondary text | Muted | `#6B5B4D` | hints, dates | 6.17 on cream |
| Lines | Line | `#E8D9C7` | card borders, dividers | decorative |
| Field border | Field | `#9C7E63` | input borders | 3.57 on cream (≥ 3 for UI parts) |
| **Primary** | Terracotta | `#B84A1A` | main buttons, links, active tab | white text 5.21; as text on cream 4.94 |
| Primary hover | Deep terracotta | `#97400F` | hover / pressed | white text 6.87 |
| Primary tint | Peach | `#FCEBD9` | selected chip, info badge, hero glow | ink on it 13.52 |
| Accent | Saffron | `#F4A23A` | progress bars, focus ring, ₹ coin, Live Wall | ink on it 7.56 (never white text on it) |
| Verified | Deep green | `#2F7D4F` / text `#256B42` on `#E3F1E8` | "Verified & closed", "Ledger intact", success button | 5.04 / 5.52 |
| Look first (amber) | | text `#8A5300` on `#FFF1D6` | amber traffic light | 5.67 |
| Weak proof (yellow) | | text `#725A00` on `#FFF6C7` | yellow flags | 6.06 |
| Blocked (red) | | text `#B42318` on `#FDE7E4`; white on `#B42318` | red flags, reject, errors | 5.55 / 6.57 |
| Hash | | text `#5A4B3E` on `#F3ECE3` | ledger hashes, codes | 7.14 |
| Live Wall | Night | bg `#1E1712`, text `#FFF8F0`, accent saffron | projector page only | 16.8 / 8.49 |

The red / amber / yellow / green meanings stay exactly as they are today. Colour is never the only signal: every badge also has a word and a ✓ or ✗.

## 3. Type
- **Headings:** Poppins 600–700 (friendly, round).
- **Body and buttons:** Inter 400–600 (very readable on phones).
- **Hashes, codes, IDs:** JetBrains Mono 400.
- All three fonts are free (SIL Open Font License) and are **bundled with the app** (`app/static/fonts/`), so they work offline at the venue. Kannada and Hindi text uses the phone's Noto Sans Kannada / Devanagari.
- Sizes: body 16 px (never smaller on inputs, so phones don't zoom in); small 14; tiny 12; H1 26 → 40 px; H2 20 → 26 px; H3 18 px. Money uses tabular numbers so amounts line up.

## 4. Spacing and layout
- **8 px spacing scale:** 4, 8, 12, 16, 24, 32, 48, 64. Nothing uses odd values.
- **Max widths:** 1120 px for normal pages; 720 px for forms, receipts and login.
- **Page side padding:** 16 px on phones, 24 px from 768 px up.
- **Section gaps:** 32 px on phones, 48 px on desktop. Cards have 24 px inside padding.
- **Corners:** 8 px (small), 12 px (inputs, tables), 20 px (cards), fully round pills for buttons and badges.
- **Shadows:** one soft warm shadow on cards, a stronger one on hover. No hard black borders.
- **Breakpoints:** phone < 640 · large phone/tablet 640–899 · laptop 900–1279 · wide ≥ 1280. The top menu appears at 900 px; below that the bottom tab bar is used.

## 5. Buttons (the team asked that they all look good)
| Kind | Looks like | Use for |
| --- | --- | --- |
| **Primary** | Filled terracotta pill, white text, small darker "lip" underneath | The one main action on a screen: Give now, Post need, Approve, Record purchase |
| **Secondary** | White pill with a terracotta outline | Second action: View trail, Open proof, amount chips |
| **Ghost** | Text only, sand background on hover | Cancel, "See all →", back links |
| **Success** | Filled green pill | Verify & close, Close all clean |
| **Danger** | White pill with red outline | Reject, Send back, Problem found |

- **Sizes:** small 36 px tall (44 px on phones), normal 44 px, large 52 px. Every tap target is at least 44 × 44 px.
- **States:** hover darkens; pressed moves down 1 px; keyboard focus shows a 3 px saffron ring; disabled is 45% faded with a "not allowed" cursor and a reason shown next to it. Buttons that submit show "Saving…" and disable themselves to stop double clicks.
- **Width:** main buttons go full width on phones (easy to hit with a thumb) and shrink to fit on desktop.
- Icons are used only where they add meaning (🎤, ✓, ₹, WhatsApp logo), always next to a word.

## 6. Building blocks
- **Cards:** white, 20 px corners, soft shadow. A whole need card is one big tap area.
- **Badges:** small pills for state (Pending, Open, Funding, Bought, Proof submitted, Verified & closed, Rejected) and flags.
- **Progress bar:** a saffron → terracotta bar for "₹2,000 of ₹6,000"; green when closed.
- **Forms:** labels above fields, 48 px tall inputs, a peach glow on focus, help text below in muted brown, errors in red below the field (not only at the top). The phone keyboard matches the field (number pad for amounts and phones).
- **Tables become cards on phones:** below 768 px each table row becomes a small card with "label: value" lines (`data-label`). Short item lists on phones become one line each: "Solar lamp · 3 × ₹1,200 = ₹3,600".
- **Hashes:** monospace chip, shortened to the first 8–12 characters with the full value on tap or hover and a copy button.
- **Empty states:** a friendly line and one button ("No needs yet. Post the first one").
- **Messages (flash):** rounded banner at the top with ✓ (green) or ! (red) that can be closed.
- **Motion:** small and gentle (cards lift 2 px on hover, the Live Wall gift "pops"). It is switched off for people who set "reduce motion" on their phone.

## 7. Navigation
- **Desktop (≥ 900 px):** a sticky cream top bar: logo · links for the user's role · 🔔 · name + role badge · Log out. The current page is highlighted with a peach pill.
- **Phone (< 900 px):** a compact top bar (logo, 🔔, avatar) and a **bottom tab bar** with 5 big tabs per role, reachable with a thumb:

| Role | Tab 1 | Tab 2 | Tab 3 | Tab 4 | Tab 5 |
| --- | --- | --- | --- | --- | --- |
| Public | Home | Needs | Dashboard | Ledger | Log in |
| Donor | Home | Needs | My gifts | My impact | More (trust score, ledger, 80G details, log out) |
| Coordinator | Post need | Deliver | My needs | Items | More (SMS inbox, ledger, log out) |
| Admin | Today | Needs | Stock | Ledger | More (items, witnesses, tax, concerns, signatures, Live Wall, tamper demo, log out) |

"More" opens a bottom sheet listing the rest. Add-on links (`register_nav`) go into "More" automatically, so add-ons keep working.

## 8. Page by page
Every page uses the blocks above. The **highlighted** pages are the ones judges see most.

| Page | Phone layout | Desktop layout |
| --- | --- | --- |
| **Home** `home.html` | Hero line "Give to one real family. See exactly where it goes.", two full-width buttons, Trust Score card (3 stats in a row), the 5 steps as a vertical list, then need cards one per row | Hero on the left with the Trust Score card on the right; 5 steps in one row; need cards 3 per row |
| **Needs list** `needs.html` | Filter chips (Open / Closed / All) that scroll sideways; need cards with progress bars | 3-column card grid with filters on top |
| **Need page** `case.html` | Title, badges, story, item list (one line per item), then a give box with amount chips and a full-width "Give ₹… now"; then proof, concerns, thank-you; WhatsApp button | Two columns: story, items and proof on the left; **sticky give box** on the right |
| Post a need `coordinator.html` (+ voice, items, fair price) | 🎤 voice card at the top (big mic button), then fields one per row, item rows as small cards with "+ add item", fair-price box under the items, full-width Post button | Form on the left (720 px), "My needs" list on the right |
| Deliver `deliver.html` | Big step-by-step wizard: 1 Photo (opens the camera) → 2 Who confirms (phone / witness / paper) → 3 Code → 4 Thank-you. One step per screen with a progress dots row | Same steps as a single page in a card column |
| **Admin Today** `admin.html` | Greeting, "Close all clean" full width, traffic-light legend chips, then each task as a card with a coloured left edge, its checks as badges and its buttons at the bottom | Task rows in 3 columns (what · checks · actions), legend and batch buttons in the header |
| Review proof `review.html` | Photo first (tap to zoom), then bill, then checks list, then Verify & close / Send back as full-width buttons | Photo and bill side by side, checks and actions on the right |
| Purchase `purchase.html` | Pre-filled form, invoice upload as a big drop/camera area | Form with a live "unspent money" card on the side |
| Stock `stock.html` | Batches as cards (item, in/out, left) | Table |
| **Receipt** `receipt.html` (+ QR, 80G, WhatsApp, tracker) | Amount large at the top, Contribution ID chip, QR card, buttons stacked: Watch my rupee travel · Follow my rupee · 80G receipt · Share | Printable receipt card (720 px) with the QR on the right |
| **Rupee tracker** `track.html` / trail top | Map 260 px tall, then the 4 stops as a vertical timeline with ✓/next badges, proof links and hash chips | Map full width, 4 stops as 4 columns underneath, Replay and Share buttons |
| Trail `trail.html` | Vertical timeline with icons per step, "Your donation" highlighted in peach | Same, with the delivery photo beside it |
| Ledger `ledger.html` | Verify button at the top; each entry as a card (seq, event, time, short hash) | Table with a sticky Verify bar; a broken entry is highlighted red |
| Dashboard `dashboard.html` | Stat tiles 2 per row, map, recent closures | 4 stat tiles, map and lists side by side |
| My donations / My impact / Trust score | Cards and stat tiles; the share card stays as it is | 2–3 column grids |
| Login / Register | Centered card, one column, big inputs, demo-login chips under the form for the demo | Same card with a warm illustration panel on the left |
| Items `catalog.html` | Item cards with price; "Propose new item" as a bottom card | Table + side form |
| Witnesses, SMS inbox, Concerns admin, Signatures, Tax (80G), Tamper demo | Cards on phone, tables on desktop (the table-to-card rule) | Tables |
| 80G receipt `tax_receipt.html` | Printable card; the SAMPLE bar in amber | Same; print style removes the menus |
| **Live Wall** `wall.html` | Not for phones (projector only) | **Dark projector mode**: night background, saffron accents, huge QR on the left, map in the middle with dark-tinted tiles, giant counters and gift cards on the right that "pop" in saffron |
| Live Wall give page `wall_give.html` | Built for phones: need card, first-name field, one huge "Give ₹100" button | Centered 480 px card |
| Demo payment `demo_checkout.html` | Looks like a real payment sheet but with a clear "DEMO · no real money" ribbon; big Success / Failure buttons | Centered card |
| Error pages | Friendly message and a "Go home" button | Same |

## 9. How the restyle will be done (after approval)
1. Copy the fonts into `app/static/fonts/` and `theme.css` into `app/static/`. Link it from `base.html`. Keep the prebuilt Tailwind file for layout helpers and rebuild it.
2. Rewrite `base.html` (top bar, bottom tab bar, flash banner, footer). Role tabs come from the existing `nav_for()` data, so no logic changes.
3. Restyle templates page by page in the order of the table above (judge pages first), swapping class names only. Form field names, URLs and buttons' `name`/`value` stay identical.
4. Add `data-label` to table cells for the phone card view.
5. Live Wall gets the dark theme; the map uses a CSS filter to darken the OpenStreetMap tiles (no paid tiles).
6. Re-take screenshots of every page at 390 px and 1280 px for the team to review.

Estimated effort: about half a day of template work. Because no Python logic changes, the existing tests should keep passing; per the team's rule they are run only after the whole build is complete.

## 10. Questions for the team
- Is terracotta + saffron the right warmth, or would you prefer a softer green-led palette?
- Is the app name and logo staying "TrustLedger" with the saffron-to-terracotta tile?
- Should Kannada / Hindi labels for buttons be added now (a language switch), or later?

## 11. As built (9 Dec)
- `app/static/theme.css` holds the tokens and components above, plus an "app layer" that restyles the older class names every template uses (`.btn`, `.btn-ghost`, `.card`, `.input`, `.label`, `table.audit`, `.pill`, `.ok`, `.bad`, `.hash`, hard black borders). Pages that were not rewritten, including all add-on pages, still get the warm look.
- `base.html`: sticky top bar. It shows the 5 most useful links for the role (ordered per role), puts the rest under "More ▾", has the 🔔 and a round avatar. Phones get a bottom tab bar with 4 role tabs plus a "More" sheet, and a footer. A small script turns every `table.audit` into label/value cards on phones and shows "Working…" on submit buttons to stop double taps.
- Rewritten for clarity: home (hero, 5 steps, live numbers, Trust Score, featured needs), needs, need page (status banner "Where it stands", who it helps, what the money buys, proof, give box that is sticky on desktop and first on phones, ledger folded away), login (demo-account buttons that fill the form), sign up, demo payment, receipt ("Thank you"), Today (greeting, legend chips, colour-edged task cards), post a need (ready-to-deliver card, phone-friendly item rows), Live Wall (dark projector mode, darkened map tiles).
- Every other page got an eyebrow line, a clearer title and a one-line explanation.
- The only Python changes are presentation: `pages.py` passes 3 featured needs to home, and add-on slot HTML (dashboard tiles, Trust Score card, flag and concern banners, 🔔) uses the new classes.


## 12. Livelier look (9 Dec, team asked for "less plain, more colour, pictures and motion")

As built. It uses CSS and inline SVG only, with no libraries and no outside images, so there are no licence questions and it works offline.
- **Files:**
  - `app/static/life.css`: backgrounds, patterns, motion
  - `app/static/life.js`: reveal on scroll, count-up, ripple (1 KB)
  - `app/core/templates/_art.html`: hand-drawn SVG illustrations as Jinja macros
- **Background:**
  - a faint kolam dot-and-petal pattern over the cream
  - two large soft peach/terracotta light blobs that drift slowly
- **Illustrations:**
  - **hero scene:** a donor's phone, a ₹ coin travelling along a dotted road past the shop to a family's home; sun rays turn, clouds drift, trees sway, windows glow, hearts rise, a rangoli spins at the door
  - **hands holding a ₹ heart:** on the login and give pages
  - **empty basket:** for empty lists
  - **kolam motifs:** spinning slowly in the hero and in the corner of every page header
- **Page headers:** now a warm gradient band with a kolam in the corner.
- **Section titles:** get a small rangoli bullet.
- **Footer:** gets a wavy kolam border.
- **Need cards:** an item icon (📚 🍚 🛏️ 💊 💡 🧵…) and a moving saffron top strip.
- **Motion:**
  - cards, steps, stats and tasks fade and slide in as you scroll
  - money and counts count up
  - progress bars fill in and shimmer
  - step numbers pulse one after another
  - buttons lift with a shine on hover and ripple where you tap
  - the logo dot pulses
- **Light on phones:** smaller blur and no hero kolams on phones. With "reduce motion" on the device, all animation stops and SVG animations are paused. Without JavaScript, everything is simply visible.
- Screens: project files `trustledger/design/lively/`.
