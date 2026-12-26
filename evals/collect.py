"""Run the immutable official requests through the deployed web agent. No model stubs."""

import argparse
import hashlib
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import httpx
import psycopg

from scripts.seed import SHA256


def fixtures(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected the original v1 ZIP")
    with ZipFile(path) as z:
        return {
            k: json.loads(z.read("twiggy_genie_v1/" + k + ".json"))
            for k in ("intents", "dishes", "restaurants")
        }


def query(sql, params=()):
    with psycopg.connect(
        os.environ["DATABASE_URL"], connect_timeout=10, autocommit=True
    ) as db:
        return db.execute(sql, params).fetchall()


def pace(reserve=15):
    while True:
        daily, tokens, minute, recent, cooldown = query("""
        SELECT count(*),coalesce(sum(tokens),0),
         count(*) filter(where started_at > now()-interval '61 seconds'),
         coalesce(sum(tokens) filter(where started_at > now()-interval '61 seconds'),0),
         max(coalesce((details->>'retry_after')::int,0)-extract(epoch from now()-started_at))
        FROM model_usage WHERE started_at>now()-interval '1 day'""")[0]
        # Enforce a walkthrough reserve even without provider response headers.
        if daily >= 75 - reserve or tokens + 3002 > 105000:
            raise SystemExit(
                "Stopped at walkthrough reserve. Resume after usage ages out."
            )
        if minute < 5 and recent + 3002 <= 6500 and (cooldown or 0) <= 0:
            return
        time.sleep(max(8, float(cooldown or 0) + 1))


def audit(token):
    rows = query(
        """select details->>'model',details->>'status',details->>'latency_ms',
        details->'usage'->'prompt_tokens',details->'usage'->'completion_tokens',
        details->'usage'->'total_tokens' from model_usage m join sessions s on
        s.user_id=m.user_id where s.digest=%s order by m.id""",
        (hashlib.sha256(token.encode()).hexdigest(),),
    )
    return [
        dict(
            zip(("model", "status", "ms", "input", "output", "total"), row, strict=True)
        )
        for row in rows
    ]


def lines(items):
    return [[i["id"], i["quantity"], i["price"]] for i in items]


def turn(c, ws, text, record):
    req = {"revision": ws["cart"]["revision"], "version": ws["version"], "text": text}
    start = time.perf_counter()
    events = []
    with c.stream("POST", "/api/genie", json=req) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data: "):
                if not events:
                    record["first_ms"] = round((time.perf_counter() - start) * 1000)
                events.append(json.loads(line[6:]))
    record["ms"] = round((time.perf_counter() - start) * 1000)
    record["tools"] = [
        {k: e[k] for k in ("name", "status", "ms") if k in e}
        for e in events
        if e["type"] == "tool" and e["status"] != "running"
    ]
    record["calls"] = sum(
        e["type"] == "tool" and e["status"] == "running" for e in events
    )
    record["language"] = [e["status"] for e in events if e["type"] == "language"]
    if not events or events[0]["type"] != "start" or events[-1]["type"] != "result":
        raise ValueError("Interrupted stream")
    last = events[-1]
    ws = last["workspace"]
    history = c.get("/api/orders").raise_for_status().json()
    cart = ws["cart"]
    record.update(
        text=text,
        message=last["message"],
        cart=lines(cart["items"]),
        total=cart["total"],
        eta=cart["eta_minutes"],
        preview=bool(ws["preview"]),
        second=bool(ws["preview"] and ws["preview"]["second"]),
        choices=[x["id"] for x in ws["choices"]],
        orders=[
            {"items": lines(o["items"]), "total": o["total"], "eta": o["eta_minutes"]}
            for o in history
        ],
    )
    return ws


def run(case, origin, record):
    with httpx.Client(base_url=origin, timeout=55) as c:
        token = (
            c.post("/api/eval/token", json=case["profile"])
            .raise_for_status()
            .json()["token"]
        )
        c.headers["Authorization"] = "Bearer " + token
        try:
            ws = c.get("/api/workspace").raise_for_status().json()
            if ws["cart"]["items"] or ws["latest"] or not ws["chat_enabled"]:
                raise ValueError("Expected fresh Groq session")
            text = case["text"]
            for _ in range(4):
                step = {}
                record["turns"].append(step)
                ws = turn(c, ws, text, step)
                if step["orders"] or "failed" in [e["status"] for e in step["tools"]]:
                    break
                if ws["preview"] and (text != "yes" or ws["preview"]["second"]):
                    text = "yes"
                elif (
                    len(record["turns"]) == 1
                    and ws["choices"]
                    and not ws["cart"]["items"]
                    and "get_menu" in [e["name"] for e in step["tools"]]
                ):
                    text = "add the first one"
                else:
                    break
        finally:
            record["usage"] = audit(token)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("--origin", default="https://twiggy-genie-red-chi.vercel.app")
    p.add_argument("--release", required=True)
    p.add_argument("--out", type=Path, default=Path("evals/live.json"))
    p.add_argument("--ids", type=int, nargs="+")
    p.add_argument(
        "--reserve", type=int, choices=range(10, 75), default=15, metavar="N"
    )
    args = p.parse_args()
    cases = fixtures(args.archive)["intents"]
    runs = json.loads(args.out.read_text(encoding="utf8")) if args.out.exists() else []
    for case in cases:
        if (args.ids and case["id"] not in args.ids) or any(
            x["id"] == case["id"] for x in runs
        ):
            continue
        pace(args.reserve)
        record = {
            "id": case["id"],
            "release": args.release,
            "origin": args.origin,
            "utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "turns": [],
        }
        try:
            run(case, args.origin, record)
        except Exception as e:  # noqa: BLE001 - checkpoint failures without logging credentials
            record["error"] = type(e).__name__
        runs.append(record)
        temp = args.out.with_suffix(".tmp")
        temp.write_text(
            json.dumps(runs, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        temp.replace(args.out)
        print(
            case["id"],
            record.get("error", ""),
            [s.get("message") for s in record["turns"]],
            [u["total"] for u in record.get("usage", [])],
            flush=True,
        )
        if record.get("error") or any(
            u["status"] == "rate_limited" for u in record["usage"]
        ):
            raise SystemExit("Checkpointed. Inspect before continuing.")


if __name__ == "__main__":
    main()
