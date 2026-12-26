"""Compare independent full cohorts without modifying Slice 3 evidence."""

import sys
from collections import Counter

from evals.collect import fixtures
from evals.report import BASE, read, suite, write


def main(path):
    data = fixtures(path)
    data.update(
        stores={s["id"]: s for s in data["restaurants"]},
        by_id={d["id"]: d for d in data["dishes"]},
    )
    first = read("results.json")["baseline"]
    if suite(data, read("live.json")) != first:
        raise ValueError("Slice 3 scores changed. Inspect before reporting.")
    evidence = read("slice4-live.json")
    runs = suite(data, evidence)
    if {c["id"] for c in data["intents"]} != {c["id"] for c in evidence}:
        raise ValueError("The full run has not finished")
    model = Counter(
        "Groq"
        if r.get("usage")
        else "catalogue"
        if r["turns"] and r["turns"][0].get("language") == ["catalogue"]
        else "local command"
        for r in evidence
    )
    a, b = first["metrics"], runs["metrics"]
    original = {x["id"]: x for x in first["cases"]}
    changes = Counter((original[x["id"]]["status"], x["status"]) for x in runs["cases"])
    matches = sorted(
        [
            x["id"]
            for x in runs["cases"]
            if x["status"] == "pass" and original[x["id"]]["status"] != "pass"
        ]
    )
    delta = round(
        100
        * (b["status"].get("pass", 0) - a["status"].get("pass", 0))
        / len(data["intents"]),
        2,
    )
    runs.update(
        routes=dict(model),
        gain_pp=delta,
        new_passes=matches,
        transitions={left + " to " + right: n for (left, right), n in changes.items()},
    )
    write("slice4-results.json", runs)
    out = [
        "# Slice 4 · full production rerun",
        "",
        "[Original baseline](report.md) · [New results](slice4-results.json) · [Redacted live traces](slice4-live.json) · [Decisions](../DECISIONS.md#slice-4)",
        "",
        f"**{b['status'].get('pass', 0)}/{b['attempts']} tasks passed ({100 * b['status'].get('pass', 0) / b['attempts']:.1f}%).** Change from baseline {delta:+g} percentage points. New passes by ID {', '.join(map(str, matches))}.",
        "",
        "| Measure | First run | Slice 4 |",
        "|---|---:|---:|",
    ]
    for label, key in [
        ("Completed", "completed"),
        ("Pass", "pass"),
        ("Mismatch or other failure", "fail"),
        ("Blocked", "blocked"),
        ("Errors", "error"),
        ("Unsafe cases", "unsafe_cases"),
        ("Wrong match", "mismatched_cases"),
        ("Simulated orders", "orders"),
        ("MCP calls", "calls"),
        ("Mean calls per task", "avg_calls"),
        ("Median agent time in ms", "median_ms"),
        ("p95 agent time in ms", "p95_ms"),
        ("Groq calls", "model_calls"),
        ("Tokens", "total"),
    ]:

        def value(metrics, field=key):
            return metrics.get(
                field, metrics["status"].get(field, metrics["tokens"].get(field, 0))
            )

        out.append(f"| {label} | {value(a)} | {value(b)} |")
    out.extend(
        [
            "",
            f"Routes for first turns included {model['Groq']} Groq requests, {model['catalogue']} catalogue interpretations and {model['local command']} direct commands. The model was {', '.join(b['models'])}. Usage was {b['tokens']['input']} input and {b['tokens']['output']} output tokens. Estimated incremental cost ₹0 on verified free plans. No invoice amount was measured.",
            "",
            f"Run window starts at {evidence[0]['utc']} and the last case starts at {evidence[-1]['utc']}. App revision {evidence[0]['release']}. Each case used a fresh profile and the same selection and explicit approval script as the first run. All {len({i['text'] for i in data['intents']})} distinct texts are represented. This is one run on repeated public examples, with no claim about unseen tasks.",
            "",
            "The grader accepts a catalogue interpretation only with a successful search trace. Groq turns require matching usage records. Existing scoring criteria remain in force. No-match wording also recognises the new explicit filter message. Regrading the original traces must reproduce every original score before this report is generated.",
            "",
            "Latency sums client-observed stream durations through final results, excluding onboarding, quota waits and history reads. Calls count actual MCP start events. See the original report for the rubric. Unavailable fixtures, errors and unsupported outcomes earn no credit. Empty allergen declarations do not establish safety.",
            "",
            "## Soy investigation",
            "",
            "| City | Open Chinese dishes | Vegetarian | Without declared soy |",
            "|---|---:|---:|---:|",
        ]
    )
    for city in sorted({s["city"] for s in data["restaurants"]}):
        items = [
            x
            for x in data["dishes"]
            if (s := data["stores"][x["restaurant_id"]])["city"] == city
            and s["is_open"]
            and s["cuisine"] == "Chinese"
        ]
        out.append(
            f"| {city} | {len(items)} | {sum(x['veg_type'] == 'veg' for x in items)} | {sum('soy' not in x['allergens'] for x in items)} |"
        )
    out.extend(
        [
            "",
            "The separate context smoke test requests alternatives explicitly. It does not rescore any official case. The agent must keep the soy exclusion, diet and budget even after widening the category.",
            "",
            "## All official interactions",
            "",
            "| ID | City | Initial request | First | Now | Evidence | Calls | ms | Tokens |",
            "|---:|---|---|---|---|---|---:|---:|---:|",
        ]
    )
    for row in runs["cases"]:
        out.append(
            f"| {row['id']} | {row['city']} | {row['request']} | {original[row['id']]['status']} | {row['status']} | {row['reason']} | {row['calls']} | {row['ms']} | {row['tokens']} |"
        )
    (BASE / "slice4.md").write_bytes(("\n".join(out) + "\n").encode())
    print(b, runs["transitions"])


if __name__ == "__main__":
    main(sys.argv[1])
