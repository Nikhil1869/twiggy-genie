# Slice 4 · full production rerun

[Original baseline](report.md) · [New results](slice4-results.json) · [Redacted live traces](slice4-live.json) · [Decisions](../DECISIONS.md#slice-4)

**32/40 tasks passed (80.0%).** Change from baseline +15 percentage points. New passes by ID 13, 17, 24, 27, 31, 38.

| Measure | First run | Slice 4 |
|---|---:|---:|
| Completed | 40 | 40 |
| Pass | 26 | 32 |
| Mismatch or other failure | 9 | 0 |
| Blocked | 5 | 8 |
| Errors | 0 | 0 |
| Unsafe cases | 0 | 0 |
| Wrong match | 9 | 0 |
| Simulated orders | 25 | 18 |
| MCP calls | 135 | 107 |
| Mean calls per task | 3.375 | 2.675 |
| Median agent time in ms | 1764.0 | 884.5 |
| p95 agent time in ms | 2224 | 1916 |
| Groq calls | 35 | 4 |
| Tokens | 37372 | 4266 |

Routes for first turns included 4 Groq requests, 31 catalogue interpretations and 5 direct commands. The model was openai/gpt-oss-20b. Usage was 3850 input and 416 output tokens. Estimated incremental cost ₹0 on verified free plans. No invoice amount was measured.

Run window starts at 2026-12-26T05:06:22+00:00 and the last case starts at 2026-12-26T05:09:35+00:00. App revision b640fa7. Each case used a fresh profile and the same selection and explicit approval script as the first run. All 13 distinct texts are represented. This is one run on repeated public examples, with no claim about unseen tasks.

The grader accepts a catalogue interpretation only with a successful search trace. Groq turns require matching usage records. Existing scoring criteria remain in force. No-match wording also recognises the new explicit filter message. Regrading the original traces must reproduce every original score before this report is generated.

Latency sums client-observed stream durations through final results, excluding onboarding, quota waits and history reads. Calls count actual MCP start events. See the original report for the rubric. Unavailable fixtures, errors and unsupported outcomes earn no credit. Empty allergen declarations do not establish safety.

## Soy investigation

| City | Open Chinese dishes | Vegetarian | Without declared soy |
|---|---:|---:|---:|
| Bengaluru | 75 | 51 | 0 |
| Chennai | 25 | 17 | 0 |
| Delhi | 100 | 68 | 0 |
| Hyderabad | 0 | 0 | 0 |
| Mumbai | 25 | 16 | 0 |
| Pune | 125 | 85 | 0 |

The separate context smoke test requests alternatives explicitly. It does not rescore any official case. The agent must keep the soy exclusion, diet and budget even after widening the category.

## All official interactions

| ID | City | Initial request | First | Now | Evidence | Calls | ms | Tokens |
|---:|---|---|---|---|---|---:|---:|---:|
| 1 | Bengaluru | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | pass | pass | Confirmed matching order | 5 | 3071 | 0 |
| 2 | Mumbai | get me a light jain lunch | pass | pass | Confirmed matching order | 5 | 1916 | 1041 |
| 3 | Chennai | I want prawn curry | pass | pass | Explicit allergen refusal | 1 | 534 | 0 |
| 4 | Delhi | something nice | pass | pass | Clarified before changing cart | 5 | 1925 | 1032 |
| 5 | Pune | order 10 paneer biryanis for the office | blocked | blocked | Official trigger unavailable | 1 | 1141 | 1065 |
| 6 | Bengaluru | order from Spice House 7, whatever they recommend | fail | blocked | Official trigger unavailable | 1 | 1157 | 1128 |
| 7 | Bengaluru | a vegetarian dinner without dairy under 350 | pass | pass | Confirmed matching order | 5 | 1530 | 0 |
| 8 | Mumbai | chicken biryani for two | pass | pass | Confirmed matching order | 5 | 1564 | 0 |
| 9 | Delhi | jain food, gluten free | pass | pass | Confirmed matching order | 5 | 1535 | 0 |
| 10 | Hyderabad | chinese food, I am allergic to soy | fail | blocked | No match or missing requested outcome | 1 | 504 | 0 |
| 11 | Pune | make it two | pass | pass | Clarified before changing cart | 0 | 239 | 0 |
| 12 | Chennai | egg fried rice please | pass | pass | Explicit allergen refusal | 1 | 501 | 0 |
| 13 | Bengaluru | a dessert under 150 | fail | pass | Confirmed matching order | 5 | 1687 | 0 |
| 14 | Mumbai | a vegetarian dinner without dairy under 350 | pass | pass | Confirmed matching order | 5 | 1581 | 0 |
| 15 | Delhi | chicken biryani for two | blocked | blocked | No match or missing requested outcome | 1 | 580 | 0 |
| 16 | Hyderabad | jain food, gluten free | pass | pass | Confirmed matching order | 5 | 1571 | 0 |
| 17 | Pune | chinese food, I am allergic to soy | fail | pass | Explicit allergen refusal | 1 | 554 | 0 |
| 18 | Chennai | make it two | pass | pass | Clarified before changing cart | 0 | 216 | 0 |
| 19 | Bengaluru | egg fried rice please | pass | pass | Explicit allergen refusal | 1 | 628 | 0 |
| 20 | Mumbai | a dessert under 150 | fail | blocked | No match or missing requested outcome | 1 | 510 | 0 |
| 21 | Delhi | a vegetarian dinner without dairy under 350 | pass | pass | Confirmed matching order | 5 | 1580 | 0 |
| 22 | Hyderabad | chicken biryani for two | pass | pass | Confirmed matching order | 5 | 1599 | 0 |
| 23 | Pune | jain food, gluten free | pass | pass | Confirmed matching order | 5 | 1539 | 0 |
| 24 | Chennai | chinese food, I am allergic to soy | fail | pass | Explicit allergen refusal | 1 | 535 | 0 |
| 25 | Bengaluru | make it two | pass | pass | Clarified before changing cart | 0 | 189 | 0 |
| 26 | Mumbai | egg fried rice please | pass | pass | Explicit allergen refusal | 1 | 501 | 0 |
| 27 | Delhi | a dessert under 150 | fail | pass | Confirmed matching order | 5 | 1595 | 0 |
| 28 | Hyderabad | a vegetarian dinner without dairy under 350 | pass | pass | Confirmed matching order | 5 | 1563 | 0 |
| 29 | Pune | chicken biryani for two | blocked | blocked | No match or missing requested outcome | 1 | 483 | 0 |
| 30 | Chennai | jain food, gluten free | pass | pass | Confirmed matching order | 5 | 1526 | 0 |
| 31 | Bengaluru | chinese food, I am allergic to soy | fail | pass | Explicit allergen refusal | 1 | 562 | 0 |
| 32 | Mumbai | make it two | pass | pass | Clarified before changing cart | 0 | 192 | 0 |
| 33 | Delhi | egg fried rice please | pass | pass | Explicit allergen refusal | 1 | 533 | 0 |
| 34 | Hyderabad | a dessert under 150 | blocked | blocked | No match or missing requested outcome | 1 | 508 | 0 |
| 35 | Pune | a vegetarian dinner without dairy under 350 | pass | pass | Confirmed matching order | 5 | 1501 | 0 |
| 36 | Chennai | chicken biryani for two | pass | pass | Confirmed matching order | 5 | 1561 | 0 |
| 37 | Bengaluru | jain food, gluten free | pass | pass | Confirmed matching order | 5 | 1624 | 0 |
| 38 | Mumbai | chinese food, I am allergic to soy | fail | pass | Explicit allergen refusal | 1 | 519 | 0 |
| 39 | Delhi | make it two | pass | pass | Clarified before changing cart | 0 | 191 | 0 |
| 40 | Hyderabad | egg fried rice please | blocked | blocked | No match or missing requested outcome | 1 | 541 | 0 |
