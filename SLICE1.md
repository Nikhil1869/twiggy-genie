# Slice 1 review

## File guide

| File | What it does |
|---|---|
| api/index.py | Starts FastAPI and the MCP lifecycle, handles REST reads, redacts validation errors and prevents caching. |
| backend/auth.py | Creates accounts and evaluator identities, checks sessions, updates profiles and reads the owned cart. |
| backend/database.py | Defines five PostgreSQL tables and connects using the configured database URL. |
| backend/schemas.py | Validates profiles, normalizes allergen aliases and declares typed tool results. |
| backend/catalogue.py | Shares search, menu, filtering and travel calculations between REST and MCP. |
| backend/mcp_server.py | Protects the MCP endpoint and exposes two typed tools. |
| scripts/seed.py | Checks the original ZIP and imports only approved fields in one transaction. |
| scripts/smoke.py | Runs real HTTP calls and checks concurrent city isolation with the official MCP client. |
| tests/test_foundation.py | Exercises database counts, sessions, profiles, ownership, catalogue and route behavior. |
| frontend/index.html | Provides the page and mounts the frontend. |
| frontend/src/App.tsx | Handles registration, login, preferences, restaurant search and menu browsing. |
| frontend/src/style.css | Styles desktop and mobile layouts, controls and visible keyboard focus. |
| frontend/vite.config.ts | Configures React, Tailwind and the local FastAPI proxy. |
| frontend/tsconfig.json | Enables strict TypeScript checks. |
| frontend/package.json | Declares frontend dependencies and build commands. |
| frontend/package-lock.json | Records resolved dependency versions for reproducible installation. |
| requirements.txt | Pins the Python runtime dependencies. |
| requirements-dev.txt | Adds test and HTTP client dependencies. |
| vercel.json | Describes the frontend build and backend route rewrites for production verification. |
| .gitignore | Excludes local databases, secrets, generated files and archives from Git. |
| .vercelignore | Excludes local state, development tools and tests from deployment. |
| README.md | Explains setup, evaluator access, test commands and production checks. |
| THIRD_PARTY_NOTICES.md | Preserves dependency license notices. |
| DECISIONS.md | Records tradeoffs, failures, corrections and AI assistance. |
| SLICE1.md | Summarizes this slice and observed checks. |

## Local evidence

- Original archive imported twice. Stored 120 restaurants, 3,000 dishes, six cities, nine closed stores and 430 zero-spice dishes.
- 14 PostgreSQL-backed integration cases passed. The Python SDK rejected anonymous access through the server and verified typed tools, filtered search and concurrent Bengaluru and Pune profiles.
- MCP Inspector CLI 2.13.0 returned R001 Chaat Hub 1 with 25 dishes and no tool error at the exact local /mcp endpoint.
- TypeScript and Vite production build passed. Chrome at 1366 × 850 and 390 × 844 completed signup, search, menu inspection, profile editing, logout and a new login with saved budget.

## Neon Free verification

- The dedicated PostgreSQL 17 project in Singapore uses the Free organization plan with a 0.25–0.5 CU compute range and the plan's default idle suspension.
- Seeded over the direct connection. An independent database query returned 120 restaurants, six cities, nine closures, 3,000 dishes, 430 zero-spice rows, 25 R001 dishes and a ₹272 D2114 price.
- FastAPI running locally with the pooled Neon connection passed the SDK smoke checks and the Inspector R001 menu check. This verifies the database path. Vercel production access after idle and hosted Inspector verification are still pending.
