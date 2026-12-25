# Twiggy Genie

[Open the demo](https://twiggy-genie-red-chi.vercel.app/) · [Verification and file guide](SLICE1.md) · [Engineering decisions](DECISIONS.md)

Slice 1 provides a PostgreSQL-backed catalogue, user profiles and two authenticated MCP tools. Use only synthetic demo data. Checkout, chat, order tracking, model usage and official intent evaluation belong to later slices.

## Try the deployed service

1. Send the sample profile below to `POST https://twiggy-genie-red-chi.vercel.app/api/eval/token`. No website signup is required.
2. In MCP Inspector, choose Streamable HTTP and enter `https://twiggy-genie-red-chi.vercel.app/mcp`. Set the bearer token from the JSON response.
3. List the tools. Call `get_menu` with restaurant_id R001 or `search_restaurants` with query Dosa. Browse the public demo in a separate browser session to try the website.

To repeat the deployed checks from a configured Python environment, run the command below. It creates fresh synthetic users and does not require Vercel credentials.

```text
python -m scripts.smoke https://twiggy-genie-red-chi.vercel.app
```

## Run locally

Use Python 3.11+, Node 24, PostgreSQL and the original [v1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip). Keep the ZIP outside the repository. Set DATABASE_URL in the process environment to a dedicated local PostgreSQL database. The seed creates tables and upserts catalogue rows in a single transaction. It checks the archive checksum and preserves user records.

From the repository root in an activated virtual environment, run these commands.

```text
python -m pip install -r requirements-dev.txt
python -m scripts.seed <path-to-the-original-zip>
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

Run the integration suite against a seeded local database. It creates synthetic users. Run the smoke test against a running application. It creates three evaluator users, checks bearer authentication and exercises both tools with the official Python client.

```text
python -m pytest -q
python -m scripts.smoke http://127.0.0.1:8123
npm run build --prefix frontend
```

## Production checklist

Use a personal [Vercel Hobby](https://vercel.com/docs/plans/hobby) project and [Neon Free](https://neon.com/pricing) only. Confirm remaining free usage and decline any trial, billing or payment requirement. Seed the dedicated database once from a trusted local terminal with the direct connection. Set the pooled TLS connection as the server-only DATABASE_URL in production. Do not bundle it into the Vite build. The MCP allowlist reads VERCEL_PROJECT_PRODUCTION_URL and VERCEL_URL. PUBLIC_HOST can supply the exact production hostname without a scheme if needed.

Deploy from the repo root with vercel.json. Verify the production domain from a signed-out browser and rerun the smoke test with the production origin after idle. Check HTTP status, redirects, JSON response types and the MCP Inspector menu result. The first production release used the Vercel CLI and a clean Git archive. Publishing a later commit to GitHub does not automatically deploy it.

## Credits

Original frontend with React, Tailwind CSS, Base UI buttons and Lucide icons. See [third-party notices](THIRD_PARTY_NOTICES.md). Dataset supplied for AccioJob India AI Open. The seed reads the archive locally and excludes untrusted restaurant descriptions. No third-party app, template or food images are included.
