# Slice 2 review · 25 December 2026

[Live demo](https://twiggy-genie-red-chi.vercel.app/) · [Desktop preview](docs/desktop-review.png) · [Mobile budget recovery](docs/mobile-budget.png) · [How to rerun checks](README.md#reproduce-checks)

**Live Groq verification passed.** Application release `dea1ea7` runs on Vercel Hobby with Neon Free and Groq Free. The initial release `49098ae` used the limited command parser. No paid services, upgrades or billing activation were used.

## Chat controls and verification

Application release `e532a23` brings the [action menu](docs/chat-actions.png), preferences, restaurant menus, [checkout](docs/chat-checkout.png), tracking and order history into the signed-in conversation. backend/site.py recognizes common commands locally. backend/genie.py sends interactive panels and verifies single-use reviews for clearing and cancellation. backend/auth.py checks the saved profile revision. backend/commerce.py and backend/mcp_server.py support an atomic clear operation. backend/interpreter.py restricts model-selected site views to a read-only list.

All 66 local tests passed, including the unchanged 14 foundation tests. On the live deployment, scripts/site_smoke.cjs exercised the flow in Chrome at 390 and 1366 pixels. Each run reviewed a profile change, filtered a menu, added and doubled a dish, kept a cart, placed a simulated ₹544 order, tracked and cancelled it, cleared a new cart and signed out. Mobile used typed dish selection and cancellation approval. Desktop used buttons. Neither path invoked Groq.

Groq opened the history panel for “Could I look back at the meals I ordered before?” and answered an unrelated arithmetic question without editing the cart. The Hinglish order, simultaneous ₹2,058 approvals, all eight direct tools and MCP Inspector menu check passed again. scripts/chat_smoke.py and scripts/approval_smoke.py now request a cancellation review before confirming.

## General conversation

Release `d8e638e` adds plain-text answers to general messages through the same Groq Free model. backend/interpreter.py separates conversational responses from shopping actions and accounts for context in the quota reservation. backend/genie.py opens MCP only on the first actual tool call. It pauses active checkout approval when a new topic begins. frontend/src/Genie.tsx sends up to two recent conversational exchanges, with each question limited to 160 characters and each answer to 240. frontend/src/genie.css preserves line breaks.

In the [live mobile check](docs/general-chat.png), Genie answered a personal greeting, wrote a short poem about a puppy named Mango and recalled the puppy's name in a Hinglish follow-up. These three turns used 3,056 tokens, made zero tool calls and left an empty cart at revision zero. The Hinglish checkout, simultaneous approvals and all eight direct tools passed again. The updated tests/test_genie.py covers follow-ups, context limits and checkout safety. All 46 tests passed, including the original 14.

Conversation relies on free quota and has no live web access. The model can make mistakes. The browser discards conversational context on refresh. The initial ordering measurements below refer to the earlier release.

## Greeting fix

Release `b9f141c` handles standalone greetings in backend/genie.py before model parsing or MCP setup. Previously “hi” triggered the same clarification twice and paused open previews. The chat in frontend/src/Genie.tsx remembers a greeting in the displayed conversation and keeps the reply visible. Two additional tests in tests/test_genie.py brought the suite to 43 passing tests. The original 14 remain unchanged.

On the production domain, two consecutive “hi” messages from a Hyderabad account received distinct greetings on desktop and mobile. “Namaste” got a Hinglish reply. A separate “Hi, show me veg options under ₹300” request reached Groq and returned matching dishes. Greeting Genie again after selecting a dish preserved the preview.

## Groq verification

The console showed Free as the current plan. The account limits for openai/gpt-oss-20b were 10 requests/minute, 100 requests/day, 8,000 tokens/minute and 200,000 tokens/day. Production uses lower ceilings of 6, 75, 6,500 and 150,000 respectively. Vercel stores the key as a production secret. The [Groq usage page](https://console.groq.com/settings/organization/usage) showed $0.00 USD, labeled its figure as projected and confirmed that billing requires an upgrade. The page can lag up to 15 minutes. Groq billed ₹0 under the Free plan. No separate estimate of paid usage or audit of all provider invoices was made.

The first local model call interpreted “chahiye” as browsing. After clarifying the prompt, the next call returned an order proposal. These two local calls used 677 and 760 tokens. The live test now requires the complete preview from one turn and checks each tool's running and done events.

| Production check | Groq round trip | Provider tokens | Outcome |
|---|---:|---:|---|
| Hinglish HTTP smoke with --require-groq | 561 ms | 760 | First SSE event at 157 ms. Four completed MCP calls and a review at 1,735 ms. |
| Desktop browser | 551 ms | 760 | Reviewed the cart, recovered from a blocked edit, ordered and cancelled. |
| Mobile browser | 528 ms | 760 | Changed quantity through the cart sheet and completed the same recovery. |
| English follow-up | 579 ms | 783 | “swap the paneer for something less spicy” changed two D1216 at spice 4 to two D1203 at spice 3 in the same restaurant. Fresh preview, zero orders. |

All four production responses returned HTTP 200 and used 3,063 tokens in total. These timings are single observations. The deterministic follow-ups, approvals, tracking and cancellation did not consume additional model requests.

## Observations

| Check | Observed result |
|---|---|
| Local suite | 41 passed in 25.45 seconds on the final run. All 14 original tests remained unchanged. The 27 additions cover checkout and Genie. Ruff and the TypeScript/Vite production build passed. |
| Public access | Home and evaluator token returned 200. Unauthenticated POST /mcp returned 401 JSON without redirection. Authenticated MCP Inspector returned 25 dishes at R001. Two concurrent users saw only their own city's restaurants. |
| Independent MCP | All eight tools had input and output schemas and worked with the official client. Invalid swaps retained the original lines. Another user could neither place nor cancel the owner's order. |
| Exact boundary | R001 quantities (3,1,3), (2,3,2) and (1,5,1) for D0001, D0005 and D0009 produced ₹1,999, ₹2,000 and ₹2,001 in separate empty carts. Only ₹2,001 needed a second approval. Concurrent placements returned the same order ID. |
| Live expiry | A ₹2,058 preview received its first approval before the deployment update. After 302 seconds, submitting both IDs against the updated production origin returned expired. The cart remained ₹2,058 and a new preview issued a different ID. |
| Live approval race | Simultaneous click and typed yes for the ₹2,058 preview created zero orders. A fresh click and haan for the second approval produced exactly one. Cancellation persisted. No approval IDs appeared in the chat stream. |
| Live Hinglish in both modes | The trace showed search, menu, add and preview. D2114 cost ₹272 with a 19-minute estimate. D1523 declared peanut. The ₹544 edit failed and invalidated the first approval. A ₹550 order limit followed by a fresh yes produced one order. Tracking SSE returned the correct ID and cancellation succeeded. |
| Additional basic commands | A milder swap replaced D1216 at spice 4 with D1203 at spice 3. Pune paneer biryanis and “Spice House 7” produced no match with empty carts. R007 is Dosa Junction 7. The budget boundary and description filtering were exercised separately. |
| Browser | Fresh Chrome contexts at 1366×850 and 390×844 completed signup, checkout, blocked edit, budget recovery, confirmation, tracking, cancellation, reload and menu selection locally and on the public domain. |
| Local failure tests | Simulated model failure, malformed action, 429 cooldown, unverified key, changed profile, expiry, price changes, closed restaurant and competing writes. The delivery timeline used controlled timestamps locally. |

These are engineering checks. No official intent pass rate or evaluation score is claimed. The basic parser covers a limited vocabulary when Groq is disabled. A failed model request pauses the turn. Availability remains subject to provider quotas.

## File guide

| Changed file | Purpose |
|---|---|
| api/index.py | Makes the Genie and order endpoints available before the MCP mount. |
| backend/catalogue.py | Filters by spice and quantity, ranks eligible options and explains exclusions. |
| backend/constraints.py | Resolves diets, allergen union, order caps and strict price comparisons. |
| backend/commerce.py | Serializes cart changes, rebuilds totals and issues previews with a snapshot and expiry. |
| backend/orders.py | Consumes approvals, deduplicates placement, advances simulated deliveries and enforces ownership. |
| backend/database.py | Adds checkout state, orders and model usage tables. |
| backend/schemas.py | Defines the additional validated inputs, cart lines, suggestions and order results. |
| backend/mcp_server.py | Registers the full typed tool set behind the existing bearer check. |
| backend/genie.py | Orchestrates real MCP calls, consent, streamed results and tracking. |
| backend/interpreter.py | Contains the bounded Groq request, quota checks, language validation and limited basic parser. |
| requirements.txt and requirements-dev.txt | Move HTTPX into the runtime dependencies for the server. |
| scripts/migrate_checkout.py | Creates the additional tables on an existing installation. |
| scripts/order_smoke.py | Calls all eight tools outside Genie and reproduces exact threshold cases. |
| scripts/approval_smoke.py | Races button and typed approvals through the web endpoint. |
| scripts/expiry_smoke.py | Waits for real preview expiry and verifies safe recovery. |
| scripts/chat_smoke.py | Exercises Hinglish, a blocked edit and recovery, tracking and cancellation over HTTP. |
| tests/test_checkout.py | Checks cart and order behavior with PostgreSQL, including concurrency and changed data. |
| tests/test_genie.py | Checks consent, interpretation, fallback boundaries, quota handling and recovery. |
| frontend/src/App.tsx | Handles authentication and opens the signed-in chat. |
| frontend/src/Actions.tsx and frontend/src/Preferences.tsx | Render inline controls and the shared profile fields. |
| tests/test_site.py | Checks site commands, cart references, stale profile drafts, scoped reviews and model routing. |
| frontend/src/Genie.tsx | Displays the stream, review, cart controls, mobile drawer and tracking. |
| frontend/src/genie.css | Styles the responsive chat, cart and order screens. |
| frontend/public/food/dosa.jpg, paneer.jpg, vada-pav.jpg and chole.jpg | Local illustrative thumbnails for four dish families. |
| frontend/public/food/credits.txt | Records image authors, licenses and sources. |
| docs/desktop-review.png and docs/mobile-budget.png | Capture the deployed synthetic preview and blocked edit. The embedded photo is credited in the [image notices](frontend/public/food/credits.txt). |
| README.md | Provides current setup, usage and verification commands. |
| ARCHITECTURE.md | Describes the data flow, guardrails, checkout protocol and limits. |
| DECISIONS.md | Records design choices and defects found during the slice. |
| SLICE2.md | Records this review, evidence and remaining limitations. |
