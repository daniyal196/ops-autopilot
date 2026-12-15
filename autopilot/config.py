"""Load and validate the ops rules. A bad config stops the run instead of routing mail wrongly."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

REQUIRED_CATEGORIES = {
    "new_order", "order_status", "revision_request", "print_issue",
    "billing_refund", "complaint", "review_alert", "other",
}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class CategoryRule:
    team: str
    first_response_minutes: int
    needs_approval: bool


@dataclass(frozen=True)
class OpsConfig:
    hours_start: int
    hours_end: int
    packages: dict[str, int]
    categories: dict[str, CategoryRule]
    escalate_angry: bool
    escalate_over_limit: bool


def load_config(path: str | Path) -> OpsConfig:
    raw = yaml.safe_load(Path(path).read_text())
    if not isinstance(raw, dict):
        raise ConfigError("config must be a mapping")
    unknown = set(raw) - {"business_hours", "packages", "categories", "escalate_if"}
    if unknown:
        raise ConfigError(f"unknown top-level keys: {sorted(unknown)}")

    hours = raw.get("business_hours") or {}
    start, end = hours.get("start"), hours.get("end")
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= 24):
        raise ConfigError("business_hours needs integers 0 <= start < end <= 24")

    packages = raw.get("packages") or {}
    if not packages or not all(isinstance(v, int) and v >= 0 for v in packages.values()):
        raise ConfigError("packages must map package name -> revisions (int >= 0)")

    cats_raw = raw.get("categories") or {}
    missing = REQUIRED_CATEGORIES - set(cats_raw)
    extra = set(cats_raw) - REQUIRED_CATEGORIES
    if missing or extra:
        raise ConfigError(f"categories mismatch: missing={sorted(missing)} extra={sorted(extra)}")
    cats: dict[str, CategoryRule] = {}
    for name, rule in cats_raw.items():
        try:
            team = str(rule["team"])
            mins = int(rule["first_response_minutes"])
            appr = rule["needs_approval"]
        except (KeyError, TypeError, ValueError) as e:
            raise ConfigError(f"category {name!r} is incomplete: {e}") from e
        if not isinstance(appr, bool) or mins <= 0 or not team:
            raise ConfigError(f"category {name!r} has invalid values")
        cats[name] = CategoryRule(team, mins, appr)

    esc = raw.get("escalate_if") or {}
    return OpsConfig(
        hours_start=start,
        hours_end=end,
        packages={k.lower(): v for k, v in packages.items()},
        categories=cats,
        escalate_angry=bool(esc.get("angry", True)),
        escalate_over_limit=bool(esc.get("over_revision_limit", True)),
    )
