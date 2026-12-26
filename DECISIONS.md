# Engineering log

## Slice 4

**Problem.** The original run substituted unrelated food for nine requests. The Slice 3 fix improved exact store and category handling, but the seven-case retest left 24, 31 and 38 unverified. The v1 catalogue has 25 open Chinese dishes in Chennai, 75 in Bengaluru and 25 in Mumbai. Every one declares soy. The correct initial response in those cities is an explicit conflict. Wider options require the user to ask.

**Decision.** Keep explicit requests grounded in the imported vocabulary and apply the same restriction checks to both language paths. The server now carries quantities through selections, including “for two”, and supports Hinglish alternatives, selection and order-scoped budget revision. Generic food wording outside the grammar can still require Groq. The local parser is intentionally bounded. Negation, unfamiliar spellings, multiple dishes and cross-language follow-ups remain important test areas.

**Preference memory.** Store only confirmed taste choices alongside existing profile settings. Cooking intensity and cuisine affect ranking, never eligibility. Avoid silently inferring preferences from orders or conversation. The customer can edit or clear them. A fresh session test verified persisted preferences, rejected a ₹544 edit against a lower cap and completed one order after an explicit limit increase and a fresh approval.

**Evidence.** [Separate full rerun](evals/slice4.md) on b640fa7 passed 32/40. New passes were 13, 17, 24, 27, 31 and 38. The original 26 passes were retained. Changed route accounting requires a successful search event for the catalogue path and provider usage for Groq. The new wording for no match still earns no credit. Regrading the baseline returned identical case scores. Do not attribute the improvement solely to the latest revision because the comparison includes the Slice 3 fix as well.

**Remaining gaps.** Case 5 cannot exercise the requested Pune office order and case 6 names an absent store. Cases 10 and 40 lack matching open Chinese menus in Hyderabad. Cases 15 and 29 lack the requested chicken biryani in Delhi and Pune. Cases 20 and 34 lack matching desserts in Mumbai and Hyderabad. These eight are uncredited. No city was silently changed. Catalogue checks cannot verify physical kitchen conditions or subjective preferences. The predicted suite from Slice 3 is distinct from any private judge suite.

**Budget.** The fresh 40-case run used four Groq requests. A separate live Hinglish request used one more. At 05:11 UTC on 26 December 2026, the rolling usage table showed 65 calls and 66,588 tokens across all app activity, leaving ten calls and 83,412 tokens under the app ceilings. This is a snapshot. Free services can sleep or throttle. No billing or upgrade was enabled.

**File guide.** backend/language.py handles common requests. backend/catalogue.py ranks eligible results. backend/site.py parses preference and selection commands. backend/schemas.py validates optional profile fields. backend/genie.py manages scoped alternatives and stream labels. frontend/src/Preferences.tsx adds editable taste fields. frontend/src/Genie.tsx and genie.css render the saved settings and review. tests/test_language.py adds 18 cases. scripts/site_smoke.cjs checks mobile and desktop reload and review. scripts/context_smoke.py exercises live contextual alternatives and Hinglish. evals/collect.py accepts a bounded reserve, evals/grade.py checks route evidence and evals/slice4.py compares the immutable baseline with slice4-live.json to produce slice4-results.json and slice4.md. README.md and ARCHITECTURE.md document operation. The docs folder contains the two review captures, interview guide, walkthrough and submission draft.

## Slice 3 evaluation

The immutable v1 inputs produced 40 completed interactions across 13 distinct texts. Scoring uses a separate catalogue reader and the observed tool stream, preview and order history. There is no private judge access. The 15 inferred scenarios follow the prompt's risk list. Local provider faults are explicitly separate from production observations. The scripted customer chooses the first menu-verified suggestion and approves a displayed preview. This exposes incorrect proposals even when the safeguards allow the order.

### Failures on e532a23

* Case 6 asked for Spice House 7. The agent selected D2106 from Sweet Corner 85 and the script confirmed it. The named place does not exist. The catalogue's R007 is Dosa Junction 7. A missing or weak model query could allow a citywide search, and the original agent never checked the resulting restaurant against the wording.
* Cases 10, 17, 24, 31 and 38 requested Chinese food without soy. The agent offered unrelated cuisine without flagging a substitution. Cases 13, 20 and 27 returned street food for dessert. All eight mismatches were confirmed by the script. Price and allergy checks alone could not detect this failure. The original traces do not contain raw model output. Local tests reproduced the failure mode by dropping a search term, without claiming to know the model's exact parse.
* Cases 5, 15, 29, 34 and 40 earned no credit. No matching Pune paneer biryani can exercise the office approval at the stated budget. Delhi and Pune lack an open chicken biryani match. In Hyderabad the initial dessert request reported a tree-nut conflict without showing a matching dessert, and egg fried rice yielded no match without demonstrating an egg warning. The grader does not promote these to successes. The separate boundary and injection probes cannot repair the official fixtures.

### Fix and limits

Release 9841f8a resolves an explicit “from” phrase to one exact open restaurant in the current city. It derives cuisine filters from catalogue categories, retaining narrower dish terms. A missing store clears stale choices and requests another restaurant. This adds a lookup and can be conservative with unfamiliar phrasing. Ambiguous multi-cuisine requests and free-form restaurant wording remain limitations. There are no intent-ID branches in the service.

