# Kifaro: manual test plan (all success criteria)

**How to use:** run each test on the deployed HTTPS site, on your brother's iPhone **and** a laptop.
Fill in *Actual* and *Pass/Fail*, and keep a screenshot. Type: **N** normal, **B** boundary, **I** invalid/erroneous.
Automated evidence: `python -m pytest --cov=models --cov=repositories --cov=services --cov=routes` → 257 tests, 94% coverage (`docs/coverage_report.txt`).
Use the demo account (`python seed_demo.py`, then log in as `demo / demo1234`) for tests that need history.

| ID | SC | Type | Steps / input | Expected result | Actual | P/F |
|---|---|---|---|---|---|---|
| T1 | SC1 | N | Add expense Rs `450`, Food, today, "Biryani" | Saved; appears under today in Activity | | |
| T2 | SC1 | B | Add Rs `0.01`, then Rs `10,000,000` | Both accepted | | |
| T3 | SC1 | I | Rs `12.345`; Rs `-5`; date 2 days ahead; empty description | Each field shows its own message; nothing saved | | |
| T4 | SC1 | N | Edit T1 to Rs 500; delete it → confirmation page → Delete | Edit saved; delete only after confirming | | |
| T5 | SC2 | I | New category `food` | "You already have a category called “food”." | | |
| T6 | SC2 | N | Delete Miscellaneous when used; move to Education | Category gone; its transactions now Education | | |
| T7 | SC2 | N | Tailor: Gym = Fixed, Rs 2,500; Food floor 8,000 | Saved; Gym shows "Fixed" pill | | |
| T8 | SC3 | N | Budget total 35,000 with category limits; "Copy November" next month | Saved; copy fills identical numbers | | |
| T9 | SC3 | I | Total 10,000 but Food 8,000 + Gym 5,000 | Amber warning + "Save anyway" | | |
| T10 | SC4 | N | Note Food "left"; add Rs 2,000 Food; delete it | Remaining drops by 2,000 then returns, instantly | | |
| T11 | SC5 | N | Insights page | Doughnut, budget-vs-actual bars, burn-rate line; "Show as table" matches | | |
| T12 | SC5 | B | Insights for a month with no spending | Friendly empty state, no broken chart | | |
| T13 | SC6 | B | Food limit 8,000: add 2,000 (25%), then 100 (26%) | One 25% note; no second alert | | |
| T14 | SC6 | N | Push Food past 75% (installed app, notifications on) | Amber banner + one phone notification | | |
| T15 | SC6 | B | Entertainment limit 1,000: type Rs 1,500 | Red live warning; server asks "Yes, add it anyway"; red banner on every page until "Got it" | | |
| T16 | SC6 | B | Gym fixed Rs 2,500: pay 2,500, then 300 more | No alert at 2,500; "Gym cost went up" at 2,800 | | |
| T17 | SC7 | N | Forecast page (demo data) | Predicted savings, range, method used, both methods + past error | | |
| T18 | SC7 | B | New account, day 1, no spending | "Not enough spending recorded yet…" budget-based estimate, no crash | | |
| T19 | SC8 | N | History; tap an earlier month | 6-month table with totals/change; month opens its transactions | | |
| T20 | SC9 | N | Search "PETROL" sorted Largest amount | Only petrol rows, largest first; equal amounts keep date order | | |
| T21 | SC9 | N | Combine: category Food + Rs 500–2,000 + date range | Only rows matching ALL filters | | |
| T22 | SC9 | I | Min 500, Max 100; From after To | Both range errors shown | | |
| T23 | SC10 | N | Dashboard | Spent, income, budget left, predicted savings, days left, top 3, latest alerts | | |
| T24 | SC11 | N | Demo forecast short of target | "Cut Entertainment by Rs …(about Rs …/day)"; fixed costs never suggested | | |
| T25 | SC11 | B | Target unreachable even after all cuts | Shows cuts AND "still Rs … short" message | | |
| T26 | SC12 | N | Goal Rs 200,000, no date, already saved 15,000 | Ring %, still needed, projected finish month | | |
| T27 | SC12 | I | Goal amount 0; target date in the past | Both rejected with messages | | |
| T28 | E1 | I | Log in as user B, open user A's `/transactions/1/edit` | 404 "isn't yours" | | |
| T29 | E2 | N | Recurring "Gym" day 5; reopen app after the 5th | Payment added once, never twice | | |
| T30 | E3 | N/B | Delete a transaction → Undo within 10 s; repeat after 20 s | Restored; second time "Too late to undo" | | |
| T31 | E4 | N/I | Download backup → restore it; restore an edited bad file | Round trip works; bad file → errors listed, nothing changed | | |
| T32 | E5 | N | Airplane mode → open app → add expense → back online | Saved on device; "Synced 1 transaction"; appears once | | |
| T33 | E6 | N | Keyboard only (Tab/Enter) add a transaction; dark mode; `python tools/check_contrast.py` | Possible without mouse; dark theme readable; all pairs pass AA | | |
| T34 | E7 | N | Dashboard with demo data | "You spent X% more on Food than by this time last month" | | |
| T35 | E8 | N | Register a new account | Steps 1→4: account, tailor, budget, goal | | |
| T36 | PWA | N | Install on iPhone (Safari) and laptop (Chrome/Edge) | Own icon, own window, no browser bar | | |
