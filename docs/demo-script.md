# PaniPala — 2-minute demo video script

The video shows one irrigation morning at Rahim Mia's pump, using the seeded demo data and mock Applink. Every
click, number and SMS command is listed below, so the demo runs without editing any data.

> The proposal's Appendix F (`docs/PaniPala-proposal.md`) is not in the repo yet. This plan follows the
> product flow in `docs/MASTER_PROMPT.md`. If Appendix F differs, change the order of the scenes, not the data.

## Before recording (5 minutes)

1. **Seed on the morning of the recording**, any time after 08:12 (Asia/Dhaka):
   ```powershell
   cd backend
   python manage.py seed_demo --reset
   ```
   The output lists today's bookings with their codes. Write down two of them:

   | What | Where in the output | Example |
   |---|---|---|
   | Karim's confirmed turn (plot "দক্ষিণ জমি") | `slot N HH:MM: Karim (confirmed) code XXXX` | `slot 3 10:00 … code R8RV` |
   | Salma's request | `Salma Begum (requested)` | `slot 4 12:00` |

   If you seed after 17:30 (too late in the last slot of the day), Karim's turn moves to tomorrow and can't be
   started today. Seed again on the morning of the recording.
2. Start the backend (`python manage.py runserver`) and the frontend (`npm run dev`). Don't run
   `run_jobs --loop` during the take: the video doesn't need it, and it would add extra SMS to the inbox.
3. **Open three windows side by side.** The two logins need separate browser storage, so use a normal window
   and a private one:

   | Window | Browser mode | Open | Log in as |
   |---|---|---|---|
   | **A — Owner** (left) | normal | http://localhost:5173/login | `01912000001` (Rahim Mia), code `123456` |
   | **B — Farmer** (middle) | InPrivate / Incognito | http://localhost:5173/login | `01912000002` (Karim), code `123456` |
   | **C — SMS** (right, narrow) | normal | http://localhost:5173/dev/sms | (no login) |

   Log in to A now. Leave B on the login screen, because scene 1 shows the login.
4. Use phone width (about 400 px) for A and B so they look like phones. Bangla is the default language.

## Script (about 2:00)

| Time | Window | Do | The viewer sees / you say |
|---|---|---|---|
| 0:00–0:10 | A | Show the owner home (হোম). | "Rahim Mia runs a shallow pump in Sherpur, Bogura. Five farmers share it in 2-hour turns at ৳100 an hour." The counters show requests, a dispute and dues. |
| 0:10–0:25 | B, C | B: type `01912000002` → **কোড পাঠান**. C: the OTP SMS appears. B: type `123456` → **যাচাই করুন**. | "Farmers log in with a one-time SMS code through Applink OTP, with no password." Karim's home opens with his turn and his bills. |
| 0:25–0:45 | B | **বিল** → today's bill (06:00 slot, ৳১৫০, pending) → scroll the breakdown → **বিল মেনে নিন**. | "This morning's turn: started 06:02, power cut 06:47–07:22, stopped 08:07. The 35 minutes without power are not billed: ৯০ মিনিট × ৳১০০ = ৳১৫০." |
| 0:45–0:55 | A | **অনুরোধ** → Salma Begum's request → **নিশ্চিত করুন**. | "Salma booked from her phone. Rahim confirms, and the rate of ৳100 is locked." C: Salma's confirmation SMS appears. |
| 0:55–1:25 | A, B | A: **আজ** → Karim's turn (দক্ষিণ জমি) → **চালু করুন**. B: **হোম** shows the live timer. After about 20 s, A: **বিরতি** → **বিদ্যুৎ নেই**. B shows "paused". After about 10 s, A: **আবার চালু**. After about 20 s, A: **বন্ধ করুন** → **হ্যাঁ, বন্ধ করুন**. | "The owner runs the turn with four buttons, and the farmer sees the same timer live. Paused time doesn't count." C: the bill SMS arrives with the bill code and the amount. |
| 1:25–1:40 | C | **আসা SMS অনুকরণ**: phone `01912000002`, message `PANI OK <bill code from the SMS>` → **পাঠান**. Then send `PANI DUE`. | "Farmers without a smartphone use plain SMS: OK accepts the bill, DUE shows what is owed." The replies appear in C. |
| 1:40–1:52 | A | **বাকি** → Karim's row shows the total → **পেমেন্ট** → record a payment: Karim, amount = that total, **bKash**, TrxID `DEMO1234` → **জমা লিখুন**. B: **হিসাব** shows balance ৳০. | "Every taka is in one ledger that both sides see." |
| 1:52–2:00 | A | **মালিক প্ল্যান** (Owner plan). | "Owners pay ৳50 a month through Applink Subscription. PaniPala: fair turns, fair bills." |

