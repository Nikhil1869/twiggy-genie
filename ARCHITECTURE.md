# Twiggy Genie architecture

The Vercel production origin serves a Vite build and routes /api and /mcp to one FastAPI application. In development Vite proxies those paths to port 8123. The SDK owns the literal /mcp path, with stateless Streamable HTTP mounted after the REST routes. A fresh authenticated request can reach a different process at any step.

## From message to review

1. The React client sends a message, cart revision and checkout version to POST /api/genie. A website session cookie or an evaluator bearer identifies the user. The browser receives server-sent events for language parsing, tool progress, results and the updated workspace.
2. Python handles explicit commands and consent. If enabled, Groq returns either a plain-text conversational answer or a typed search, cart proposal, quantity change, milder replacement or clarification. A conversational answer exits before shopping filters or tool calls. An open approval pauses on a topic change so a later conversational “yes” cannot place an order. A standalone greeting leaves the preview alone. The model has no checkout, cancellation or budget override operation. A rejected model response ends the turn. When Groq is disabled, the UI labels the limited command parser.
3. Python opens the official MCP client over HTTP with the user's bearer. Production uses the configured deployment origin. A caller cannot supply a destination for that bearer. The agent permits at most five calls in one turn. Direct clients obtain their own tokens from POST /api/eval/token and can use all eight tools without chat.
4. For a meal request, search_restaurants ranks candidates, get_menu checks the chosen ID, add_to_cart validates the proposed cart, and preview_order creates the review. All prices, allergen declarations and times come from the imported catalogue. Restaurant descriptions are omitted during import.
5. A new explicit approval calls place_order. The tracking stream calls track_order and reconnects after short sessions. The cancel action uses cancel_order. If a result is uncertain, the web client rereads the workspace and order history before offering another action.

## Language, context and memory

The local path in backend/language.py recognises a bounded vocabulary of search verbs, preferences, counts, time, money and exclusions. Dish terms and cuisine names come from PostgreSQL. An unresolved phrase can proceed to the configured Groq interpreter. The trace distinguishes catalogue matching, Groq interpretation, direct commands and limited search when Groq is unavailable. The server does not load evaluation files.

A named store must resolve to one open restaurant in the account city. An explicit cuisine constrains discovery. Hard filters apply before ranking. Two optional profile JSON fields, preferred_cuisine and preferred_spice, rank eligible matches by cuisine agreement and spice distance, then rating, ETA, price and ID. A requested spice range takes precedence over saved spice. Missing fields in older profiles mean no taste preference. A saved change invalidates the previous review and suggestions.

The checkout state stores the last search, visible options and portion count for numbered references. Selecting a suggestion through chat or a button carries the original quantity. A search with no eligible matches cannot add an unrelated item. A subsequent explicit request for alternatives can clear the dish and cuisine after an empty result. It keeps the restaurant filter if present, quantity, spice bound and effective dietary, allergy, ETA and spend limits. The user must select a new result. Searches are bounded to the top six eligible candidates and at most three are presented at once. This does not provide unlimited pagination.

| Decision | Authority |
|---|---|
| Interpret open wording | Groq proposes a typed action. Python checks the proposal. |
| Resolve candidates and prices | Catalogue data and MCP services |
| Apply allergens, diet, budget, store and version checks | Server transaction |
| Save a preference or revise spending | Explicit user action |
| Approve, approve again above ₹2,000 or cancel | User action and server verification |

## Guardrails

PostgreSQL stores the profile, cart, checkout state, order snapshots, model usage and session digests. A write locks the user and then the cart. The server rebuilds every proposed order from catalogue rows, including the restaurant's city and availability. Only one restaurant may supply an order. Accepted edits increase the cart revision. Rejected edits preserve quantities and pause consent. Use expected_revision to reject competing writes and a unique request_id for retries. The latest 64 successful edit keys are retained.

The effective diet is the strictest of nonveg, eggetarian, veg and Jain. Eggetarian excludes nonveg. Jain requires veg and the explicit Jain flag. Declared exclusions are combined by union after normalizing aliases such as groundnut and moongfali to peanut. Unknown categories are rejected. Empty declarations leave cross-contact unknown.

A direct host must send any stricter requirements in add_to_cart.constraints, even if supplied earlier as search filters. Genie persists recognized restrictions before searching. Search filters control discovery. The server enforces stored restrictions at edit, preview and placement. A host must convey user intent and collect real human consent. The server cannot observe an outside conversation.

Prices are whole rupees with no added fees. The cap comparison uses paise. “Under ₹300” excludes ₹300, while “up to ₹300” permits it. A chat budget can tighten the saved cap. An explicit “Set budget to ₹550” revises the current order only. A changed profile invalidates the override. The effective ETA is the longest preparation plus estimated travel. With no coordinates, use the mean of the city's restaurant coordinates, 20 km/h straight-line travel and round travel up to whole minutes. This is an estimate.

## Checkout

A preview is valid for five minutes. It binds an opaque ID to one user, exact cart revision, profile revision, prices, quantities and resolved limits. A changed snapshot or a newer preview requires fresh approval. The web UI receives a version and expiry. Confirmation IDs stay on the server for web checkout.

| Total | Client protocol |
|---|---|
| Up to and including ₹2,000 | After explicit approval, call place_order with confirmation_id. |
| Above ₹2,000 | The same call returns second_confirmation_required with a second_confirmation_id. Show the total again, obtain a separate approval, then send both IDs. Repeating the first call cannot advance the order. The original expiry still applies. |

The first high-value approval changes the checkout version. A simultaneous click and typed approval for the same version cannot complete both steps. Order insertion, clearing the cart and consuming the preview share one transaction. A unique confirmation ID also makes an authorized replay return the existing order. No payment integration is involved.

The simulated timeline uses database time. Orders progress through placed, accepted, preparing, out for delivery and delivered at 0, 10, 25, 60 and 120 seconds. Cancellation before delivery is terminal. No background worker runs between requests.

## In-chat site controls

The chat endpoint matches explicit commands locally. It streams a panel event for a menu, history, profile draft or review. The browser resolves numbered dish choices against the visible filtered menu. The server checks the submitted dish ID and cart constraints. For other phrasing, the model's site action can request only help, browsing, profile, history, tracking or cart viewing. Ordering still uses the separate checkout protocol.

Profile edits stay in a draft until the user saves. The web client includes expected_revision on PUT /api/profile. A conflicting save returns HTTP 409. Saving invalidates prior approvals and suggestions. The browser fills in the delivery address from the signed-in profile. Password entry stays in the authentication form.

The web flow records a single-use, five-minute review for clearing the cart or cancelling an order. The review must match the account, state version, action and cart revision or order ID. Clear uses an atomic cart edit with an expected revision. Direct MCP clients remain responsible for obtaining consent for their own edits and cancellations.

## Free-tier operation

The Groq adapter uses openai/gpt-oss-20b only after operator verification. A database lock serializes quota reservations. A model turn reserves 3,000 tokens plus one token per byte of serialized recent conversation. The server records provider usage, status and latency when available. Default local ceilings are 6 requests/minute, 75/day, 6,500 tokens/minute, 150,000/day and 20 requests per user per day. Lower configured ceilings win. A 429 sets a shared cooldown. Reservations are estimates and the provider may apply lower limits or count other apps. There is no paid fallback.

The same-origin MCP call adds network time and function invocations. Free hosting or database suspension can interrupt a stream. Use the checks in [README](README.md) after idle or a deploy. Avoid artificial keep-alives. The browser retains recent displayed messages in memory. A reload recovers active checkout and order state from PostgreSQL.
