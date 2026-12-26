# Fifteen-minute walkthrough

[Open Twiggy Genie](https://twiggy-genie-red-chi.vercel.app/) · [Full evaluation](../evals/slice4.md) · [Interview rehearsal](interview.md)

## Before starting

Use synthetic data only. Sign in with a fresh Bengaluru vegetarian account, ₹500 default budget, empty cart, no taste preference and no saved coordinates. Leave the allergen list empty for the demo so the peanut exclusion comes from the message. Open a second tab for MCP Inspector. Obtain a separate evaluator token privately following the [README](../README.md#try-the-deployed-service). Use a Bengaluru vegetarian profile with peanut excluded and ₹300 default budget in Inspector. Do not put secrets, cookies or real addresses on screen. Have the two evaluation reports and backend/commerce.py ready. Check the live Groq quota before the session.

## Timed run

| Time | Show | What to say or do |
|---|---|---|
| 0:00–0:45 | Live conversation | “I built a simulated ordering assistant. A customer can ask for food in English or Hinglish, see verified options, change the cart and explicitly approve the exact order. External clients use the same eight MCP tools.” |
| 0:45–1:45 | One-minute demo below | Send the Hinglish request. Expand the real tool trace. Show the blocked quantity change, explicit budget change and fresh confirmation. Allow extra time from the next section for a cold start. |
| 1:45–3:00 | Review evidence | Explain why the server excluded a cheaper dish. In the preview, expanding the time estimate shows prep and travel. Show the simulated order history. Keep the timeline tab open during the next step. |
| 3:00–4:30 | MCP Inspector | List the eight typed tools. Read R001 using get_menu, then do the direct budget check below. Explain the fresh bearer and per-user ownership. |
| 4:30–5:30 | Delivery | Return to the first account and open Orders. Check the actual status. Explain that stage changes follow elapsed database time, and estimated delivery minutes describe a different calculation. A delivered order cannot be cancelled. |
| 5:30–7:00 | A real failure that changed the code | In an empty Bengaluru cart type “Show Chinese food without soy”. Point to the conflict and unchanged cart. Send “aur dikhao”. Show that the new options avoid declared soy. Explain why case 31 failed before and why an explicit refusal now qualifies. |
| 7:00–8:00 | Preference memory | Select Start fresh with the empty cart. Type “Remember I prefer South Indian food”. Set preferred spice to 4, save and reload. Show saved settings, then demonstrate how to clear them. A taste preference cannot override allergy exclusions. |
| 8:00–9:30 | Architecture | Trace React → POST /api/genie → local parsing or Groq → authenticated MCP → PostgreSQL. Walk through one tool event, the server snapshot and the client’s pending state. Point out that the model cannot call placement or approve an order. |
| 9:30–11:00 | Transactions | Open backend/commerce.py and backend/orders.py. Explain locking, revision checks, preview expiry, two IDs above ₹2,000, replay and recovery. Show the ₹1,999, ₹2,000 and ₹2,001 checks. |
| 11:00–12:30 | Evidence | Compare the original 26/40 and the new 32/40. Show one trace for a successful order, one justified refusal and one blocked task. Explain the difference between task success and safety. |
| 12:30–13:30 | Cost and failure | Explain shared request and token limits, reservations, cooldowns, cold starts, and why buttons and MCP can continue during a provider outage. No paid fallback. |
| 13:30–14:30 | Limitations | The 40 cases contain 13 request families. Show the missing Pune item and missing restaurant, plus cities without matching menus. Discuss the difference between a live model run and an injected timeout test. |
| 14:30–15:00 | Close | “The main gain came from keeping the customer’s specific request intact and asking before widening it. Next I’d evaluate unseen paraphrases and cases with multiple constraints, especially changes of mind.” |

## One-minute live demo

1. Send **₹300 se kam mein kuch spicy veg chahiye, 30 minute ke andar. Peanut bilkul nahi.**
2. Expand the trace for search, menu, add and preview. With the unmodified v1 fixture and setup, look for D2114 at ₹272, spice 4/5, 12 minutes prep and 7 minutes travel. D1523 costs ₹114 and declares peanut. Read the actual output if it differs.
3. Say **do kar do**. Two portions would cost ₹544. The original cart should stay at ₹272 and consent should pause.
4. Say **budget ₹550 kar do**. Review the updated ₹544 total. The saved ₹500 default is unchanged.
5. Say **haan** once. Check that exactly one simulated order appears.

## Direct MCP budget check

Use the separate ₹300 profile. Invoke add_to_cart with dish_id D2114 and quantity 1. Call preview_order. In add_to_cart use the same dish_id, operation set and quantity 2. Inspect the rejection and verify ₹272 through view_cart. The earlier preview is invalid. Keep confirmation IDs private. For a full placement demo use a fresh preview and explicit consent.

## Recovery during the presentation

* If Groq is unavailable, explain the status. Use “Show spicy veg under ₹300 without peanuts” and a visible option or the menu. The local catalogue label identifies that path. Do not describe it as live Groq.
* If a response is lost after approval, inspect Orders and the current cart before taking another action. Do not issue a second purchase as a retry.
* If hosting is unavailable, label the recorded traces as previous evidence. The [mobile review](slice4-mobile.png) and [desktop review](slice4-desktop.png) are reference screenshots.
* For a quick self-test, answer questions 9, 11 and 18 in the [interview guide](interview.md) before reading the answers.
