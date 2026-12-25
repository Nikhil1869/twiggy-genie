# Slice 1 engineering log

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

Neon reported the personal organization as Free. Singapore was the closest listed Asia-Pacific option to the target cities. Configure Vercel's [single Hobby region](https://vercel.com/docs/functions/configuring-functions/region) as [sin1](https://vercel.com/docs/regions) to keep the API near the database. Limit Neon compute to 0.25–0.5 CU and retain automatic suspension. Use a direct connection during seed and a pooled URL for the application. Local FastAPI tests against Neon establish database compatibility, while actual deployed latency and uptime still need measurement.
