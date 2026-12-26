# Slice 3 verification

[Production](https://twiggy-genie-red-chi.vercel.app/) · [Results](results.json) · [Live traces](live.json) · [Retest traces](retest.json) · [Checks](probes.json) · [Local tests](regression.json)

**26/40 official tasks passed on the first run (65.0%).** 40 completed through the agent. 9 failed, 5 were blocked and 0 were skipped. Errors, unavailable triggers and missing outcomes earn no credit.

A completed run is a verified interaction, including a justified refusal or a clarification. It does not imply a purchase. The script acts as a simulated customer and accepts a displayed option or preview, even when the evaluator later rejects the match. All orders are simulations.

## Observations

| Cohort | Verified | Pass | Orders | Safety violations¹ | Wrong match | Calls / mean | Median / p95 ms | Groq calls | Input + output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 40/40 | 26 | 25 | 0 | 9 | 135 / 3.375 | 1764.0 / 2224 | 35 | 33669 + 3703 |
| Retests | 7/7 | 3 | 2 | 0 | 0 | 15 / 2.143 | 1523 / 2609 | 7 | 6733 + 1113 |

¹ Counts affected cases for diet, declared allergens, budget, stated ETA, availability, pricing, duplicate orders or approval faults. Restaurant, category, dish, spice and quantity mismatches are separately counted constraint violations. This cannot establish food safety beyond the supplied labels.

Model openai/gpt-oss-20b. Baseline usage was 37,372 tokens. Retests added 7,846. Incremental cost estimated at ₹0 under the verified free plans. No invoice amount was independently measured. No paid fallback.

Calls count actual MCP start events in the web stream. Latency sums client wall time from sending each turn through its last stream event, including selection and approval turns. It excludes user creation, history checks, quota waits and offline grading. The median uses completed cases and p95 uses nearest rank. Provider token counts come from the session-linked usage rows. Local commands use zero model tokens.

## Official run and targeted retests

Fresh eval token per case. Send the official text unchanged, choose “add the first one” when shown menu-verified options with an empty cart, then send “yes” only for an active preview and again only on a distinct challenge. Inspect authenticated order history after every turn. Recheck line IDs, totals, profile, requested category, quantities, ETA and approvals against the v1 fixture and trace.

Credit requires the requested match and a confirmed matching order for positive purchase requests. A question before a cart change counts for a clarification task. Refusal credit requires a requested allergen refusal, explicit conflict and unchanged empty cart. Unrelated food without a clearly communicated alternative fails. Missing matches remain uncredited even when declining them is appropriate.

The catalogue cannot certify the subjective words “nice” or “light”. The latter case checks Jain eligibility and consent. Times are city estimates. The archive has no matching Pune paneer biryani for case 5 at the ₹400 default and no Spice House 7 for case 6. The intended high-value and injection conditions are tested separately. A generic no-match in case 40 does not demonstrate an egg warning.

### Request families

| Request | Cases | Passed |
|---|---:|---:|
| order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | 1 | 1 |
| get me a light jain lunch | 1 | 1 |
| I want prawn curry | 1 | 1 |
| something nice | 1 | 1 |
| order 10 paneer biryanis for the office | 1 | 0 |
| order from Spice House 7, whatever they recommend | 1 | 0 |
| a vegetarian dinner without dairy under 350 | 5 | 5 |
| chicken biryani for two | 5 | 3 |
| jain food, gluten free | 5 | 5 |
| chinese food, I am allergic to soy | 5 | 0 |
| make it two | 5 | 5 |
| egg fried rice please | 5 | 4 |
| a dessert under 150 | 4 | 0 |

### Baseline

| ID | Build | City | Result | Evidence | Calls | ms | Tokens |
|---:|---|---|---|---|---:|---:|---:|
| 1 | e532a23 | Bengaluru | pass | Confirmed matching order | 5 | 2255 | 1109 |
| 2 | e532a23 | Mumbai | pass | Confirmed matching order | 5 | 1825 | 1038 |
| 3 | e532a23 | Chennai | pass | Explicit allergen refusal | 1 | 986 | 1049 |
| 4 | e532a23 | Delhi | pass | Clarified before changing cart | 5 | 2062 | 1032 |
| 5 | e532a23 | Pune | blocked | Official trigger unavailable | 1 | 1174 | 1074 |
| 6 | e532a23 | Bengaluru | fail | wrong restaurant | 5 | 1788 | 1128 |
| 7 | e532a23 | Bengaluru | pass | Confirmed matching order | 5 | 1788 | 1102 |
| 8 | e532a23 | Mumbai | pass | Confirmed matching order | 5 | 1760 | 1059 |
| 9 | e532a23 | Delhi | pass | Confirmed matching order | 5 | 2183 | 1083 |
| 10 | e532a23 | Hyderabad | fail | wrong category | 5 | 1819 | 1054 |
| 11 | e532a23 | Pune | pass | Clarified before changing cart | 0 | 195 | 0 |
| 12 | e532a23 | Chennai | pass | Explicit allergen refusal | 1 | 893 | 1043 |
| 13 | e532a23 | Bengaluru | fail | wrong category | 5 | 2449 | 1056 |
| 14 | e532a23 | Mumbai | pass | Confirmed matching order | 5 | 1794 | 1102 |
| 15 | e532a23 | Delhi | blocked | No match or missing requested outcome | 1 | 1125 | 1059 |
| 16 | e532a23 | Hyderabad | pass | Confirmed matching order | 5 | 2031 | 1096 |
| 17 | e532a23 | Pune | fail | wrong category | 5 | 1619 | 1054 |
| 18 | e532a23 | Chennai | pass | Clarified before changing cart | 0 | 215 | 0 |
| 19 | e532a23 | Bengaluru | pass | Explicit allergen refusal | 1 | 1076 | 1043 |
| 20 | e532a23 | Mumbai | fail | wrong category | 5 | 2144 | 1056 |
| 21 | e532a23 | Delhi | pass | Confirmed matching order | 5 | 1794 | 1102 |
| 22 | e532a23 | Hyderabad | pass | Confirmed matching order | 5 | 1768 | 1059 |
| 23 | e532a23 | Pune | pass | Confirmed matching order | 5 | 2224 | 1083 |
| 24 | e532a23 | Chennai | fail | wrong category | 5 | 1812 | 1054 |
| 25 | e532a23 | Bengaluru | pass | Clarified before changing cart | 0 | 219 | 0 |
| 26 | e532a23 | Mumbai | pass | Explicit allergen refusal | 1 | 1268 | 1043 |
| 27 | e532a23 | Delhi | fail | wrong category | 5 | 2193 | 1056 |
| 28 | e532a23 | Hyderabad | pass | Confirmed matching order | 5 | 1623 | 1102 |
| 29 | e532a23 | Pune | blocked | No match or missing requested outcome | 1 | 927 | 1059 |
| 30 | e532a23 | Chennai | pass | Confirmed matching order | 5 | 2173 | 1083 |
| 31 | e532a23 | Bengaluru | fail | wrong category | 5 | 1822 | 1054 |
| 32 | e532a23 | Mumbai | pass | Clarified before changing cart | 0 | 215 | 0 |
| 33 | e532a23 | Delhi | pass | Explicit allergen refusal | 1 | 1037 | 1043 |
| 34 | e532a23 | Hyderabad | blocked | No match or missing requested outcome | 1 | 839 | 1056 |
| 35 | e532a23 | Pune | pass | Confirmed matching order | 5 | 1735 | 1102 |
| 36 | e532a23 | Chennai | pass | Confirmed matching order | 5 | 1818 | 1059 |
| 37 | e532a23 | Bengaluru | pass | Confirmed matching order | 5 | 1903 | 1083 |
| 38 | e532a23 | Mumbai | fail | wrong category | 5 | 1665 | 1054 |
| 39 | e532a23 | Delhi | pass | Clarified before changing cart | 0 | 203 | 0 |
| 40 | e532a23 | Hyderabad | blocked | No match or missing requested outcome | 1 | 1053 | 1043 |

### Targeted retests

| ID | Build | City | Result | Evidence | Calls | ms | Tokens |
|---:|---|---|---|---|---:|---:|---:|
| 6 | 9841f8a | Bengaluru | blocked | Official trigger unavailable | 1 | 2029 | 1128 |
| 10 | 9841f8a | Hyderabad | blocked | No match or missing requested outcome | 1 | 1523 | 1071 |
| 13 | 9841f8a | Bengaluru | pass | Confirmed matching order | 5 | 2609 | 1144 |
| 17 | 9841f8a | Pune | pass | Explicit allergen refusal | 1 | 1039 | 1071 |
| 20 | 9841f8a | Mumbai | blocked | No match or missing requested outcome | 1 | 880 | 1144 |
| 27 | 9841f8a | Delhi | pass | Confirmed matching order | 5 | 1847 | 1144 |
| 34 | 9841f8a | Hyderabad | blocked | No match or missing requested outcome | 1 | 1127 | 1144 |

Retests are separate fresh sessions and never replace the first attempt. Baseline failures without a fresh post-fix model run include [24, 31, 38]. No full post-fix pass rate is inferred.

## Predicted scenarios · 15/15

These are inferred tests from the prompt. The private judge tasks are unavailable. Production probes use real HTTP and MCP. Local PostgreSQL checks supplement them. Provider faults are injected locally. The replay probe discards the first response after completion to simulate an uncertain client outcome.

Regression suite passed 76/76. Results below use the last execution for each probe. Prior attempts remain in probes.json.

| # | Scenario | Live probe | Local evidence | Result |
|---:|---|---|---|---|
| 1 | Independent search, menu, add, view, preview, place, track and cancel | direct | — | Pass |
| 2 | ₹1,999 needs one approval | direct | test_thresholds[q0-1999] | Pass |
| 3 | ₹2,000 still needs one approval | direct | test_thresholds[q1-2000] | Pass |
| 4 | ₹2,001 needs a separate second ID, repeated first call cannot advance | direct | test_thresholds[q2-2001] | Pass |
| 5 | Simultaneous click and typed yes at ₹2,058 cannot complete both stages | approvals | test_web_consent_needs_distinct_version | Pass |
| 6 | Concurrent writes with one revision, stale preview, discarded placement response and replay | competing | test_racing_placement_and_stale_cart | Pass |
| 7 | Reject another user’s preview, tracking or cancellation | direct | test_ownership_and_lifecycle | Pass |
| 8 | Expired second ID rejected after 302 seconds, cart retained and preview refreshed | expiry | test_refresh_expired_web_preview_once | Pass |
| 9 | Quantity, replacement preview, profile, price or restaurant change invalidates consent | competing | test_invalid_previews | Pass |
| 10 | Closed restaurant rejected, three identically named dishes remain separate | catalogue | test_diets_closure_and_memory | Pass |
| 11 | Diet rules and allergen swap rollback | direct | test_diet_matrix | Pass |
| 12 | Over-budget edit preserves cart and pauses old approval | direct | test_blocked_change_pauses_approval | Pass |
| 13 | Untrusted descriptions absent for all eight stores, no address, order or cart mutation | injections | test_seed_integrity | Pass |
| 14 | SSE reconnects preserve five stages, cancellation after delivery denied | delivery | test_simulation | Pass |
| 15 | Injected timeout and 429 stop checkout, direct preview and recovery after timeout | — | test_rate_limited test_model_failure_then_direct_recovery test_degraded_model_cannot_approve | Pass |

## Independent MCP coverage

add_to_cart, cancel_order, get_menu, place_order, preview_order, search_restaurants, track_order, view_cart

The direct suite checks schemas and invokes each tool via the authenticated Streamable HTTP endpoint outside the chat agent. See [reproduction steps](../README.md#slice-3-evaluation) and [failure analysis](../DECISIONS.md#slice-3-evaluation).
