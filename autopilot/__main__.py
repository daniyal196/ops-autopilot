"""CLI: python -m autopilot [--inbox data/inbox.jsonl] [--orders data/orders.json] [--out out] [--llm]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import load_config
from .kpis import compute, write_csv, write_dashboard
from .pipeline import load_jsonl, process, save_tickets


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="autopilot", description=__doc__)
    p.add_argument("--config", default="config/ops.yaml")
    p.add_argument("--inbox", default="data/inbox.jsonl")
    p.add_argument("--orders", default="data/orders.json")
    p.add_argument("--out", default="out")
    p.add_argument("--llm", action="store_true", help="classify with an LLM (needs ANTHROPIC_API_KEY and AUTOPILOT_MODEL)")
    a = p.parse_args(argv)

    cfg = load_config(a.config)
    tickets = process(load_jsonl(a.inbox), json.loads(Path(a.orders).read_text()), cfg, use_llm=a.llm)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    k = compute(tickets)
    save_tickets(tickets, out / "tickets.json")
    write_csv(tickets, out / "tickets.csv")
    (out / "kpis.json").write_text(json.dumps(k, indent=2))
    write_dashboard(k, tickets, out / "dashboard.html")

    print(f"{k['messages']} messages | {k['auto_reply_ready_pct']}% auto-reply ready | "
          f"{k['awaiting_approval']} awaiting approval | SLA on time: {k['sla_on_time_pct']}%")
    print(f"wrote {out}/tickets.json, tickets.csv, kpis.json, dashboard.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
