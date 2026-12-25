# Slice 2 review · 25 December 2026

[Live demo](https://twiggy-genie-red-chi.vercel.app/) · [Desktop preview](docs/desktop-review.png) · [Mobile budget recovery](docs/mobile-budget.png) · [How to rerun checks](README.md#reproduce-checks)

**Pending live Groq verification.** Application release `49098ae` runs on Vercel Hobby with Neon Free. No paid services, upgrades or billing activation were used. Actual billed cost has not been measured. The deployment advertises basic commands because no verified Groq Free account key and limits were available.

## Observations

| Check | Observed result |
|---|---|
| Local suite | 41 passed in 43.52 seconds. All 14 original tests remained unchanged. The 27 additions cover checkout and Genie. Ruff and the TypeScript/Vite production build passed. |
| Public access | Home and evaluator token returned 200. Unauthenticated POST /mcp returned 401 JSON without redirection. Authenticated MCP Inspector returned 25 dishes at R001. Two concurrent users saw only their own city's restaurants. |
| Independent MCP | All eight tools had input and output schemas and worked with the official client. Invalid swaps retained the original lines. Another user could neither place nor cancel the owner's order. |
| Exact boundary | R001 quantities (3,1,3), (2,3,2) and (1,5,1) for D0001, D0005 and D0009 produced ₹1,999, ₹2,000 and ₹2,001 in separate empty carts. Only ₹2,001 needed a second approval. Concurrent placements returned the same order ID. |
| Live expiry | A ₹2,058 preview received its first approval before the deployment update. After 302 seconds, submitting both IDs against the updated production origin returned expired. The cart remained ₹2,058 and a new preview issued a different ID. |
| Live approval race | Simultaneous click and typed yes for the ₹2,058 preview created zero orders. A fresh click and haan for the second approval produced exactly one. Cancellation persisted. No approval IDs appeared in the chat stream. |
| Live basic Hinglish | The trace showed search, menu, add and preview. D2114 cost ₹272 with a 19-minute estimate. D1523 declared peanut. The ₹544 edit failed and invalidated the first approval. A ₹550 order limit followed by a fresh yes produced one order. Tracking SSE returned the correct ID and cancellation succeeded. |
| Additional basic commands | A milder swap replaced D1216 at spice 4 with D1203 at spice 3. Pune paneer biryanis and “Spice House 7” produced no match with empty carts. R007 is Dosa Junction 7. The budget boundary and description filtering were exercised separately. |
| Browser | Fresh Chrome contexts at 1366×850 and 390×844 completed signup, checkout, blocked edit, budget recovery, confirmation, tracking, cancellation, reload and menu selection locally and on the public domain. |
| Local failure tests | Simulated model failure, malformed action, 429 cooldown, unverified key, changed profile, expiry, price changes, closed restaurant and competing writes. The delivery timeline used controlled timestamps locally. |

These are engineering checks. No official intent pass rate, real model latency, token count or evaluation score is claimed. The basic parser covers a limited vocabulary. Real Groq inference still requires the Free plan, the model, organization limits and a server secret. The documented --require-groq smoke test checks that path. Availability remains subject to provider quotas.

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
| frontend/src/App.tsx | Routes authenticated users to chat and connects the catalogue and profile screens. |
| frontend/src/Genie.tsx | Displays the stream, review, cart controls, mobile drawer and tracking. |
| frontend/src/genie.css | Styles the responsive chat, cart and order screens. |
| frontend/public/food/dosa.jpg, paneer.jpg, vada-pav.jpg and chole.jpg | Local illustrative thumbnails for four dish families. |
| frontend/public/food/credits.txt | Records image authors, licenses and sources. |
| docs/desktop-review.png and docs/mobile-budget.png | Capture the deployed synthetic preview and blocked edit. The embedded photo is credited in the [image notices](frontend/public/food/credits.txt). |
| README.md | Provides current setup, usage and verification commands. |
| ARCHITECTURE.md | Describes the data flow, guardrails, checkout protocol and limits. |
| DECISIONS.md | Records design choices and defects found during the slice. |
| SLICE2.md | Records this review, evidence and remaining limitations. |
