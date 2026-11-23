# HealthyAssistant grocery planner and regional meal diary

## Cloud Deployment (Vercel & Neon PostgreSQL)

HealthyAssistant is deployed to Vercel Serverless Functions with Neon Serverless PostgreSQL:
- **Production URL**: https://healthyassistant-bice.vercel.app
- **Private Household Invitation Link**: https://healthyassistant-bice.vercel.app/#6GAWYDp1mk6DOPiU4LZloxlBAwe01WnZvFZ54EXsNKc
- **Regional Meal Diary & Nutrient Dashboard**: https://healthyassistant-bice.vercel.app/diary.html#6GAWYDp1mk6DOPiU4LZloxlBAwe01WnZvFZ54EXsNKc

### Cloud Architecture & Features:
- **Dual-mode Persistence (`db.py`)**: Seamlessly connects to Neon PostgreSQL (schema `healthyassistant`) via `psycopg2-binary` when `DATABASE_URL` is set, with automatic dialect translation (`?` -> `%s`, PostgreSQL UPSERT syntax, and batch execution). Falls back to local SQLite (`household.sqlite3`) when running locally without external dependencies.
- **Edge Static Delivery (`public/`)**: All client assets (`index.html`, `diary.html`, `style.css`, vanilla JavaScript bundles, service worker) are cached and served globally by Vercel's Edge CDN.
- **Serverless API (`api/index.py`)**: Python serverless runtime handling authenticated session handshakes (`/api/session`), food catalogs, code-mixed natural language meal parsing, nutrient analytics, and pantry reverse ledgers.
- **End-to-End Live Verification**: Run `python qa/verify_live.py` to test the live production deployment against Neon PostgreSQL.

## Run locally

Extract this folder, open a terminal here, and run `python3 server.py` (Python 3.9+). Open the private localhost link printed in the terminal. Keep the server running for sync. The app uses standard-library Python, SQLite and vanilla JavaScript. No dependency installation or account is required to use it.

## Regional nutrition diary · prompts 91–150

From the home screen, open **Regional meal diary and nutrient dashboard**. Try “2 idli, oka cup sambar, konchem palli chutney”, review the grams, then log it as home cooked to update household stock. The diary supports daily goals, weekly and monthly averages, shared pot portions, packaged foods, saved meals and kirana planning.

- [Feature map, worked example, references and limitations](docs/phase-guide.md)
- [API examples, source-data imports, OCR and scheduled pattern checks](docs/api.md)
- [Model prompts and photo confirmation design](docs/model-prompts.md)
- [Regional quality fixtures](qa/regional_golden.csv) and [wellness writing guide](docs/wellness-copy.md)

Run the checks with `python3 test_diary.py`, `python3 qa/http_smoke.py`, `node nutrition-test.mjs` and `node workflow-test.mjs`. The optional `python3 acceptance.py` requires Playwright and a compatible Chromium installation.

## Household access and local privacy

Open the private link printed by the running server. The browser exchanges it for a 12-hour HttpOnly, SameSite=Strict session and removes the credential from the address bar. Offline queues and reports use a separate household identifier. Open the private link once after upgrading to migrate this household’s existing browser data. When a session expires or the server restarts, reopen the link to reconnect. To invalidate the current link, stop the server and restart with `python3 server.py --rotate-link`. This keeps the household database and changes the printed invitation. Command-line integrations must then use the new bearer value.

The app accepts local loopback addresses. All invited household members share one access level, including access to member diaries. The database and offline browser records contain readable personal data for users with access to those files. Use a private OS/browser profile on a shared device. The database is owner-readable/writable on POSIX. Runtime databases and their journals are excluded from Git. The household link and terminal output containing it should be kept private.

## Try a shopping trip