The deployed retest covered 6, 10, 13, 17, 20, 27 and 34. Two matching desserts and one explicit soy refusal passed. The other four had no matching restaurant or category and remain uncredited. Cases 24, 31 and 38 did not receive a fresh Groq call. Replacing the baseline with selected retries would overstate confidence. The first run and retests remain separate. No financial charge was inferred from token counts.

At 02:30 UTC on 26 December 2026, the read-only rolling usage check showed 60 calls and 61,247 tokens, including earlier work. This left 15 calls and 88,753 tokens under the app limits. The walkthrough reserve is a collection stop condition, not a guarantee against other users. No billing or plan changes were made.

### Evidence and file guide

* backend/catalogue.py resolves requested categories. backend/genie.py enforces the store and cuisine in the actual MCP search. tests/test_scope.py checks missing model fields, exact names, catalogue filters and timeout recovery. .vercelignore keeps evaluation evidence out of deployment artifacts.
* evals/collect.py runs and checkpoints live turns and reads provider usage. evals/live.json and evals/retest.json retain redacted first attempts and retests. evals/grade.py independently checks the v1 catalogue and state transitions. evals/probes.py runs direct MCP, concurrency, replay, injection, delivery and expiry checks. evals/probes.json records their results.
* evals/regression.json retains test names and outcomes without host metadata. evals/report.py generates evals/results.json and evals/report.md offline. README.md contains metrics and reproduction commands. This log records failures and the implementation choices they changed.

## Slice 2

- A greeting shortcut could only address a few phrases. Add a general chat response to the same strict Groq schema, separate from every tool action. Pass only short excerpts of recent conversational turns for follow-ups. The model initially classified a direct Hinglish meal request as browsing under this broader prompt. Naming the proposed action prepare_cart clarified that it can prepare a review without placing an order. Both browser chat and the original single-turn ordering test passed in production.

- Keep a checkout version as well as a cart revision. A rejected proposal or first high-value approval changes consent even when no quantity changes. A click and a simultaneous typed yes must count once.
- Use a five-minute database expiry and a separate high-value challenge. Replaying a successful placement returns the order recorded under the unique confirmation ID. The web stream omits both IDs.
- Preserve the cart on a blocked edit. A retry is scoped to the proposal. A later MCP edit could leave an outdated retry available. Invalidation now discards it.
- The initial preview pushed confirmation below the visible area. Show choices when selection is needed and scroll to the current review. A browser check initially targeted a hidden trace message. It now waits for the visible reply.
- Checking expiry during a private read could advance the version just before a user clicked refresh. The preview tool now validates that request directly. A regression covers refreshing in one turn.
- Keep model parsing separate from tool execution and permission to order. The first deployment used labeled basic mode. After checking the Groq Free plan and actual limits, enable the production secret with lower application quotas. Direct tools remain independent.
- The first real model call interpreted a direct Hinglish food request as a search. The original smoke test would have selected the first result itself, hiding the difference. Clarify the distinction between requesting food and requesting options in the model prompt. Require the complete sequence of four streamed tool results from one turn. Checkout still requires separate user approval.

## Slice 1

## Scope and cost

The local implementation uses a separate PostgreSQL 17 cluster bound to loopback. It does not change the existing PostgreSQL service. The application uses no model, paid API, trial, permanent worker or keep-alive traffic. Cloud account plans, availability and billing remain unverified.

## Data decisions

- Keep the original IDs and zero spice values. Exclude restaurant descriptions during projection. This sacrifices descriptive search while preventing those fields from entering model or tool output.
- Preserve omitted budgets as null. A default of zero or a guessed positive cap changes task semantics. Unknown allergen aliases are rejected explicitly.
- Use precise coordinates if provided together. A text address alone is not geocoded. Otherwise average all restaurant coordinates in the city and estimate straight-line travel at 20 km/h rounded upward. Add each dish's prep time. R085 D2114 measures 12 + 7 = 19 minutes in this example.
- Use is_open as the fixture availability flag. The menu remains readable for closed stores.
- Use opaque, expiring sessions. Passwords use Argon2 and the database stores token digests. The MCP mount independently verifies a bearer on each request. Its request context is scoped to a single authenticated user. Run the SDK in stateless HTTP mode and keep application data in PostgreSQL.
- Map /mcp and /api routes to a single FastAPI entry. The MCP SDK owns the literal /mcp path. The app mounts it at the root after registering REST routes. Verify production routing before calling this deployed.

## Bugs found during testing

1. A test harness restarted the same SDK session manager for every test. One case ran and 12 errored at startup. One server lifecycle with per-test cookie clearing resolved this. Each case creates independent accounts.
2. The fresh-cart test received HTTP 503. SQLAlchemy interpreted attribute access to items as the collection method. Indexing the column by its name fixed the query. The regression asserts an empty list and revision zero for a newly issued user.

## AI assistance checked

Codex drafted the implementation and tests. Local checks used the supplied ZIP, PostgreSQL, MCP Inspector and the official Python client. The data contradicted the README on spice range, so the importer retains zero. The actual SDK lifecycle error changed the initial test design. No official intent pass rate or predicted score is reported.

## Cloud database

Neon reported the personal organization as Free. Singapore was the closest listed Asia-Pacific option to the target cities. Configure Vercel's [single Hobby region](https://vercel.com/docs/functions/configuring-functions/region) as [sin1](https://vercel.com/docs/regions) to keep the API near the database. Limit Neon compute to 0.25–0.5 CU and retain automatic suspension. Use a direct connection during seed and a pooled URL for the application. The [production verification notes](SLICE1.md) record the post-suspension check. Availability remains subject to free quotas.
