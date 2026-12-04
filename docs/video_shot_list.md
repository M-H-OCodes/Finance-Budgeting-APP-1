# Criterion D video: 5-minute shot list

Rules to remember: **max 5 minutes**, show functionality **and testing**, including edge cases and error handling.
Record the **installed app** (phone screen recording + laptop screen recording). Narrate in your own words;
do not read code. Seed first: `python seed_demo.py`, log in as `demo / demo1234`.

| Time | Shot | What to show | Proves |
|---|---|---|---|
| 0:00–0:15 | Phone home screen | Tap the Kifaro icon → opens full screen | PWA install |
| 0:15–0:40 | Dashboard | Point at each tile, top 3, latest alerts, insight sentence | SC10, E7 |
| 0:40–1:15 | Add transaction | Valid expense; then Rs `12.345`, Rs `-5`, date 2 days ahead, blank description → each error | SC1 + validation |
| 1:15–1:40 | Over-budget | Type Rs 1,500 for Entertainment → red preview → "Yes, add it anyway" → red banner + notification | SC6 (100%) |
| 1:40–1:55 | Alerts | Alert centre: 25/50% quiet, 75% amber, 100% red; Gym "cost went up" | SC6, fixed costs |
| 1:55–2:15 | Budget | Remaining before/after adding Rs 2,000; limits > total warning; "Copy last month" | SC3, SC4 |
| 2:15–2:35 | Categories | Duplicate "food" rejected; delete Misc → choose where to move | SC2 |
| 2:35–3:00 | Insights | Three charts; open "Show as table" | SC5, E6 |
| 3:00–3:35 | Forecast | Predicted savings + range, both methods + past error, cut suggestions | SC7, SC11 |
| 3:35–3:50 | Goal | Ring, still needed, projected finish | SC12 |
| 3:50–4:10 | Search + history | Type "petrol", sort Largest; impossible range error; 6-month comparison | SC9, SC8 |
| 4:10–4:25 | Undo + backup | Delete → Undo; restore a broken backup → "Nothing was changed" | E3, E4 |
| 4:25–4:45 | Offline | Airplane mode → add expense → back online → "Synced 1" | E5 |
| 4:45–5:00 | Tests | Terminal: `pytest --cov…` → 257 passed, 94% | Testing |

Tip: rehearse once with a timer; cut anything that isn't evidence for a criterion.