1. Save household preferences and the budget for the selected month. Select supported allergens. Unsaved profile fields are kept as a local draft.
2. Enter pantry quantities. Use grams or kilograms, millilitres or litres, and pieces for eggs. The catalog keeps piece counts in pieces.
3. Generate the list and edit pack counts. Estimates use illustrative prices. The first generated estimate is retained for comparison.
4. Open Shopping while connected once and allow the service worker to load. Enter packs bought and actual price per pack. A blank price remains unknown and zero means free. Partial purchases leave the other packs on the list.
5. Review spending, correct purchases and check the pantry. Changes sync when connected. Concurrent edits to the same record show both versions for resolution. A second browser profile on the same computer can join with the same private link.

This prototype models one household and one cumulative shopping list per month. All pantry views show current household stock. Catalog quantities are starter examples. A new planning month can have a different budget. The server listens on loopback. A physical phone would need a separate HTTPS deployment. Keep the private link within the household. Clearing browser storage before sync discards unsynced edits.

## Optional report extract

Use synthetic examples in this prototype. Reports accepts a manually prepared JSON extract up to 64 KB after explicit local consent. Each entry starts pending confirmation. Reports stay in browser storage on that device and can be deleted. PDF/image OCR and secure clinical document storage are outside this implementation.

```json
{"date":"2026-11-01","entries":[{"name":"Example measurement","value":"1","unit":"sample units","source":"Example measurement 1 sample units"}]}
```

## Verification

Run `node workflow-test.mjs` with Node 20+ and Python on PATH. This starts a temporary SQLite server and drives the shipped client handlers using simulated browser state and connectivity. It tests list regeneration, missing and zero prices, offline reopen, repeated sync, conflicting edits and report review/deletion. It leaves your household database untouched.

For the full browser test, install Playwright for Python and Chromium, then run `python3 acceptance.py`. It uses a temporary server, two Chromium contexts, an offline tab close/reopen, and the actual service worker. Chromium could not start in the build environment, so this browser test remains unverified there.

## Personal nutrition

Open Nutrition, select Add a person, and enter that person's measurements and activity. Select estimated maintenance, enter maintenance calories, or enter a final daily calorie goal. A final goal is used directly. Zero is the default deficit. The calculated deficit is a planning estimate and actual expenditure varies.

The planner uses Mifflin–St Jeor resting energy times an approximate activity multiplier. BMI uses kilograms divided by height in metres squared. Product bounds for this general adult prototype are 1,500–5,000 kcal/day and up to a 500 kcal/day planned deficit. These bounds are not individual clinical advice. For pregnancy, lactation, eating disorders, therapeutic diets or young people, consult an appropriate clinician.

Suggestions combine bounded food portions to close nutrient gaps within available calories. The planner tracks nine metrics, uses US/Canadian reference intakes for healthy adults, and adjusts the iron planning reference for a vegetarian household. Portions use generic USDA edible-food values per 100 g. Recipes, varieties, added oil, and fortification change these estimates. Plain cooked unenriched rice is the rice reference. Oil is weighed separately. Suggested cooked weights are for meal planning and do not automatically add dry weights to the grocery list.

Select a date and a day, Monday–Sunday week, or calendar month. Suggested weekly and monthly quantities repeat the daily menu. Actual totals sum dated food entries for the selected person. Missing days remain unknown. Compare the remaining suggested quantity for the selected day and the remaining amount for each tracked nutrient. Historical comparisons use the person's current targets. Food logs and body measurements stay in the current browser profile.

Run `node nutrition-test.mjs` for numerical regression checks.

### Nutrition references

- Mifflin–St Jeor adult resting energy equation and activity multipliers: https://www.hse.ie/eng/services/list/2/primarycare/community-funded-schemes/nutrition-supports/healthcare-professionals/implementation-toolkit-for-the-food-nutrition-and-hydration-policy-for-disability-services.pdf
- Original energy equation: https://pubmed.ncbi.nlm.nih.gov/2305711/
- Food composition, USDA Standard Reference, per 100 g edible portion: https://fdc.nal.usda.gov/download-datasets/
- Adult macro and mineral reference tables: https://www.canada.ca/en/health-canada/services/food-nutrition/healthy-eating/dietary-reference-intakes/tables.html
