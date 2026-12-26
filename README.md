# Twiggy Genie

[Open the demo](https://twiggy-genie-red-chi.vercel.app/) · [Architecture](ARCHITECTURE.md) · [Slice 2 verification](SLICE2.md) · [Slice 1](SLICE1.md) · [Engineering decisions](DECISIONS.md)

Twiggy Genie is a simulated ordering demo with eight authenticated MCP tools, streaming chat, a live cart and order tracking. Use only synthetic demo data. No money changes hands. Production uses Groq Free with openai/gpt-oss-20b for natural English and Hinglish requests. Explicit confirmations, quantity controls and direct tools work without inference.

## Latest verification · Slice 4

[Full comparison](evals/slice4.md) · [JSON](evals/slice4-results.json) · [15-minute walkthrough](docs/walkthrough.md) · [25 interview questions](docs/interview.md) · [Three-line description](docs/submission.txt)

**32 of 40 live tasks passed (80%), up from 26 (65%).** All 26 original passes held. Six incorrect proposals became passes and three became no-matches. Eight tasks still earned no credit. The rerun observed zero wrong matches and zero diet, declared-allergen, budget or approval violations. These are 13 repeated public request families. No private judge results are available.

| Full production run | Original | Slice 4 |
|---|---:|---:|
| Successful tasks | 26/40 | 32/40 |
| Mean MCP calls | 3.375 | 2.675 |
| Median / p95 agent time | 1,764 / 2,224 ms | 884.5 / 1,916 ms |
| Groq requests / tokens | 35 / 37,372 | 4 / 4,266 |
| Estimated incremental cost | ₹0 | ₹0 |

The new run used local catalogue parsing on 31 first turns and direct clarification on five. Four used real Groq inference. Each placement required a scripted approval of a server preview. The lower latency reflects a different mix of routes and one measurement window. The free plans supplied no per-run invoice. All 94 local tests passed, including the 76 pre-existing tests.

Try “Remember I prefer South Indian food” or “Set my spice level to 3”. Check the draft, save and reload. “Forget my taste preferences” clears only the cuisine and spice draft. Try “Mujhe masala dosa dikhao”, “pehla wala add karo”, “do kar do” and “haan” after reviewing the total. If a request conflicts with an exclusion, “aur dikhao” explicitly requests alternatives while retaining restrictions. [Mobile checkout](docs/slice4-mobile.png) and [desktop checkout](docs/slice4-desktop.png) show the expandable estimate.

Run the following from the repository root to regenerate the comparison offline. It verifies that the original evidence reproduces the original grades before writing the separate Slice 4 files.

```text
python -X utf8 -m evals.slice4 <original-v1.zip>
```

For a new measurement use the live collection instructions below with an unused output path. In a separate checkout put the fresh file at evals/slice4-live.json before comparing. The default reserve is 15 requests. Slice 4 used `--reserve 10` with a 75-request rolling app limit. This never increases the server limit. Run `python -X utf8 -m scripts.context_smoke <origin>` for the separate allergy, memory and Hinglish checks.

## Slice 3 evaluation

The [verification report](evals/report.md) and [machine-readable results](evals/results.json) cover all 40 official cases across 13 request families. The first production run completed 40/40 interactions and passed 26/40 (65%). Nine cases violated a restaurant or category constraint. Five lacked the requested outcome or trigger. No recorded case violated diet, declared allergens, budget or approval requirements.

The baseline averaged 3.375 MCP calls per task. Median elapsed agent time was 1,764 ms and p95 was 2,224 ms. Groq used 37,372 tokens in 35 requests. The other five cases used local quantity clarification. Estimated incremental cost was ₹0 on the verified free plans. The API supplied no invoice amount. Seven targeted retests used 7,846 more tokens. Three passed and four remained blocked. See [decisions](DECISIONS.md#slice-3-evaluation) for mismatches and limitations.

From the repository root with Python dependencies installed, regenerate the report offline with the original ZIP. This uses the committed, redacted evidence and requires no credentials.

```text
python -X utf8 -m evals.report <original-v1.zip>
```

To refresh evidence, work in a separate checkout. Use a seeded local database for pytest. Generate a local JUnit file, then run the probes against your authorized deployment. They create synthetic accounts and simulated orders, take over five minutes and use no inference.

```text
python -m pytest tests -q --junitxml=.local/regression.xml
python -X utf8 -m evals.probes https://twiggy-genie-red-chi.vercel.app
python -X utf8 -m evals.report <original-v1.zip> --junit .local/regression.xml
```

For a new live agent run, supply DATABASE_URL in the collector process only, using a PostgreSQL URL for the same database as the target. It needs read access to model_usage and sessions. Confirm the free account and shared limits first. Use an unused output file, and use the exact deployed Git revision. Reusing a path resumes from the checkpoint and skips existing IDs, including failed attempts.

```text
python -X utf8 -m evals.collect <original-v1.zip> --origin <origin> --release <revision> --out .local/new-live.json
python -X utf8 -m evals.collect <original-v1.zip> --origin <origin> --release <revision> --out .local/new-retest.json --ids 6 10 13 17 20 27 34
```

Use the two new files as evals/live.json and evals/retest.json in the separate checkout before regenerating. Keep cohorts separate. Production responses, quota and timings can vary. The collector stops at 60 rolling daily app calls or 105,000 reserved tokens and observes cooldowns. It leaves room for a walkthrough under the configured ceilings. Shared usage can still reduce availability.

## Try a conversation

Ask a question, request a short poem, or chat in English or Hinglish. Follow up with "Explain that more simply." General replies use the same free model quota as natural ordering requests. Genie has no live web access. Changing topics pauses any open checkout approval and keeps the cart items. Use Refresh preview to resume.

## Control the site from chat

After signing in, tap **Actions** or ask “What can you do?” The menu, cart, profile and order history open in the conversation. Use sample data only. Keep passwords in the sign-in form.

| Goal | Try saying |
|---|---|
| Browse by city | “Show restaurants” or “Menu of Sweet Corner 85” in Bengaluru |
| Choose from a filtered menu | “Add the first one” or “Add D2114” |
| Edit a cart | “Show my cart”, “Make it two” or “Remove D2114” |
| Review delivery details | “Change my city to Bengaluru” or “Set my default budget to ₹600” |
| Check out | “Review my order” |
| Find a past order | “Show my orders” or “Track my order” |
| Request a change that needs confirmation | “Clear my cart”, “Cancel my order” or “Sign out” |

Review the profile draft and select **Save preferences** before moving on. Check the delivery details, items and total at checkout. An order above ₹2,000 needs two separate approvals. Cart clearing and cancellation each have their own review. Use the button or type “Confirm clear cart” or “Confirm cancellation” while its card is open.

## Try the ordering flow

Create a demo account in Bengaluru with a vegetarian profile and ₹500 budget. In chat, send “₹300 se kam mein kuch spicy veg chahiye, 30 minute ke andar. Peanut bilkul nahi.” Expand the tool trace to inspect the lookup, menu check, cart edit and preview. Check why the ₹114 alternative was excluded. Say “make it two” and verify that the cart stays at ₹272. Send “Set budget to ₹550” to retry the proposed edit. Check the new ₹544 preview, then say “haan” once. Use the tracking card to cancel before simulated delivery.

## Try the deployed service

1. Send the sample profile below to `POST https://twiggy-genie-red-chi.vercel.app/api/eval/token`. No website signup is required.
2. In MCP Inspector, choose Streamable HTTP and enter `https://twiggy-genie-red-chi.vercel.app/mcp`. Set the bearer token from the JSON response.
3. List the tools. Call `get_menu` with restaurant_id R001 or `search_restaurants` with query Dosa. Try `add_to_cart` with dish_id D2114, then `view_cart` and `preview_order`. Review the result and ask for consent. Send its confirmation_id to `place_order` once approved. Use the returned order_id for `track_order` and `cancel_order`. See the [two-approval protocol](ARCHITECTURE.md#checkout) before ordering above ₹2,000.

To repeat the deployed checks from a configured Python environment, run the command below. It creates fresh synthetic users and does not require Vercel credentials.

```text
python -m scripts.order_smoke https://twiggy-genie-red-chi.vercel.app
```

## Run locally

Use Python 3.11+, Node 24, PostgreSQL and the original [v1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip). Keep the ZIP outside the repository. Set DATABASE_URL in the process environment to a dedicated local PostgreSQL database. The seed creates tables and upserts catalogue rows in a single transaction. It checks the archive checksum and preserves user records.

From the repository root in an activated virtual environment, run these commands.

```text
python -m pip install -r requirements-dev.txt
python -m scripts.seed <path-to-the-original-zip>
python -m scripts.migrate_checkout
python -m uvicorn api.index:app --port 8123
```

In a second terminal, run the frontend.

```text
npm ci --prefix frontend
npm run dev --prefix frontend -- --host 127.0.0.1 --port 5183
```

Open [the local catalogue](http://127.0.0.1:5183), create a demo account and search for Mysore Masala Dosa. Select Sweet Corner 85 to compare D2114, D2111 and D2120. The full menu includes conflicting dishes and displays declared allergens. Browsing a menu does not establish dietary suitability. Never interpret empty declarations as an allergen guarantee.

## Verify the evaluator path

POST a JSON profile to `/api/eval/token` with the application/json content type. Each successful request returns a fresh token that expires after 24 hours and starts a new user's empty cart.

```json
{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}
```

Use MCP Inspector with Streamable HTTP at `http://127.0.0.1:8123/mcp`. Set the Authorization header to `Bearer <token>` using the returned value. Avoid putting tokens in URLs, source files, screenshots or logs. List tools, then call `get_menu` with restaurant_id R001. Expect 25 dishes beginning with D0001. Try `search_restaurants` with veg true, max_price 272 and max_eta 19. R085 should appear using the city estimate.

The API also offers POST /api/signup, /api/login and /api/logout, GET and PUT /api/profile, GET /api/cart, GET /api/restaurants and GET /api/restaurants/{restaurant_id}/menu. The profile update replaces the complete profile. Search supports query, cuisine, veg, max_price, min_rating, max_eta and open_only. Price filters apply per dish, rating applies to restaurants, and times are estimates in minutes. Set open_only false to inspect closures.

## Reproduce checks

Run pytest only with a local seeded database. For an existing Slice 1 database, run the additive migration above with a direct connection. Run the smoke scripts against a running application. They create synthetic users. The expiry check takes just over five minutes. Only the chat smoke script can call Groq when enabled.

```text
python -m pytest -q
python -m scripts.smoke http://127.0.0.1:8123
python -m scripts.order_smoke http://127.0.0.1:8123
python -X utf8 -m scripts.approval_smoke http://127.0.0.1:8123
python -m scripts.expiry_smoke http://127.0.0.1:8123
python -X utf8 -m scripts.chat_smoke http://127.0.0.1:8123
npm run build --prefix frontend
```

To exercise the [chat controls](docs/chat-actions.png) and [checkout](docs/chat-checkout.png) on mobile and desktop, use Chrome and run the following from the repository root. The test creates two synthetic accounts and saves screenshots under .local. It asserts that the explicit commands use no inference. Substitute the live origin to verify a deployment.

```text
npm install --prefix .local --no-save playwright@1.66.1
node scripts/site_smoke.cjs http://127.0.0.1:5183
```

## Optional Groq Free configuration

Leave Groq unset to keep all direct tools and basic chat usable without inference. Verify the Free plan, model availability and the organization's [actual limits](https://console.groq.com/settings/limits) first. Never enable billing. Supply `GROQ_API_KEY` as a server secret, set `GROQ_RPM`, `GROQ_RPD`, `GROQ_TPM` and `GROQ_TPD` at or below the available limits, and set `GROQ_FREE_VERIFIED=1` only after verification. Restart or redeploy the backend. Run `python -X utf8 -m scripts.chat_smoke <origin> --require-groq` to reject a basic-mode result. The app sends the typed request, up to four cart names and quantities, and excerpts of up to two consecutive general chat exchanges to Groq. The browser keeps this conversation in memory until you leave the chat or refresh. Keep private information out of prompts.

## Production checklist

Use a personal [Vercel Hobby](https://vercel.com/docs/plans/hobby) project and [Neon Free](https://neon.com/pricing) only. Confirm remaining free usage and decline any trial, billing or payment requirement. Seed the dedicated database once from a trusted local terminal with the direct connection. Set the pooled TLS connection as the server-only DATABASE_URL in production. Do not bundle it into the Vite build. The MCP allowlist reads VERCEL_PROJECT_PRODUCTION_URL and VERCEL_URL. PUBLIC_HOST can supply the exact production hostname without a scheme if needed.

Deploy from the repo root with vercel.json. Verify the production domain from a signed-out browser and rerun the smoke test with the production origin after idle. Check HTTP status, redirects, JSON response types and the MCP Inspector menu result. The first production release used the Vercel CLI and a clean Git archive. Publishing a later commit to GitHub does not automatically deploy it.

## Credits

The four food illustrations are local Wikimedia Commons thumbnails. See [photo attribution and licenses](frontend/public/food/credits.txt). Photos are illustrative. Only catalogue fields drive matching.

Original frontend with React, Tailwind CSS, Base UI buttons and Lucide icons. See [third-party notices](THIRD_PARTY_NOTICES.md). Dataset supplied for AccioJob India AI Open. The seed reads the archive locally and excludes untrusted restaurant descriptions. No third-party app, template or food images are included.
