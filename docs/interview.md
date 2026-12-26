# Twiggy Genie · 25 technical interview questions

Use the questions as a rehearsal. Open the implementation alongside the answer and explain the tradeoff in your own words.

## Architecture and data

**1. What happens when I send a food request?**

React posts the text, checkout version and cart revision to `/api/genie`. FastAPI streams interpretation and tool events. Python calls the authenticated MCP endpoint, then returns the current server workspace. A search can stop at suggestions or lead to a cart and preview. Placing an order needs another turn. See [genie.py](../backend/genie.py).

**2. Why use one origin?**

The Vite build, REST endpoints and MCP transport share a Vercel deployment. This simplifies browser cookies and avoids a second backend. The tradeoff is that a web turn invoking MCP also pays network latency and uses additional function invocations.

**3. What survives a cold start?**

Neon holds profiles, session digests, cart lines, checkout state, usage and order snapshots. No worker has to hold a timer in memory. The browser’s visible transcript and unsaved form drafts can disappear on reload.

**4. How do you know the data is genuine?**

[scripts/seed.py](../scripts/seed.py) verifies the v1 ZIP digest, validates the counts and unique IDs, and upserts the selected fields in one transaction. It preserves spice level zero. A different archive requires review before loading.

**5. How do you handle three dishes with the same name?**

Use dish IDs for cart references. R085 has three Mysore Masala Dosa variants with the same display name and different IDs. A visible selection resolves to one ID. A name shared by multiple cart lines needs clarification.

**6. How are credentials protected?**

Passwords use Argon2. Sessions are opaque and expire after 24 hours. PostgreSQL stores a digest of the token. The browser cookie is HttpOnly, SameSite Strict and secure on production. The Groq key stays on the server. See [auth.py](../backend/auth.py).

**7. How does an external evaluator connect?**

POST a synthetic profile to `/api/eval/token`, then pass the returned bearer to Streamable HTTP at the literal `/mcp` path. Each request creates a fresh identity. Tool schemas are discoverable with the official client. The endpoint requires no Vercel account.

## Interpretation and search

**8. How does Genie choose between local parsing and Groq?**

Clear site commands and confirmations have explicit handlers. The [catalogue parser](../backend/language.py) checks recognisable food phrases against the imported vocabulary and extracts quantities and restrictions. Unknown or conversational phrasing can go to Groq with a strict schema. A failed provider call ends the turn.

**9. When should the assistant ask instead of acting?**

“Make it two” requires one identifiable line. With an empty or ambiguous cart the assistant asks which dish. An unavailable named store prompts a new choice. A search can show options without adding any food.

**10. How do you prevent restaurant prompt injection?**

The importer omits restaurant descriptions. MCP projections expose structured menu facts. A restaurant cannot grant approval, change the address or alter another store’s availability. The production probes check the eight hostile v1 records.

**11. What changed after an evaluation failed?**

The first run selected a dish from Sweet Corner 85 for a nonexistent named restaurant. The agent accepted a broad result without checking the requested store. It now resolves the exact open store before searching its menu. A local test forces a missing model query and checks that nothing is added.

**12. What happened with soy and Chinese food?**

The open Chinese menus in Chennai, Bengaluru and Mumbai all declared soy. The earlier agent returned unrelated food. The current search constrains cuisine, explains the conflict and waits for a request to explore alternatives. The wider search retains the allergy and spend limit.

**13. How do you rank results?**

First enforce city, availability, explicit search filters and effective constraints. Among eligible dishes, a saved cuisine can rank first, then distance from preferred spice when no explicit spice threshold applies. Ties use dish rating, ETA, price and ID. See [catalogue.py](../backend/catalogue.py).

**14. What exactly does preference memory remember?**

A confirmed profile can retain cuisine and spice, including zero, alongside city, diet, allergies and default budget. A chat request drafts the change. The user saves or discards it. Taste preferences affect ranking only. Temporary chat limits and budget changes are scoped to an order.

**15. How does Hinglish work?**

Short commands such as “do kar do” and “haan” have explicit handlers. More complex phrasing can use Groq. The server independently recognises terms such as “se kam” and “moongfali”. Acceptance still depends on the current preview and server checks.

## Commerce and consent

**16. How do diet and allergy constraints combine?**

The strictest diet wins. Jain requires a vegetarian dish with the Jain flag. Exclusions are normalised and combined by union. The service checks declared ingredients at edit, preview and placement. Empty declarations cannot establish safety from cross-contact.

**17. How is the budget enforced?**

Comparison uses integer paise. “Under ₹300” excludes ₹300. “Up to ₹300” permits it. An explicit budget revision can authorise a retry for this order. The default stays intact. A direct host must pass stricter chat constraints on the edit.

**18. Why is confirmation enforced in code?**

The model cannot establish identity or grant durable consent. The server checks a five-minute preview bound to the user and a snapshot of the exact cart, profile and active restrictions. A fresh explicit user action is required in Genie. An external MCP client is responsible for collecting human approval.

**19. What changes above ₹2,000?**

Exactly ₹2,000 requires one approval. Above it, the first placement request creates a second challenge and advances the checkout version. Repeating only the first ID cannot finish. The next approved call needs both IDs before the original expiry.

**20. How do you prevent duplicate orders?**

The placement transaction locks the account and cart, checks for an existing order associated with the confirmation, revalidates the snapshot, inserts once and clears checkout state. The database also enforces confirmation uniqueness. An authorised replay returns the same order.

**21. What happens when two tabs edit at once?**

The cart revision checks the item state and the checkout version protects consent and intermediate actions. Competing edits with the same expected revision have one winner. A replacement is evaluated as a complete candidate cart before a write. See [commerce.py](../backend/commerce.py).

**22. What happens if a response is lost?**

Reload the workspace and check order history before retrying. The replay probe discards a successful placement response and reconciles against history. It then reuses the same confirmation to verify idempotency. A new approval is a different operation.

## Operations and evidence

**23. How do ETA and tracking differ?**

ETA uses the longest preparation plus straight-line travel at 20 km/h rounded up. Missing coordinates use the mean city restaurant location. The simulator separately calculates stages from database time at 0, 10, 25, 60 and 120 seconds. SSE reconnects poll through the agent. There is no real courier GPS.

**24. How do you stay within ₹0?**

Use verified free accounts and no paid fallback. A PostgreSQL advisory lock serialises quota reservations. Usage reconciles with provider counts. A 429 triggers a shared cooldown. Model-free controls remain available if hosting and the database are reachable. Shared quota and cold starts are operational risks.

**25. How credible is the reported task success rate?**

There are 40 synthetic cases but only 13 distinct request texts. The collector uses fresh accounts, real streams, explicit follow-ups and order history. The grader cross-checks the original catalogue. No-match and unavailable triggers earn no credit. The [first run](../evals/report.md) and [new run](../evals/slice4.md) are separate. The private judge tasks are unknown.