### Numbers to expect (seeded data, before the live turn)

| Farmer | Ledger before the demo | Notes |
|---|---|---|
| Karim | due ৳১৬৭ + today's ৳১৫০ pending | After he accepts in scene 3: due ৳৩১৭. The live turn adds a few taka (minutes × 100 / 60, rounded half up). |
| Jamal | due ৳৫০ | One bill kept after a dispute, and one open dispute (shown on the owner home as a dispute). |
| Habib | due ৳৮৩ + ৳১৬৭ pending | Robi number (`01712000006`): his login shows the "Applink works with Banglalink" warning. |
| Salma | due ৳১০০ | She says she paid by bKash (**পেমেন্ট** → claims). Rahim can confirm it. |
| Rina | ৳০ | Had a no-show and a booking removed for pump repair. |

The live turn's bill depends on how long you let it run: 40 s of running time bills 0 minutes (৳০), and
60–119 s bills 1 minute (৳২). For a bill that isn't zero, let it run at least 1–2 minutes in total, or say
"a short demo turn" in the voice-over.

## Per-bigha mode (extra 45 seconds, docs/BIGHA_MODE.md)

Seeded: **রহিমের পাম্প ২ (বোরো চুক্তি)** bills ৳1500 per bigha for the season in 2 installments. Salma's
**বোরো জমি** (2 bigha, 66 decimal) already has a ৳3000 season plan: installment 1 (৳1500) accepted, ৳1000 paid,
and two finished turns with pauses (run record: 1 h 31 m and 1 h 45 m, 1.6 hours per bigha).

| Time | Window | Do | The viewer sees / you say |
|---|---|---|---|
| +0:00–0:08 | A | **পাম্প** → **আরেকটি পাম্প যোগ করুন** → fill name, village, hours, season → **বিলিং: বিঘা প্রতি (সিজন)**, ৳1500, 2 installments → **পাম্প নিবন্ধন করুন**. | "Most villages pay per bigha for the season. The owner chooses per pump: per hour or per bigha." The example line shows 3 bigha = ৳4,500. |
| +0:08–0:16 | B as Salma (`01412000003`) | **আরও → জমি** → **জমি যোগ করুন**: a 1-bigha plot linked to the new pump → **বুকিং** → choose the new pump, a slot, that plot. | The season-charge card: "1 bigha × ৳1,500 = ৳1,500 (2 installments). Later turns add no charge." → **বুকিং অনুরোধ পাঠান**. |
| +0:16–0:22 | A, C | **অনুরোধ** → the request shows "নতুন সিজন চুক্তি" → **নিশ্চিত করুন**. | C: the confirmation SMS states the season charge, then the installment 1 bill SMS. |
| +0:22–0:32 | A, B | On the seeded per-bigha pump (**আজ** if a turn is confirmed today; otherwise use Salma's finished turn) show **পানির রেকর্ড**: minutes run, minutes paused, no ৳ estimate. | "No bill per turn, but every turn is still timed. The farmer has proof of how much water she got." |
| +0:32–0:40 | C, A | C: from `01412000003` send `PANI NO <bill code> 30` for the new installment. A: open the bill → the green **… (৩০ শতাংশ) মেনে নিন (সিজন …)** button. | "She says the plot is 30 decimal, not 33. The owner accepts, and the season total is recomputed." |
| +0:40–0:45 | B | **আরও → সিজন** (or **হিসাব**). | "Season installments sit in the same ledger. Hours per bigha lets neighbours compare water." |

## Optional extra shots (for a longer cut)

- **SMS-only owner:** in C, from `01912000001`, send `PANI LIST`, then `PANI START <code>`, `PANI PAUSE CUT`,
  `PANI RESUME`, `PANI STOP`. You get the same bill as with the app.
- **Dispute:** in B open a bill → **আপত্তি দিন** → minutes → **আপত্তি পাঠান**. In A open that bill →
  **দাবি মেনে নিন** or **বিল বহাল রাখুন**.
- **Admin:** http://localhost:5173/admin-login with `01900000000` and `DEMO_ADMIN_PASSWORD` from `backend/.env`.
  Show the stats, **SMS** (the full SMS log) and **অডিট** (the audit log of every change).
- **Offline:** in A, open DevTools → Network → Offline. Pause or resume a turn, go back online, and the event
  syncs (its source in the event log is `offline_sync`).

## Reset after a take

```powershell
python manage.py seed_demo --reset
```

This rebuilds the same demo in about 3 seconds. Write down the new booking codes, because they change on every run.
