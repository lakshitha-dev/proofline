#!/usr/bin/env python3
"""Cost report for a factory run, from .factory/ledger.jsonl.

Subagent records are summed. Main-session records are cumulative snapshots,
so only the last one per session counts. Prices come from
config/prices.json (USD per million tokens) and are approximate: check them
against the Anthropic pricing page before quoting a number to a client.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES_PATH = os.path.join(os.path.dirname(HERE), "config", "prices.json")


def load_prices() -> dict:
    with open(PRICES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def price_for(model: str, prices: dict) -> dict | None:
    table = prices["models"]
    if model in table:
        return table[model]
    for key, val in table.items():  # tolerate suffixes such as [1m] or dated ids
        if model.startswith(key):
            return val
    return None


def usd(model: str, u: dict, prices: dict) -> float | None:
    p = price_for(model, prices)
    if p is None:
        return None
    m = 1_000_000
    write_1h = int(u.get("cache_write_1h_tokens") or 0)
    write_5m = max(int(u.get("cache_creation_input_tokens") or 0) - write_1h, 0)
    return (
        int(u.get("input_tokens") or 0) * p["input"] / m
        + int(u.get("output_tokens") or 0) * p["output"] / m
        + int(u.get("cache_read_input_tokens") or 0) * p["cache_read"] / m
        + write_5m * p["input"] * prices["cache_write_5m_multiplier"] / m
        + write_1h * p["input"] * prices["cache_write_1h_multiplier"] / m
    )


def collect(cwd: str, run_id: str | None) -> list[dict]:
    path = os.path.join(cwd, ".factory", "ledger.jsonl")
    rows: list[dict] = []
    if not os.path.exists(path):
        return rows
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if run_id is None or r.get("run") == run_id:
                rows.append(r)
    last_main: dict[str, dict] = {}
    out = []
    for r in rows:
        if r.get("cumulative"):
            last_main[r.get("session") or "?"] = r
        else:
            out.append(r)
    return out + list(last_main.values())


def summarise(rows: list[dict], prices: dict) -> dict:
    by_agent: dict[str, dict] = {}
    unknown_models: set[str] = set()
    for r in rows:
        a = by_agent.setdefault(r.get("agent") or "?", {"runs": 0, "tokens_in": 0, "tokens_out": 0,
                                                        "cache_read": 0, "cache_write": 0, "usd": 0.0,
                                                        "tool_calls": 0, "models": set()})
        a["runs"] += 1
        a["tool_calls"] += int(r.get("tool_calls") or 0)
        for model, u in (r.get("models") or {}).items():
            a["models"].add(model)
            a["tokens_in"] += int(u.get("input_tokens") or 0)
            a["tokens_out"] += int(u.get("output_tokens") or 0)
            a["cache_read"] += int(u.get("cache_read_input_tokens") or 0)
            a["cache_write"] += int(u.get("cache_creation_input_tokens") or 0)
            c = usd(model, u, prices)
            if c is None:
                unknown_models.add(model)
            else:
                a["usd"] += c
    total = sum(a["usd"] for a in by_agent.values())
    return {"by_agent": by_agent, "total_usd": total, "unknown_models": sorted(unknown_models)}


def report(cwd: str, run: dict) -> str:
    prices = load_prices()
    s = summarise(collect(cwd, run["id"]), prices)
    lines = [f"# Factory run {run['id']}", "",
             f"**{run['title']}** · lane {run['lane']} · size {run['size']} · state {run['state']}"
             f" · build loops {run.get('build_loops', 0)}", ""]
    if run.get("flags"):
        lines += [f"Injection flags at intake: {', '.join(run['flags'])}", ""]
    lines += ["## Timeline", "", "| When | Event | By | Evidence |", "| --- | --- | --- | --- |"]
    for h in run.get("history", []):
        ev = h.get("state") or h.get("lane_change")
        lines.append(f"| {h.get('ts')} | {ev} | {h.get('by') or ''} | {h.get('evidence') or ''} |")
    lines += ["", "## Agents and cost", "",
              "| Agent | Runs | Model(s) | Input | Output | Cache read | Cache write | Tool calls | USD |",
              "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for name, a in sorted(s["by_agent"].items(), key=lambda kv: -kv[1]["usd"]):
        lines.append(f"| {name} | {a['runs']} | {', '.join(sorted(a['models']))} | {a['tokens_in']:,} | "
                     f"{a['tokens_out']:,} | {a['cache_read']:,} | {a['cache_write']:,} | {a['tool_calls']} | "
                     f"{a['usd']:.2f} |")
    lines += ["", f"**Total: ${s['total_usd']:.2f}** (approximate; prices as of {prices['as_of']})"]
    if s["unknown_models"]:
        lines.append(f"Not priced (add to config/prices.json): {', '.join(s['unknown_models'])}")
    if not s["by_agent"]:
        lines.append("No ledger records for this run yet (the ledger hook writes them when agents stop).")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    cwd = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    prices = load_prices()
    s = summarise(collect(cwd, None), prices)
    print(json.dumps({"total_usd": round(s["total_usd"], 4),
                      "agents": {k: round(v["usd"], 4) for k, v in s["by_agent"].items()},
                      "unknown_models": s["unknown_models"]}, indent=2))
