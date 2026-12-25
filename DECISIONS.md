# Engineering log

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
