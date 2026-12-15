"""Turn an inbox into routed, drafted, approval-gated tickets."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from .classify import Classification, classify_llm, classify_rules
from .config import OpsConfig

DRAFTS = {
    "new_order": "Hi {name}, thanks for reaching out! A brand consultant will contact you shortly to go over your project and the right package.",
    "order_status": "Hi {name}, thanks for checking in on {order}. Your order is with our {team} team; you'll get an update today.",
    "revision_request": "Hi {name}, got it. Your revision for {order} is with the design team.{revision_note}",
    "print_issue": "Hi {name}, I'm sorry about the problem with {order}. Could you send a photo? We'll make it right.",
    "billing_refund": "Hi {name}, thanks for flagging this on {order}. Our finance team is reviewing it and will reply with the details.",
    "complaint": "Hi {name}, I'm sorry about your experience with {order}. A senior member of our team is personally looking into it.",
    "review_alert": "Thank you for your review, {name}. We'd like to understand what happened; our customer success lead will reach out directly.",
    "other": "Hi {name}, thanks for your message. The right person on our team will get back to you shortly.",
}


@dataclass
class Ticket:
    id: str
    received: str
    customer: str
    subject: str
    category: str
    angry: bool
    order_id: str | None
    team: str
    due_by: str
    status: str                 # "auto_reply_ready" | "awaiting_approval"
    reasons: list[str] = field(default_factory=list)
    draft: str = ""
    revision_used: int | None = None
    revision_limit: int | None = None
    first_response_at: str | None = None
    breached: bool | None = None


def due_time(received: datetime, minutes: int, cfg: OpsConfig) -> datetime:
    """Add SLA minutes counting business hours only."""
    t = received
    if t.hour < cfg.hours_start:
        t = t.replace(hour=cfg.hours_start, minute=0, second=0)
    elif t.hour >= cfg.hours_end:
        t = (t + timedelta(days=1)).replace(hour=cfg.hours_start, minute=0, second=0)
    remaining = minutes
    while True:
        end_of_day = t.replace(hour=cfg.hours_end, minute=0, second=0)
        room = int((end_of_day - t).total_seconds() // 60)
        if remaining <= room:
            return t + timedelta(minutes=remaining)
        remaining -= room
        t = (t + timedelta(days=1)).replace(hour=cfg.hours_start, minute=0, second=0)


def process(messages: list[dict], orders: dict[str, dict], cfg: OpsConfig, use_llm: bool = False) -> list[Ticket]:
    tickets: list[Ticket] = []
    revisions_seen: dict[str, int] = {}
    for msg in sorted(messages, key=lambda m: m["received"]):
        c: Classification = (classify_llm if use_llm else classify_rules)(msg["subject"], msg["body"])
        rule = cfg.categories[c.category]
        received = datetime.fromisoformat(msg["received"])
        reasons: list[str] = []
        needs_human = rule.needs_approval
        if rule.needs_approval:
            reasons.append(f"{c.category} always needs approval")
        if c.angry and cfg.escalate_angry:
            needs_human = True
            reasons.append("angry tone")

        used = limit = None
        revision_note = ""
        order = orders.get(c.order_id or "")
        if c.category == "revision_request" and order:
            used = order.get("revisions_used", 0) + revisions_seen.get(c.order_id, 0) + 1
            revisions_seen[c.order_id] = revisions_seen.get(c.order_id, 0) + 1
            limit = cfg.packages.get(order["package"].lower())
            if limit is not None:
                if used > limit and cfg.escalate_over_limit:
                    needs_human = True
                    reasons.append(f"revision {used} of {limit} included in {order['package']}")
                else:
                    revision_note = f" This is revision {used} of {limit} included in your package."
        if c.order_id and not order:
            reasons.append("order id not found")

        name = msg.get("name") or "there"
        draft = DRAFTS[c.category].format(
            name=name, order=c.order_id or "your order", team=rule.team, revision_note=revision_note,
        )
        first = msg.get("first_response_at")
        due = due_time(received, rule.first_response_minutes, cfg)
        tickets.append(Ticket(
            id=msg["id"], received=msg["received"], customer=msg["from"], subject=msg["subject"],
            category=c.category, angry=c.angry, order_id=c.order_id, team=rule.team,
            due_by=due.isoformat(timespec="minutes"),
            status="awaiting_approval" if needs_human else "auto_reply_ready",
            reasons=reasons, draft=draft, revision_used=used, revision_limit=limit,
            first_response_at=first,
            breached=(datetime.fromisoformat(first) > due) if first else None,
        ))
    return tickets


def load_jsonl(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def save_tickets(tickets: list[Ticket], path: str | Path) -> None:
    Path(path).write_text(json.dumps([asdict(t) for t in tickets], indent=2))
